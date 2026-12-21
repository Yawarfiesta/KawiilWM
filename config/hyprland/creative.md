# Creative workspace candidate

The Fedora Hyprland trial lets you move from inspiration to completed work,
capture ideas along the way, and return to an explicitly chosen workspace.
Experimentation, Reflection, and Renewal are independently accessible. Renewal
has no tasks or timers.

| Workspace | Go to | Output | Wallpaper |
|---|---|---|---|
| 01 Inspiration | Super+1 | Primary | Cyan censer |
| 02 Knowledge | Super+2 | Primary | Amber folding codex |
| 03 Creation | Super+3 | Primary | Lavender loom |
| 04 Execution | Super+4 | Primary | Copper Chaahk |
| 05 Fruition | Super+5 | Primary | Jade Maize God |
| 06 Experimentation | Super+6 | Primary | Crimson obsidian mirror |
| 07 Reflection | Super+7 | Primary | Amethyst Ix Chel |
| 08 Renewal | Super+8 | Primary | Turquoise water lily |
| 09 Read | Super+9 | Portrait | Obsidian |
| 10 Dialogue | Super+0 | Portrait | Obsidian |
| 11 Memory | Super+F11 | Portrait | Obsidian |
| 12 Witness | Super+F12 | Portrait | Obsidian |

Hold **Ctrl** with any workspace shortcut to move the focused window there.
Waybar shows the numbers on their assigned display. Hover for each name.
The candidate opens ordinary apps where you launch them. KeePassXC keeps its
scratchpad route.

- **Super+C** opens a themed fuzzel field on the focused output. **Enter** saves
  one timestamped line to `${XDG_DATA_HOME:-$HOME/.local/share}/kawiilwm/ideas.md`.
  **Escape** dismisses it. The inbox is local and uses the user's file permissions.
- **Super+Shift+B** marks your current workspace from 01–05 as the return point.
  **Super+B** returns there from either display. Creation is the default. The
  choice lasts until reloading or leaving the session.
- **Super+T** opens Ghostty with Xibalba and uses your regular shell, including
  the existing `CHAAC@zzz:` prompt where configured. **Super+D** opens fuzzel.
  The compact bar includes Power, Bluetooth, Diagnostics, Tzolk’in, and the clock.

## Try the candidate

Run `./scripts/check.sh` from the checkout. From a logged-in TTY outside the
graphical session, start the candidate with inert power actions.

```sh
KAWIILWM_PROFILE=creative ./scripts/run-hyprland.sh
```

The defaults are `HDMI-A-2` for the primary and `HDMI-A-1` for the portrait
display. Use the connector names from `hyprctl monitors all` to override
`KAWIILWM_PRIMARY_OUTPUT` and `KAWIILWM_PORTRAIT_OUTPUT` in the launch command.
The portrait is placed to the right. The transform defaults to `1`
(90 degrees). Set `KAWIILWM_PORTRAIT_TRANSFORM=3` for the opposite orientation.
If the portrait output is absent, Hyprland can bring those workspaces onto
the available display when summoned.

Leave the trial with **Super+Shift+E**. The standard checkout session is
available via `./scripts/run-hyprland.sh`. The existing graphical login and
the [Niri fallback](../../prototypes/niri-reference/README.md) are still available.

## Compatibility and acceptance

| Component | Candidate integration |
|---|---|
| Hyprland 0.57.2 | Numeric workspace IDs, named persistent workspaces, monitor placement, Lua binds, and per-output workspace events. [Workspace rules](https://wiki.hypr.land/configuring/core/rules/workspace-rules/) · [Lua events](https://wiki.hypr.land/0.57.0/configuring/core/advanced-configuration/events/) |
| Hyprland IPC | Used by Waybar and for candidate checks. The wallpaper hook runs inside Hyprland. [IPC](https://wiki.hypr.land/ipc/) |
| hyprpaper | Upstream documents per-output IPC wallpaper changes and fit modes. Fedora's trial host had awww 0.12.1, so the candidate uses it for short per-output fades. hyprpaper was reviewed against its documentation. [hyprpaper](https://wiki.hypr.land/hypr-ecosystem/user/hyprpaper/) |
| Waybar 0.16.0 | Existing styles and Tzolk’in module with numbered, per-output workspace buttons. [Waybar Hyprland module](https://github.com/Alexays/Waybar/wiki/Module:-Hyprland) |
| Ghostty 1.4.0 and fuzzel 1.15.0 | Xibalba theme, existing launcher profile, and fuzzel's prompt-only dmenu mode for idea capture. [Ghostty configuration](https://ghostty.org/docs/config/reference) · [fuzzel manual](https://man.archlinux.org/man/fuzzel.1.en) |

The trial is complete when all twelve shortcuts lead to the expected named
workspaces, each connected output shows its own background, and saving or
dismissing an idea leaves you in place. Verify that you can mark a
workspace, visit Renewal, and return with one shortcut. Check the bar on
both outputs, launch Ghostty and fuzzel, and exit cleanly.

On Fedora 46, a nested Hyprland 0.57.2 session passed keyboard navigation
for all twelve workspaces, moving a Ghostty window with the keyboard,
marking and returning to a commitment, and saving and cancelling an idea
from the portrait display. The saved file had mode `0600`. All eight
wallpapers appeared on the primary while the portrait kept its own
background. After removing and restoring the virtual portrait output,
workspaces 09–12 returned to it. Hyprland logged a clean keyboard exit.

Waybar stayed legible after the quick dock moved below the bar on the
842 px-wide test output. The test used a private session bus whose
accessibility service could not start. Physical dual-monitor use, fresh
login, and interactive panel and accessibility checks are pending.

[Primary layout screenshot](../../docs/design/illustrations/creative-inspiration.jpg) ·
[Portrait capture screenshot](../../docs/design/illustrations/creative-portrait-capture.png) ·
[Wallpaper contact sheet](../../docs/design/illustrations/creative-wallpapers.jpg)

The [artwork notes](../wallpaper/creative/README.md) describe the reference
images and generated pieces. See the [parking lot](../../docs/ideas.md#creative-workspace-parking-lot)
for deferred ideas.
