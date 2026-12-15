# ChaacUX on Hyprland

The ChaacUX redesign: Maya-themed planes on a scrolling ribbon, voxel
wallpapers, a medallion, and an AI council. It is built **Fedora first**,
on the reference machine (Fedora 45, RTX 2070, GDM, GNOME fallback), and
moves to **Void** by swapping one platform file.

It runs as a nested window inside GNOME or niri and changes nothing in
`~/.config/hypr`, `~/.config/niri`, GNOME or system services.

## What's in it

| Part | Files | State |
| --- | --- | --- |
| Three planes on a scrolling ribbon: 01 Software, 02 LLMs, 03 Research | `hyprland.lua`, `workspaces.lua` | Written |
| Keys: Alt+H/L pan, J/K plane, 1-3 jump, R width, F fit, D Fuzzel, T Ghostty, A council, Shift+X lock, Shift+Q quit | `binds.lua` | Written |
| Window headers: title, then "LEFT · COL 1" or "CENTER · FOCUS" | `headers.lua` | Written; position field to confirm |
| Voxel wallpaper per plane (no parallax) | `shell/shell.py`, `wallpapers/` | Written |
| Top bar: ChaacUX, plane tabs, status pills (distro and kernel, seat, pw, battery, clock) | `shell/shell.py`, `shell/state.py` | Written |
| Chaac medallion with user@host and "PLANE 01 · RAIN (FLOW)" | `shell/shell.py` | Written |
| Ribbon footer: LEFT / CENTER / RIGHT, COL n of m, key hints | `shell/shell.py` | Written |
| Council of AI agents and its widget | `council/` | Written |
| Distro layer | `platform/*.env`, `platform/detect.sh` | Fedora and Void |

Wallpapers by plane: Software = serpent, LLMs = jade skull, Research = flint.
Swap files in `wallpapers/` to change them.

## Step 1: Fedora 45

Fedora's own `hyprland` package stops at Fedora 42, so Hyprland comes from a
COPR. The prototype needs **Hyprland 0.55 or newer** (Lua config). Check the
version a COPR offers before enabling it, then run as admin:

```sh
dnf copr enable nett00n/hyprland       # builds Fedora 43-46; solopasha stopped at 0.51
dnf install hyprland xdg-desktop-portal-hyprland
dnf install python3-gobject gtk3 gtk-layer-shell swaylock fuzzel
Hyprland --version                      # must be 0.55 or later
```

Hyprland's support for NVIDIA cards is weaker than its AMD support. Watch for black screens. 0.57.1 fixed one.

Then from GNOME or niri:

```sh
./run-nested.sh
```

The platform layer is picked from `/etc/os-release`. Force it with
`CHAACUX_PLATFORM=fedora` or `CHAACUX_PLATFORM=void`.

## Step 2: grow it on Fedora

Use it for normal work inside the nested window, note what feels wrong, and
iterate. Things to confirm on the first real run:

- Window headers. Set `CHAACUX_NO_HEADERS=1` if your Hyprland lacks Lua custom
  decorations. If headers show the plane instead of COL, check the window
  position field name in `/usr/share/hypr/stubs/` and adjust `xpos()` in
  `headers.lua`.
- Plane tabs dispatch with `hyprctl dispatch 'hl.dsp.focus({ workspace = N })'`.
- The ribbon footer follows Hyprland's event socket (`.socket2.sock`). If that
  socket is missing, the shell polls once a second instead.

## Step 3: Void

Add nothing but `platform/void.env` (already written: runit, seatd). Install
Hyprland from the community repo
[Makrennel/hyprland-void](https://github.com/Makrennel/hyprland-void) (Void
doesn't package it):

```sh
echo repository=https://raw.githubusercontent.com/Makrennel/hyprland-void/repository-x86_64-glibc \
  > /etc/xbps.d/hyprland-void.conf
xbps-install -S hyprland xdg-desktop-portal-hyprland \
  python3-gobject gtk+3 gtk-layer-shell swaylock fuzzel
```

## Checks done here

- All Lua files parse, and `hyprland.lua` runs against a stub `hl` API: 3
  workspace rules, 4 window rules, 20 binds, 1 decoration.
- Header labels tested with stub windows: LEFT · COL 1, CENTER · FOCUS,
  CENTER · COL 2, RIGHT · COL 3, and the plane fallback for floating windows.
- `shell/`: 6 tests (columns, ribbon thirds, planes, status pills).
  `council/`: 16 tests.
- `platform/detect.sh` picks fedora, void, and falls back for unknown distros.
- Not run in a real Hyprland or GTK session yet.

## Not wired yet

- The older ChaacUX dropdowns (Diagnostics, Bluetooth, Power). Their Power menu
  hard-codes niri for Log out
  (`chaacux/components/diagnostics/power_actions.py`); under Hyprland, Log out
  is `hyprctl dispatch 'hl.dsp.exit()'`.
- A login-screen session entry. Nested runs only for now.

## Rollback

The prototype installs nothing. Close the window. To remove Hyprland on
Fedora: `dnf remove hyprland xdg-desktop-portal-hyprland` and
`dnf copr disable nett00n/hyprland`.
