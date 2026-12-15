#!/bin/sh
# Read-only ChaacUX preflight for Void Linux (also runs on other distros for comparison).
# Changes nothing, needs no root. Run from the ChaacUX repo root, or set CHAACUX_ROOT.
# Output lines: OK / MISSING / WARN / INFO, grouped by section.

root=${CHAACUX_ROOT:-$(pwd)}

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
    info "libc: musl (no proprietary NVIDIA driver / nvidia-smi on musl)"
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
    for s in dbus elogind seatd bluetoothd NetworkManager dhcpcd gdm sddm greetd; do
        if [ -e "/var/service/$s" ]; then ok "$s enabled"; elif [ -d "/etc/sv/$s" ]; then info "$s available, not enabled"; fi
    done
else
    info "/var/service absent (not a runit system)"
fi

section "Session"
for v in XDG_SESSION_TYPE XDG_CURRENT_DESKTOP XDG_RUNTIME_DIR WAYLAND_DISPLAY NIRI_SOCKET DBUS_SESSION_BUS_ADDRESS; do
    eval "val=\${$v:-}"
    if [ -n "$val" ]; then ok "$v=$val"; else info "$v unset"; fi
done

section "Binaries"
for b in niri waybar swaybg swaylock fuzzel mako ghostty xwayland-satellite python3 dbus-run-session \
         loginctl systemctl pipewire wireplumber bluetoothctl nvidia-smi; do
    p=$(command -v "$b" 2>/dev/null)
    if [ -n "$p" ]; then ok "$b ($p)"; else miss "$b"; fi
done
if command -v parra >/dev/null 2>&1; then ok "parra ($(command -v parra))"
elif [ -x "$HOME/.local/bin/parra" ]; then ok "parra ($HOME/.local/bin/parra)"
else miss "parra (not packaged; copy or rebuild for this host)"; fi

section "Python GTK introspection (Tzolk'in, Diagnostics)"
if command -v python3 >/dev/null 2>&1; then
    for spec in Gtk:3.0 Gdk:3.0 GtkLayerShell:0.1 GdkPixbuf:2.0 Rsvg:2.0; do
        ns=${spec%%:*}; ver=${spec#*:}
        if python3 -c "import gi; gi.require_version('$ns', '$ver'); from gi.repository import $ns" >/dev/null 2>&1; then
            ok "$ns $ver"
        else
            miss "$ns $ver"
        fi
    done
else
    miss "python3 (skipping GI checks)"
fi

section "NVIDIA"
if [ -r /sys/module/nvidia/version ]; then
    ok "nvidia module loaded ($(cat /sys/module/nvidia/version))"
    ms=$(cat /sys/module/nvidia_drm/parameters/modeset 2>/dev/null)
    if [ "$ms" = Y ]; then ok "nvidia_drm modeset=Y"; else warn "nvidia_drm modeset=${ms:-unknown} (Niri needs Y)"; fi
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

section "Niri config"
if command -v niri >/dev/null 2>&1; then
    for cfg in "$HOME/.config/niri/config.kdl" "$root/prototypes/niri-reference/config.kdl"; do
        [ -f "$cfg" ] || continue
        if niri validate -c "$cfg" >/dev/null 2>&1; then ok "valid: $cfg"; else warn "invalid: $cfg (run: niri validate -c '$cfg')"; fi
    done
else
    info "niri not installed; skipping validation"
fi

section "Repo distro assumptions ($root)"
if [ -f "$root/components/diagnostics/power_actions.py" ]; then
    if grep -q '/usr/bin/systemctl' "$root/components/diagnostics/power_actions.py"; then
        if [ -x /usr/bin/systemctl ]; then
            info "power_actions.py uses /usr/bin/systemctl (present here)"
        else
            warn "power_actions.py uses /usr/bin/systemctl, absent here: Restart/Shut down will fail"
        fi
    else
        ok "power_actions.py has no hardcoded systemctl"
    fi
    for cmd in $(sed -n 's/.*("\(\/[^"]*\)".*/\1/p' "$root/components/diagnostics/power_actions.py" | sort -u); do
        [ -x "$cmd" ] || warn "power menu command missing: $cmd"
    done
else
    info "not in a ChaacUX checkout (set CHAACUX_ROOT); skipping repo checks"
fi
if [ -f "$root/prototypes/niri-reference/waybar.json" ] && grep -q '/usr/bin/python3' "$root/prototypes/niri-reference/waybar.json"; then
    if [ -x /usr/bin/python3 ]; then ok "waybar config's /usr/bin/python3 exists"; else warn "waybar config needs /usr/bin/python3"; fi
fi

printf '\nPreflight done (read-only). Record Void-relevant results in references/findings.md.\n'
