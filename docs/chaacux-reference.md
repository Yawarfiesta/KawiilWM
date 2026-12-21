# ChaacUX reference setup

This guide records the pre-consolidation Niri baseline. The current Hyprland
session is described in the [KawiilWM README](../README.md).

ChaacUX is a modular, Maya-inspired Wayland desktop, not a Linux distribution.
Fedora and Niri are the reference setup; GNOME remains the fallback.

See the [roadmap](../ROADMAP.md) for the next milestone and what remains unverified.
See the [Void Linux installation guide](#install-chaacux-on-void-linux) for a reversible preview.

## Install ChaacUX on Void Linux

ChaacUX can be tried on an **existing x86_64 glibc Void Linux system** without replacing your current desktop. Fedora/Niri remains the reference platform; Void support is **experimental**, not a completed live-hardware verification. Void uses **XBPS and runit**, not Fedora's DNF/systemd. The [full Void setup and rollback guide](void-linux.md) includes a disposable Niri/Waybar session and optional power-action checks.

### 1. Prepare Void

In an administrator shell, inspect and approve the package transaction:

```sh
xbps-install -S
xbps-install -S niri Waybar ghostty fuzzel swaylock dbus elogind polkit \
  python3 python3-gobject gtk+3 gtk-layer-shell librsvg
```

Configure the system D-Bus service and elogind session support according to the [Void handbook](https://docs.voidlinux.org/config/session-management.html). Verify §XDG_RUNTIME_DIR§ exists after logging in. Preserve an existing graphical session and its login manager as a fallback. On NVIDIA hardware, follow [Void's driver instructions](https://docs.voidlinux.org/config/graphical-session/graphics-drivers/nvidia.html) separately; do not carry Fedora §akmods§ or §systemctl§ commands over to Void.

### 2. Clone and verify

```sh
mkdir -p "$HOME/Projects"
git clone https://github.com/Yawarfiesta/ChaacUX.git "$HOME/Projects/chaacux"
cd "$HOME/Projects/chaacux"

python3 -B components/tzolkin/tzolkin.py 2012-12-21
python3 -B -m unittest discover -s components/tzolkin -v
python3 -B -m unittest discover -s components/diagnostics -v
python3 -m json.tool prototypes/niri-reference/waybar.json >/dev/null
```

The calendar example should print §4 Ajaw§. Run these checks again whenever upgrading dependencies. The GTK calendar and diagnostics dropdowns need their GI bindings; the basic Python calculator can run without a graphical session.

### 3. Run a reversible Void preview

Start from a normal user TTY in the repository directory. The following creates a temporary Niri config, starts **one** ChaacUX Waybar, and makes the Power menu inert:

```sh
(
  set -eu
  export CHAACUX_ROOT="$PWD"
  export CHAACUX_POWER_PREVIEW=1
  stage=$(mktemp -d)
  trap 'rm -f -- "$stage/config" "$stage/config.kdl"; rmdir -- "$stage"' EXIT
  ln -s "$CHAACUX_ROOT/prototypes/niri-reference/config" "$stage/config"
  sed '/^spawn-at-startup "waybar"$/d' prototypes/niri-reference/config.kdl > "$stage/config.kdl"
  niri validate -c "$stage/config.kdl"
  dbus-run-session -- niri -c "$stage/config.kdl" -- \
    waybar -c "$CHAACUX_ROOT/prototypes/niri-reference/waybar.json" \
    -s "$CHAACUX_ROOT/config/waybar/style.css"
)
```

**Rollback:** Quit the preview (`Super+Shift+E` in this candidate config); it returns to the TTY and removes the temporary directory. Your existing `~/.config/niri/config.kdl`, service configuration and display manager are not replaced. For an existing Wayland session, see the nested [diagnostics preview](../components/diagnostics/README.md) instead.

### 4. Optional integrations and limits

- **Power menu:** Fedora uses `systemctl`; Void uses `elogind`/`loginctl`. The repository now selects between them, but reboot and shutdown must be tested only in a disposable Void guest after confirming authentication and inhibitors. Keep `CHAACUX_POWER_PREVIEW=1` for ordinary evaluation.
- **Waybar:** Void's package may trail the Waybar 0.16 release used to develop the image-backed Tzolk'in glyph. Check `waybar --version` and confirm that the glyph and inset actually display; an older version can still be used to evaluate the bar.
- **Three Realms:** The wallpaper system depends on local artwork not stored in Git and optional Parra/layer-renderer components. It is not part of the base installation. Start with a static background, then follow [Three Realms](../config/wallpaper/three-realms.md).
- **Greeter:** The [SDDM theme](../config/sddm/README.md) is a staged candidate, not something the Void setup activates.
- **NVIDIA and audio:** Driver installation, PipeWire/WirePlumber session setup, portals and GTK layer-shell must be checked on the Void machine; Fedora acceptance tests do not prove Void runtime compatibility.

**Acceptance criterion:** Niri launches and exits cleanly, Xibalba opens in Ghostty, the Tzolk'in tests pass, and exactly one Waybar appears with the Power menu in preview mode. Only then consider opting into persistent dotfiles. See [Void-specific steps](void-linux.md), [roadmap](../ROADMAP.md) and [Xibalba preview](#xibalba-v01-for-ghostty).

## KawiilWM

KawiilWM is the chosen name for the ChaacUX window manager. It honors K’awiil
(God K), the Maya lightning deity closely tied to Chaahk, shown with a smoking
obsidian mirror or axe blade in his forehead and carried by rulers as a
sceptre. Use `kawiilwm` (lowercase, no apostrophe) for commands, packages, and
paths. KawiilWM is intended to be a new Wayland compositor. It is a direction,
not an implementation: Niri remains the reference setup until KawiilWM exists
and passes the same checks. See [the idea](ideas.md#kawiilwm-compositor).

## Three Realms SDDM candidate

The [Qt 6 greeter and standalone preview](../config/sddm/README.md) share one
layout with three realm palettes. Review them without changing GDM.

## Xibalba v0.1 for Ghostty

[`themes/palette.toml`](themes/palette.toml) defines the shared ChaacUX colors.
[`config/ghostty/Xibalba`](../config/ghostty/Xibalba) maps those colors to Ghostty
and defines the normal and bright ANSI colors. When changing a shared color,
update the TOML first, then sync its uses in Xibalba.

### Preview and revert

From the repository root, launch a separate Ghostty instance with Xibalba:

```sh
ghostty --config-default-files=false --gtk-single-instance=false --theme="$PWD/config/ghostty/Xibalba"
```

The preview skips your usual Ghostty configuration. To sample all 16 ANSI
foreground colors, run this inside the preview window:

```sh
for code in 30 31 32 33 34 35 36 37 90 91 92 93 94 95 96 97; do
  printf '\033[%sm %s \033[0m' "$code" "$code"
done
printf '\n'
```

Close the preview window to revert. If you later apply Xibalba persistently,
back up your active Ghostty config before changing it. To revert that change,
restore the backup and reload Ghostty's configuration.
