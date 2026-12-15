# KawiilWM

KawiilWM brings the ChaacUX desktop components into one project. The current
session runs on Hyprland 0.57 with scrolling columns, voxel wallpapers,
a themed Waybar, and a GTK Ribbon and medallion. The main compartments are
Media, DEV, System, and Private. DEV groups four workspaces for ChatGPT,
Claude, Gemini, and Factory/Droid. The KeePassXC scratchpad remains separate.
KawiilWM is named for K’awiil (God K).

## Check and try the session

Run from the checkout:

```sh
./scripts/check.sh
```

The checks exercise the calendar, diagnostics, wallpaper logic, and historical
prototype. With Hyprland and fuzzel installed they also validate the session
configuration. Python 3.11+ and a host that allows local Unix sockets are
required for the full suite.

For a candidate session, sign out of the graphical desktop and run
`./scripts/run-hyprland.sh` from a logged-in TTY. This starts the project
configuration with the Power menu in preview mode. Press **Super+Shift+E**
to exit. The [session guide](config/hyprland/README.md) lists the bindings and
[dependency inventory](docs/migration/README.md) identifies the required
packages and host settings.

## Project layout

| Path | Purpose |
|---|---|
| `config/hyprland/`, `config/waybar/` | Current session and bar |
| `components/ribbon/`, `components/diagnostics/`, `components/tzolkin/` | Desktop UI and supporting logic |
| `config/wallpaper/`, `assets/`, `themes/` | Compartment and Three Realms artwork, glyphs, and palettes |
| `config/sddm/` | Greeter candidate |
| `prototypes/`, `docs/design/` | Archived Niri and other experiments, plus design references |

KawiilWM starts only Hyprland. The [Niri archive](prototypes/niri-reference/README.md) documents the older previews.

See the [roadmap](ROADMAP.md) for open work and the [migration audit](docs/migration/README.md)
for source decisions and the links that still point to the old checkout.
