# ChaacUX to KawiilWM migration

## Live baseline

Observed on 14 December 2026. The current Hyprland 0.57.2 session reported
no configuration errors. Hyprland was using HDMI-A-2 at 1920×1080. HDMI-A-1
is configured to mirror it when connected and was absent from the active
output list. The live layer list showed one awww background, one Waybar
and one Ribbon process owning both the medallion and bottom strip.

| Live file or source | How it is used | Project equivalent |
|---|---|---|
| `~/.config/hypr/hyprland.lua` symlink | Loads from `~/Projects/chaacux/config/hyprland/hyprland.lua` | `config/hyprland/hyprland.lua` |
| `config/waybar/hyprland.json` → `config.json` + `style.css` | Running Waybar, its three Python panel servers, and Tzolk’in | Same paths in KawiilWM |
| `components/ribbon/{shell.py,council.py,ribbon.css}` and `assets/av[1-6].svg` | Running Ribbon, dock, settings, and local Council planner | Same paths, including the uncommitted artwork and source |
| `~/.config/chaacux/ribbon.json` | Local avatar and dock choices | Read as a fallback until the Ribbon saves a KawiilWM preferences file |
| `~/.config/gtk-3.0/{gtk.css,settings.ini}` and `~/.config/gtk-4.0/gtk.css` symlinks | System-wide user GTK styling points into the old checkout | `config/gtk/` |
| `~/.config/qt6ct/qt6ct.conf` symlink | Points into the old checkout and names an absolute palette path there | Generate a local config from `config/qt/qt6ct.conf.in` by filling in the absolute root |
| `~/.config/ghostty/config.ghostty` | User theme points at the old Xibalba file | Project launchers pass the in-tree `config/ghostty/Xibalba` theme |
| `~/.config/fuzzel/fuzzel.ini` | Standalone user copy. Same settings as the checkout | The session explicitly uses `config/fuzzel/fuzzel.ini` |
| `~/.local/share/applications/{antigravity,feather}.desktop` | Standalone copies with local application paths | `config/applications/` holds the editable source |
| `~/.config/hypr/dms/colors.lua` | Left over from DMS, with no import in the active Lua | Retained in the home directory |
| `~/.config/niri/config.kdl` | Fallback session still includes files and launches processes from the old checkout | `prototypes/niri-reference/` preserves the historical setup |
| `/usr/share/wayland-sessions/hyprland.desktop` | Distro entry launching `start-hyprland` | `scripts/run-hyprland.sh` for a TTY trial |

### Runtime dependencies

[Installed executable package versions](runtime-packages.tsv) describe the
audit host and do not pin versions.

- **Core session.** Hyprland, `start-hyprland`, and `hyprctl` 0.57.2,
  Waybar 0.16.0, awww 0.12.1 (client and daemon), mako 1.11.0, and Fedora’s
  `polkit-kde` agent at `/usr/libexec/kf6/polkit-kde-authentication-agent-1`.
  Keep the host Wayland and D-Bus session and the Hyprland desktop portal.
- **Panels.** System Python with PyGObject and Pycairo, GTK 3, GTK Layer Shell,
  GdkPixbuf and SVG support. Diagnostics reads Linux counters and sensors
  and uses `nvidia-smi` when present. Bluetooth uses BlueZ on the system
  bus. Waybar’s audio module uses PipeWire’s PulseAudio service, and
  `wpctl` talks to WirePlumber.
- **Actions and apps.** Ghostty, fuzzel, swaylock, grim and wl-clipboard,
  playerctl, pavucontrol, and xdg-utils. The Power menu selects systemd or
  elogind where available. KawiilWM selects Hyprland for Log out. Inert
  preview and confirmation behavior remain covered by unit tests. Local
  app rules and desktop entries apply only to the programs installed.
- **Optional work.** Niri, Parra, swaybg and local Three Realms artwork for
  the fallback and layered previews. SDDM or PySide6/Qt Quick plus Pillow
  for greeter staging and verification. QEMU and guest media for previews.
  The historical Council CLI has separate provider dependencies and API
  credentials, with no provider calls from the live Council planner.

## What was consolidated

The Niri candidate, configuration fragments, and Waybar profile now live
under `prototypes/niri-reference/`. KawiilWM starts only Hyprland.

