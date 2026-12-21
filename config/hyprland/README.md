# KawiilWM on Hyprland

The current session uses Hyprland 0.57 Lua configuration and the scrolling
layout. The compositor starts Waybar, the Ribbon and medallion, mako, the KDE
polkit agent, and the awww wallpaper daemon. The bar brings up the shared
Power, Bluetooth, and Diagnostics panels and displays Tzolk’in. The Ribbon
opens a local Council planner. It saves avatar and dock preferences to
`$XDG_CONFIG_HOME/kawiilwm/ribbon.json` (default `~/.config/kawiilwm/ribbon.json`).
If that file is absent, it reads the previous ChaacUX preferences.

For the twelve-workspace layout, see the [creative workspace candidate](creative.md).

## Compartments

Workspaces 1-4 are practical compartments, always shown in Waybar by name.
Each has its own wallpaper from
[`config/wallpaper/compartments/`](../wallpaper/compartments/README.md).
Listed apps open in their compartment and focus follows them there.

| Workspace | Compartment | Opens here |
|---|---|---|
| 1 | Media: browsing, audio, video | Firefox, VLC |
| 2 | DEV: programming and art projects | (none yet) |
| 3 | System tools | System Monitor, Disks, Disk Usage, Settings, pavucontrol, NVIDIA Settings |
| 4 | Private | Tor Browser, Kleopatra, Feather |
| scratchpad | KeePassXC, over any workspace | KeePassXC |

### DEV provider workspaces

Workspaces 5–8 use the DEV wallpaper and appear in Waybar. Press **Super+2**
to return to the shared DEV workspace.

| Workspace | Go to | Open tool | Windows routed here |
|---|---|---|---|
| 5 ChatGPT | Super+5 | Super+Shift+5 | ChatGPT desktop app |
| 6 Claude | Super+6 | Super+Shift+6 | Claude Code in its dedicated Ghostty window |
| 7 Gemini | Super+7 | Super+Shift+7 | Gemini CLI in its dedicated Ghostty window |
| 8 Factory/Droid | Super+8 | Super+Shift+8 | Factory Desktop, and Droid in its dedicated Ghostty window |

The shortcuts use the installed ChatGPT desktop entry and the `claude`,
`gemini`, and `droid` commands on the session's PATH. The Factory desktop
entry can also be opened through fuzzel. Browser tabs follow the browser
window's placement. Use **Super+Ctrl+5…8** to move a separate browser window
to a provider workspace.

Edit the `compartments` and `provider_workspaces` tables in `hyprland.lua`
to adjust labels and routing. Window classes come from `hyprctl clients`.

## Keys

| Keys | Action |
|---|---|
| Super+T / Super+D | Ghostty / fuzzel |
| Super+G | Show or hide the [Ghostty project directory picker](../../components/project-tree/README.md) |
| Super+O | Toggle [Overview mode](../../components/overview/README.md) with live Background Transformer |
| Super+F1 | Open or refocus the [terminal cheat sheet](../../components/cheatsheet/README.md) |
| Super+Q | Close window |
| Super+arrows or H J K L | Focus column or window |
| Super+Ctrl+Left/Right or H/L | Move column |
| Super+R / Super+Shift+R | Next / previous column width |
| Super+Minus / Super+Equal | Column width −/+ 10% |
| Super+Ctrl+F | Fit column to screen |
| Super+Shift+F | Fullscreen |
| Super+V | Toggle floating |
| Super+1…9, Super+Ctrl+1…9 | Go to / move window to workspace |
| Super+S / Super+Ctrl+S | Show or hide the scratchpad / move window into it |
| Super+U / I, Page Down / Up, wheel | Next / previous workspace |
| Super+Alt+L | Lock (swaylock) |
| Super+Shift+E | Leave Hyprland |
| Print | Screenshot of the whole screen to the clipboard |

## Login and candidate session

On Fedora, select **Hyprland (uwsm-managed)** at the login screen. UWSM manages
the graphical session that the appearance portal needs. From within the new
session, check that `systemctl --user is-active graphical-session.target`
reports `active`. The appearance portal should report `uint32 1` when the
system preference is dark.

```sh
gdbus call --session --dest org.freedesktop.portal.Desktop \
  --object-path /org/freedesktop/portal/desktop \
  --method org.freedesktop.portal.Settings.Read org.freedesktop.appearance color-scheme
```

[Hyprland's session and portal documentation](https://wiki.hypr.land/0.57.0/configuring/extra/systemd/)

From the project root run `./scripts/check.sh`. After signing out of the
graphical session, run `./scripts/run-hyprland.sh` from a TTY. Power actions
are inert in this trial. The trial uses UWSM when installed on systemd and
starts Hyprland directly on other systems. The launcher and terminal use the in-tree fuzzel
and Xibalba profiles. The current mirror rule is specific to CHAAC: it
mirrors HDMI-A-2 on HDMI-A-1 when both are available. Adapt that rule for
other machines.

The parser checks option names and types. During the trial verify the
scrolling commands (`swapcol l`, `colresize +conf`, `fit active`), the four
wallpaper transitions, the Ribbon's focus controls, and the Power menu.
Press **Super+G**, expand a folder, and press **Enter** on a nested directory.
The picker should hide and `pwd` in the new Ghostty window should report that
directory. Press **Super+G**, **Home**, then **Enter** to check `~/Projects`
itself.
The [migration audit](../../docs/migration/README.md#cutover-and-rollback)
records the live links, optional integrations, and rollback.
