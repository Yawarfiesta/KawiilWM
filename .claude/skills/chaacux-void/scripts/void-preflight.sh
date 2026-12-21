#!/bin/sh
# Read-only KawiilWM preflight for Void Linux (also runs on other distros for comparison).
# Changes nothing, needs no root. Run from the KawiilWM repo root, or set KAWIILWM_ROOT.
# Output lines: OK / MISSING / WARN / INFO, grouped by section.

if [ -n "${KAWIILWM_ROOT:-}" ]; then
    root=$KAWIILWM_ROOT
elif [ -f "$(pwd)/config/hyprland/hyprland.lua" ]; then
    root=$(pwd)
else
    root=${CHAACUX_ROOT:-$(pwd)}
fi

ok()   { printf '  OK       %s\n' "$*"; }
miss() { printf '  MISSING  %s\n' "$*"; }
warn() { printf '  WARN     %s\n' "$*"; }
info() { printf '  INFO     %s\n' "$*"; }
section() { printf '\n== %s ==\n' "$*"; }

section "System"
if [ -r /etc/os-release ]; then
    id=$(. /etc/os-release && printf '%s' "${ID:-unknown}")
    name=$(. /etc/os-release && printf '%s' "${PRETTY_NAME:-$id}")
    info "distro: $name"
    [ "$id" = void ] || warn "not Void ($id); results describe this host, not the Void target"
else
    warn "no /etc/os-release"
fi
info "kernel: $(uname -r)"

if ls /lib/ld-musl-*.so.1 /usr/lib/ld-musl-*.so.1 >/dev/null 2>&1; then
    warn "libc: musl (no proprietary NVIDIA driver / nvidia-smi, ollama, or glibc CLI agents on musl)"
else
    info "libc: glibc $(ldd --version 2>/dev/null | head -n1 | sed 's/.* //')"
fi

if [ -d /run/runit ] || [ -d /etc/runit ]; then
    info "init: runit"
elif [ -d /run/systemd/system ]; then
    info "init: systemd"
else
    info "init: unknown"
fi

section "runit services (enabled = linked in /var/service)"
if [ -d /var/service ]; then
    for s in dbus polkitd elogind seatd bluetoothd NetworkManager dhcpcd gdm sddm greetd; do
        if [ -e "/var/service/$s" ]; then ok "$s enabled"; elif [ -d "/etc/sv/$s" ]; then info "$s available, not enabled"; fi
    done
    if [ -e /var/service/elogind ]; then
        warn "elogind runit service enabled; Void handbook recommends letting D-Bus activate elogind instead"
    fi
else
    info "/var/service absent (not a runit system)"
fi

section "Session"
for v in XDG_SESSION_TYPE XDG_CURRENT_DESKTOP XDG_RUNTIME_DIR WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE NIRI_SOCKET DBUS_SESSION_BUS_ADDRESS; do
    eval "val=\${$v:-}"
    if [ -n "$val" ]; then ok "$v=$val"; else info "$v unset"; fi
done

section "KawiilWM binaries (Hyprland + Ribbon + Council)"
for b in Hyprland hyprctl waybar mako notify-send fuzzel ghostty swaylock grim wl-copy \
         wpctl playerctl pavucontrol qt6ct xdg-open python3 dbus-run-session \
         loginctl pipewire wireplumber bluetoothctl secret-tool gnome-keyring-daemon; do
    p=$(command -v "$b" 2>/dev/null || true)
    if [ -n "$p" ]; then ok "$b ($p)"; else miss "$b"; fi
done

if command -v start-hyprland >/dev/null 2>&1; then
    ok "start-hyprland ($(command -v start-hyprland))"
else
    info "start-hyprland absent (scripts/run-hyprland.sh will fall back to Hyprland)"
fi

if command -v awww >/dev/null 2>&1 && command -v awww-daemon >/dev/null 2>&1; then
    ok "wallpaper daemon: awww"
elif command -v swww >/dev/null 2>&1 && command -v swww-daemon >/dev/null 2>&1; then
    ok "wallpaper daemon: swww (fallback supported by hyprland.lua)"
else
    miss "wallpaper daemon: install awww or swww"
fi