- Local Git history starts at ChaacUX `feat/compartments` commit `5efea0d`.
  The active modified and untracked files were brought across from its
  working tree. Local `master`, `docs/roadmap`, and the trial branches
  already contributed through this history. The original remote and
  checkout remain available from `../chaacux`, relative to the project root.
- The 0.0.2 Hyprland snapshot is preserved under `prototypes/hyprland-v0.0.2/`.
  Its archived Git bundle and sibling copy contain the same source, with
  README and expanded wallpaper differences. Four matching 4K wallpapers
  share one checked-in copy each via relative links. Ixchel and the older
  shell artwork remain with the prototype. The current Ribbon’s local
  planner takes precedence over the prototype’s provider-backed widget.
- The older login and workspace previews from
  `~/Documents/ChatGPT/Chaacux` remain under `prototypes/`. The later,
  checked-in SDDM theme is the greeter candidate. Copied local artwork for
  the earlier previews is Git-ignored and the Three Realms source pack
  remains in `~/Downloads/ChaacUX-Three-Realms`.
- `docs/design/` preserves the pantheon pilot, art research, calendar guide,
  and early Hyprland build notes. Treat early build instructions and
  speculative features as historical. `assets/brand/KawiilWM.webp` was
  selected from `loginsplash/`. Other splash and scratch art, including
  `chaacux-assets/`, remains available as source material.
- Existing QEMU disks, guest media, logs, greeter build output, and duplicate
  downloads remain in their original locations. Chaac Assist retains
  workstation diagnosis and recovery. Rail, backups, and other workstation
  projects have their own ownership and were outside the consolidation.

[File inventory](files.tsv) records the source paths, links, and migration
disposition. [Roadmap](../../ROADMAP.md) records the feature decisions.

## Cutover and rollback

The active Hyprland setup uses the KawiilWM checkout for Waybar, the Ribbon,
GTK, the Qt palette, and Ghostty's Xibalba theme. The existing Niri fallback
still uses the ChaacUX checkout. Keep that checkout available for Niri and
for the saved Hyprland configuration.

Before switching the user configuration, save the original Hyprland and GTK
symlinks, qt6ct config, and Ghostty config under
`${XDG_STATE_HOME:-$HOME/.local/state}/kawiilwm/before-hyprland-cutover-*`.
Replace the theme references and the Hyprland link, then follow the
[Hyprland login checks](../../config/hyprland/README.md#login-and-candidate-session)
after signing in with **Hyprland (uwsm-managed)**.

To roll back after signing out of Hyprland, set `backup` to the desired
backup directory and restore the six entries. `cp -aT` preserves the original
symlinks and replaces the destination entries.

```sh
user_config=${XDG_CONFIG_HOME:-$HOME/.config}
for entry in gtk-3.0/gtk.css gtk-3.0/settings.ini gtk-4.0/gtk.css \
    qt6ct/qt6ct.conf ghostty/config.ghostty hypr/hyprland.lua; do
    cp -aT -- "$backup/$entry" "$user_config/$entry" || break
done
```

Sign back in to the prior Hyprland entry or the existing GNOME or Niri fallback.

### 16 December cutover

- An isolated nested Hyprland session started from a symlink to KawiilWM
  with an unavailable ChaacUX checkout path. Waybar, Ribbon, medallion, and
  awww mapped. The four compartment wallpapers and DEV provider wallpaper
  applied. Ghostty using the Xibalba theme and the Claude window class
  opened in workspace 6. The candidate exited cleanly.
- The appearance portal on the candidate's private bus reported Prefer Dark.
  The Fedora UWSM trial command resolved to the KawiilWM configuration in
  dry-run mode. A fresh UWSM login on the physical session still needs
  verification, including app interiors, lock, and monitor mirroring.
- After approval, all six configuration entries were backed up and switched.
  Hyprland still reported the existing session on HDMI-A-2 afterward.

## Initial consolidation verification

- All 83 unit and integration tests passed, including the wallpaper socket
  test and the mocked Hyprland logout action. The Hyprland, fuzzel, and Niri
  configuration checks passed, and the system SVG loader opened all six
  Ribbon avatars.
- The current SDDM candidate passed offscreen Qt checks at four window
  sizes. The older login prototype failed its compact-layout assertion.
  Its source and check are preserved for reference.
- The candidate Hyprland session still needs a fresh graphical login.
  Lock, logout, mirror output, and end-to-end app routing were outside the
  config and offscreen checks.
