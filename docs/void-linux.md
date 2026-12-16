# KawiilWM on Void Linux

This guide sets up **KawiilWM** (Hyprland Lua session, Waybar, Ribbon/Medallion,
The Council, Diagnostics, and Tzolk'in) from a local checkout on **Void Linux
x86_64 glibc**. Follow the [Void installation guide][install] for the base
system.

> [!IMPORTANT]
> **Use Void glibc** (not musl) if you need proprietary NVIDIA drivers
> (`nvidia-smi`), `ollama`, or prebuilt glibc CLI agents (`droid`, `opencode`).

## 1. Install base Void packages

Install the runtime dependencies from an administrator shell (review the XBPS
transaction before accepting):

```sh
xbps-install -S \
  Waybar mako libnotify fuzzel ghostty swaylock grim wl-clipboard swww qt6ct \
  dbus elogind polkit polkit-kde-agent gnome-keyring libsecret \
  pipewire wireplumber pavucontrol playerctl bluez \
  xdg-utils xdg-desktop-portal xdg-desktop-portal-gtk \
  python3 python3-gobject python3-cairo gtk+3 gtk-layer-shell librsvg gdk-pixbuf pango \
  noto-fonts-ttf dejavu-fonts-ttf
```

- `polkit-gnome` works as a lighter alternative to `polkit-kde-agent`;
  `config/hyprland/hyprland.lua` auto-detects both Void paths and Fedora's
  `/usr/libexec/kf6/` path.
- `swww` is used automatically by `config/hyprland/hyprland.lua` when `awww` is
  not installed.
- `python3-cairo` is required by `components/ribbon/shell.py` (Medallion +
  Ribbon + Council launcher).
- `gnome-keyring` + `libsecret` provide `secret-tool` for The Council's API key
  storage.

## 2. Install Hyprland (0.57+ with Lua config support)

Hyprland is not in Void's official main repository. Install it via the community
XBPS binary repository (`void-land/hyprland-void-packages`) or build via
`xbps-src`:

```sh
echo 'repository=https://github.com/void-land/hyprland-void-packages/releases/latest/download/' \
  | tee /etc/xbps.d/hyprland-packages.conf
xbps-install -S hyprland aquamarine hyprcursor hyprlang hyprutils xdg-desktop-portal-hyprland
```

> [!WARNING]
> `config/hyprland/hyprland.lua` uses **Hyprland 0.57+ Lua configuration**
> (`hl.config`, `hl.on`, `hl.dsp`, `layout = "scrolling"`). Immediately verify
> your installed Hyprland binary supports it:
> ```sh
> Hyprland --verify-config -c "$PWD/config/hyprland/hyprland.lua"
> ```
> If the community build lags behind Hyprland 0.57 Lua support, build Hyprland
> `>= 0.57` via `xbps-src` or use the historical Niri fallback below.

## 3. Enable runit services, PipeWire, and keyring unlock

1. **Runit services** (let D-Bus activate `elogind` rather than enabling
   `/var/service/elogind`; see [Runit services][runit], [session setup][session],
   [power management][power]):
   ```sh
   ln -s /etc/sv/dbus /var/service/
   ln -s /etc/sv/polkitd /var/service/
   ln -s /etc/sv/bluetoothd /var/service/
   ```
   Sign out and back in so PAM (`pam_elogind`) registers the session and creates
   `XDG_RUNTIME_DIR`.

2. **PipeWire + WirePlumber** (Void handbook layout):
   ```sh
   mkdir -p /etc/pipewire/pipewire.conf.d
   ln -s /usr/share/examples/wireplumber/10-wireplumber.conf /etc/pipewire/pipewire.conf.d/
   ln -s /usr/share/examples/wireplumber/20-pipewire-pulse.conf /etc/pipewire/pipewire.conf.d/
   ```
   `config/hyprland/hyprland.lua` automatically starts `pipewire` and
   `gnome-keyring-daemon --start --components=secrets` on non-systemd hosts.

3. **Auto-unlock `gnome-keyring` at login** (so `secret-tool` works seamlessly
   for The Council without credential errors): add to `/etc/pam.d/login` (and
   your greeter's PAM file, e.g. `/etc/pam.d/greetd` or `/etc/pam.d/sddm`):
   ```text
   auth       optional     pam_gnome_keyring.so
   session    optional     pam_gnome_keyring.so auto_start
   ```

## 4. Run preflight and start KawiilWM from a TTY

From the KawiilWM checkout on a local TTY:

```sh
./.claude/skills/chaacux-void/scripts/void-preflight.sh
./scripts/run-hyprland.sh
```

`scripts/run-hyprland.sh` automatically wraps Hyprland with `dbus-run-session`
when `DBUS_SESSION_BUS_ADDRESS` is unset (required on Void/runit for `mako`,
portals, polkit prompts, and `secret-tool`) and keeps the Power menu in preview
mode (`CHAACUX_POWER_PREVIEW=1`).

- `Super+T`: Ghostty (`Xibalba` theme)
- `Super+D`: Fuzzel
- `Super+F1` opens the [terminal cheat sheet](../components/cheatsheet/README.md), including XBPS and runit commands.
- `Super+Shift+E`: Exit Hyprland
- Top medallion → **The Council**: launches `components/ribbon/council.py`

## 5. Verify Power menu actions (elogind)

Void's `elogind` provides `/usr/bin/loginctl` (`reboot` and `poweroff`), which
`components/diagnostics/power_actions.py` selects automatically when
`/run/systemd/system` is absent.

1. In trial/preview mode (`CHAACUX_POWER_PREVIEW=1`), open the Power menu and
   confirm **Cancel** has default focus and confirming only shows preview text.
2. To test live actions on a disposable system/VM, launch with
   `unset CHAACUX_POWER_PREVIEW` and test inhibition with
   `elogind-inhibit --what=shutdown --mode=block sleep 120`.

## Historical Niri fallback (optional)

If you want to run the archived Niri reference session on Void (for example
while building Hyprland 0.57+):

```sh
xbps-install -S niri swaybg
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

[install]: https://docs.voidlinux.org/installation/live-images/guide.html
[runit]: https://docs.voidlinux.org/config/services/index.html
[session]: https://docs.voidlinux.org/config/session-management.html
[power]: https://docs.voidlinux.org/config/power-management.html#elogind
