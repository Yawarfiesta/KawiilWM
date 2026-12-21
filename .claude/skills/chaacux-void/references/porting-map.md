# ChaacUX → Void porting map

One row per Fedora/systemd assumption found in the repo (inspected 2026-12-02).
**Status** is about Void: `unverified` means "expected from Void's design, not yet
seen working on the user's machine". Promote to `verified YYYY-MM-DD` only with
evidence logged in `findings.md`. Package names in particular must be confirmed with
`xbps-query -Rs <name>` before handing the user an install command.

## Contents
1. Base system (libc, init, session)
2. Desktop components
3. Repo code with distro assumptions
4. Package list (to confirm)

## 1. Base system

| Area | Fedora reference | Void replacement | Status |
| --- | --- | --- | --- |
| libc | glibc | Choose **glibc** on this machine: the proprietary NVIDIA driver (RTX 2070) and `nvidia-smi` are glibc-only. musl works for everything else but loses NVIDIA acceleration/telemetry. | unverified |
| Init | systemd + user manager | runit. System services live in `/etc/sv/<name>`, enabled by symlink into `/var/service/`. There is no `systemctl --user` and no `graphical-session.target`. | unverified |
| Seat / login | systemd-logind | `elogind` (gives `loginctl`, `XDG_RUNTIME_DIR`, power actions, inhibitors; what GDM/GNOME and most DMs expect) or `seatd` (minimal, no `loginctl`). Prefer elogind for ChaacUX because of the Power menu. Needs the `dbus` service enabled. **Do not also enable the `elogind` runit service by default**: D-Bus activation can win the race and runsv then loops on "elogind is already running" (seen in the VM 2026-12-03). The handbook enables the service only as a fallback for problems. | install verified in VM; login pending |
| Display manager | GDM 51, GNOME fallback | Options: GDM + GNOME (keeps the fallback session the repo promises to preserve; heavier), SDDM (repo already has the Three Realms Qt 6 theme candidate in `config/sddm/`), or greetd + tuigreet. Decide with the user; any of them must launch Niri's session entry. | unverified |
| Niri session | `niri-session` → `niri.service` | `dbus-run-session niri --session`. **Do not use the packaged `niri.desktop`** (Exec=`niri-session`): niri 26.04's script only handles systemd and dinit and otherwise exits with "please use niri --session instead" (read 2026-12-03). `vm/void/greetd.toml` launches it via tuigreet `--cmd`. | script behavior confirmed by reading; untested on Void |
| Audio | PipeWire + WirePlumber via user units | Start with the session: `spawn-at-startup "pipewire"` in Niri (or the package's XDG autostart entry), with WirePlumber and pipewire-pulse launched by PipeWire's config. Void's handbook describes the conf.d symlinks. | unverified |
| Portals | xdg-desktop-portal + GNOME/GTK backends (D-Bus activated) | Same packages; activation is D-Bus based so it works without systemd, but `XDG_CURRENT_DESKTOP=niri` must be in the session environment. | unverified |
| Bluetooth | `bluetooth.service` | `bluez`, enable runit service `bluetoothd`. The Bluetooth panel talks to BlueZ over D-Bus (`org.bluez.*`), so no code change expected. | unverified |
| GPU driver | NVIDIA open module 615/620 | `void-repo-nonfree` then `nvidia` (DKMS; 595.112.07 in the tree on 2026-12-03, supports the Turing RTX 2070). Niri needs `nvidia-drm.modeset=1` (kernel cmdline or modprobe.d). Driver/kernel changes need explicit user approval (AGENTS.md rule 6). | unverified |

## 2. Desktop components

| Component | Depends on | Void notes | Status |
| --- | --- | --- | --- |
| Waybar config (`config/waybar/config.json`) | `/usr/bin/python3`, `${CHAACUX_ROOT:-$HOME/Projects/chaacux}` | `/usr/bin/python3` exists on Void (python3 package). No change expected. | unverified |
| Tzolk'in + Diagnostics panels | GTK 3, `GtkLayerShell-0.1`, `GdkPixbuf-2.0`, `Rsvg` typelibs via PyGObject | Need `python3-gobject`, `gtk+3`, `gtk-layer-shell`, `librsvg` (typelibs ship in the main packages on Void, not `-devel`). | unverified |
| Diagnostics GPU graph (`metrics.py`) | `nvidia-smi` | Present only with the nonfree `nvidia` package on glibc. Without it the graph shows gaps by design. CPU/RAM read `/proc`, portable. | unverified |
| Power menu (`power_actions.py`) | `/usr/bin/systemctl --check-inhibitors=yes reboot/poweroff`, `/usr/bin/swaylock`, `/usr/bin/niri` | Replace systemctl with `/usr/bin/loginctl reboot` / `poweroff` (elogind). Confirm the inhibitor flag with `loginctl --help` on the host (systemd's `--check-inhibitors` is systemctl-only). **Implemented 2026-12-03**: `detect_init()` picks systemd (`/run/systemd/system`), then elogind (`/usr/bin/loginctl` → `loginctl reboot|poweroff`), else omits Restart/Shut down. Fedora path verified; Void path unit-tested only. | code ready, unverified on Void |
| Three Realms (`config/wallpaper/three_realms.py`) | Parra 0.2.1 (`~/.local/bin/parra`), `swaybg`, Niri IPC | Parra is a third-party binary: rebuild/copy it for Void (check its libc linkage on musl). `swaybg` is packaged. | unverified |
| Nested previews (`columns-preview.sh`, `preview_realms.py`) | `dbus-run-session`, `niri` | `dbus-run-session` comes with the `dbus` package. Should work unchanged. | unverified |
| Ghostty + Xibalba | Ghostty 1.4 | Packaged as `ghostty` 1.1.3 (2026-12-03). Older than Fedora's; confirm Xibalba theme and the Super+T config load without unknown-key errors. | packaged, unverified |
| Xwayland | xwayland-satellite 0.8 | Packaged as `xwayland-satellite` 0.8.3 (2026-12-03). | packaged, unverified |
| Lock | swaylock + PAM | `swaylock` package; PAM config is shipped by the package. | unverified |
| SDDM theme candidate | Qt 6 greeter | Only relevant if SDDM is the chosen DM. Previews run without installing it. | unverified |

## 3. Repo code with distro assumptions

Found by grepping the repo on 2026-12-02; the preflight script re-checks the first two.

- `components/diagnostics/power_actions.py` — was hardcoded `/usr/bin/systemctl`; now init-aware (2026-12-03). Still to confirm on Void that elogind's `loginctl reboot` respects block inhibitors for the user's session.
- `config/waybar/README.md` and `ROADMAP.md` — describe systemd power actions and Fedora state; update docs when behavior changes.
- `docs/system-audit.md` — Fedora-only audit; a Void equivalent can be produced from the preflight output.
- Scripted user setup on Void: plain `chpasswd` is a silent no-op (PAM `pam_permit`); use `chpasswd -c SHA512` or interactive `passwd` and verify `/etc/shadow` (verified 2026-12-03).
- `vm/void/` — Void preview VM (2026-12-03): runit services, greetd+tuigreet, PipeWire via `session.kdl`, live elogind power actions. Built and dry-run on Fedora only.
- `vm/nixos/` — an uncommitted, unfinished NixOS preview VM (install log stops mid-build). Its `desktop.nix` is still a useful list of what the desktop needs: niri, gdm+gnome, pipewire+pulse, waybar, ghostty, fuzzel, swaylock, pavucontrol, playerctl, brightnessctl, PyGObject with gtk3/gtk-layer-shell/gdk-pixbuf/pango typelibs, and the Power menu forced to preview mode in a VM.

## 4. Package list

Every name below was confirmed to exist as a template in `void-linux/void-packages`
master on 2026-12-03 (versions in `findings.md`). `mesa-dri` is a subpackage of `mesa`.
Still run `xbps-query -Rs <name>` on the host before installing: the binary repo can lag.

Base/session: `dbus elogind` (or `seatd`), `mesa-dri`, `xdg-desktop-portal xdg-desktop-portal-gtk` (+ `-gnome` if GNOME fallback), `pipewire wireplumber`.
Desktop: `niri Waybar swaybg swaylock fuzzel mako playerctl brightnessctl pavucontrol`.
Python/GTK: `python3 python3-gobject gtk+3 gtk-layer-shell librsvg gdk-pixbuf pango`.
Bluetooth: `bluez`.
NVIDIA (glibc): `void-repo-nonfree`, then `nvidia`.
Also packaged: `ghostty` (1.1.3 — older than Fedora's 1.4; Xibalba theme keys need checking), `xwayland-satellite` (0.8.3), `greetd tuigreet`, `sddm`, `gdm gnome`.
Not packaged: Parra (user binary; rebuild for Void and check libc linkage).