polkit_found=""
for agent in /usr/libexec/kf6/polkit-kde-authentication-agent-1 \
             /usr/libexec/polkit-kde-authentication-agent-1 \
             /usr/libexec/polkit-gnome-authentication-agent-1; do
    if [ -x "$agent" ]; then
        polkit_found=$agent
        break
    fi
done
if [ -n "$polkit_found" ]; then
    ok "polkit agent ($polkit_found)"
else
    miss "polkit agent (install polkit-kde-agent or polkit-gnome)"
fi

for opt in niri swaybg ollama droid opencode nvidia-smi; do
    p=$(command -v "$opt" 2>/dev/null || true)
    if [ -n "$p" ]; then ok "optional: $opt ($p)"; else info "optional: $opt absent"; fi
done

section "Python & GTK introspection (Ribbon, Council, Tzolk'in, Diagnostics)"
if command -v python3 >/dev/null 2>&1; then
    info "python3: $(python3 --version 2>&1)"
    for mod in tomllib cairo; do
        if python3 -B -c "import $mod" >/dev/null 2>&1; then
            ok "python3 module: $mod"
        else
            miss "python3 module: $mod (on Void install python3-cairo for cairo)"
        fi
    done
    for spec in Gtk:3.0 Gdk:3.0 Pango:1.0 GtkLayerShell:0.1 GdkPixbuf:2.0 Rsvg:2.0; do
        ns=${spec%%:*}; ver=${spec#*:}
        if python3 -B -c "import gi; gi.require_version('$ns', '$ver'); from gi.repository import $ns" >/dev/null 2>&1; then
            ok "$ns $ver"
        else
            miss "$ns $ver"
        fi
    done
else
    miss "python3 (skipping Python/GI checks)"
fi

section "NVIDIA"
if [ -r /sys/module/nvidia/version ]; then
    ok "nvidia module loaded ($(cat /sys/module/nvidia/version))"
    ms=$(cat /sys/module/nvidia_drm/parameters/modeset 2>/dev/null || true)
    if [ "$ms" = Y ]; then ok "nvidia_drm modeset=Y"; else warn "nvidia_drm modeset=${ms:-unknown} (Wayland compositors need Y)"; fi
    if command -v nvidia-smi >/dev/null 2>&1; then
        if nvidia-smi --id=0 --query-gpu=utilization.gpu --format=csv,noheader,nounits >/dev/null 2>&1; then
            ok "nvidia-smi query works (Diagnostics GPU graph)"
        else
            warn "nvidia-smi query fails (driver/library mismatch? GPU graph will show gaps)"
        fi
    fi
else
    info "nvidia module not loaded"
fi

section "Hyprland Lua config ($root)"
if command -v Hyprland >/dev/null 2>&1 && [ -f "$root/config/hyprland/hyprland.lua" ]; then
    if XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}" KAWIILWM_ROOT="$root" \
        Hyprland --verify-config -c "$root/config/hyprland/hyprland.lua" 2>&1 | grep -Fxq 'config ok'; then
        ok "valid Lua config: $root/config/hyprland/hyprland.lua"
    else
        warn "Hyprland --verify-config failed (KawiilWM requires Hyprland >= 0.57 with Lua config support)"
    fi
else
    info "Hyprland or hyprland.lua unavailable; skipping config validation"
fi

section "Niri fallback config"
if command -v niri >/dev/null 2>&1; then
    for cfg in "$HOME/.config/niri/config.kdl" "$root/prototypes/niri-reference/config.kdl"; do
        [ -f "$cfg" ] || continue
        if niri validate -c "$cfg" >/dev/null 2>&1; then ok "valid: $cfg"; else warn "invalid: $cfg (run: niri validate -c '$cfg')"; fi
    done
else
    info "niri not installed; skipping fallback validation"
fi

section "Repo distro assumptions ($root)"
if [ -f "$root/components/diagnostics/power_actions.py" ]; then
    if python3 -B -c "import sys; sys.path.insert(0, '$root/components/diagnostics'); import power_actions; print(power_actions.detect_init())" >/dev/null 2>&1; then
        detected=$(python3 -B -c "import sys; sys.path.insert(0, '$root/components/diagnostics'); import power_actions; print(power_actions.detect_init())")
        ok "power_actions.detect_init() -> ${detected:-none}"
    fi
else
    info "not in a KawiilWM checkout (set KAWIILWM_ROOT); skipping repo checks"
fi

printf '\nPreflight done (read-only).\n'
