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
| `~/.config/chaacux/ribbon.json` | Local avatar and dock choices | Same user path, excluded from Git |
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

1. Trial from a TTY and verify the workspace, wallpaper, UI, lock, and
   monitor behavior. The current live session serves as the comparison.
2. Back up the existing Hyprland symlink and each user config that will change.
   Replace the Hyprland link, then verify a fresh login. Update GTK, qt6ct,
   Ghostty, and the Niri references individually if retiring
   `~/Projects/chaacux`. Keep that checkout available until both sessions
   work with the new paths.
3. For rollback, restore the saved link and any theme or fallback configs
   changed in step 2, and sign back into Hyprland or the known-good fallback.
   The current migration did not change live dotfiles or reload Hyprland.

## Verification in the new checkout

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
