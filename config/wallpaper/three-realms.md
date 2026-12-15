# Three Realms workspace wallpapers

`three_realms.py` maps Niri’s displayed workspace indices **1**, **2**, and
**3** to local **Celestial**, **Terrestrial**, and **Xibalba** wallpapers using
temporary Parra 0.2.1 overrides (`parra set --no-save --output`). Leaving the
mapped workspaces (for example, workspace 4+) or stopping the watcher restores
each output’s recorded Parra wallpaper (`parra restore --output`).

The Overview backdrop runs on a separate Niri backdrop surface, and Niri
layout changes stay separate from wallpaper switching.

## Artwork and provenance policy

[`three_realms.toml`](three_realms.toml) defaults to the local pack under
`~/Downloads/ChaacUX-Three-Realms/` (`celestial/composite.png`,
`terrestrial/composite.png`, `xibalba/composite.png`). Original artwork stays
local and is never committed to this repository; the local pack’s `README.txt`
does not declare redistribution terms, so treat the images as local-only assets.

You can point any realm at a different local image (for example, files under
`~/.config/niri/assets/`) by copying `three_realms.toml` outside the repository
and passing `--config PATH` or setting `CHAACUX_REALMS_CONFIG`, or override the
pack folder with `--pack PATH` / `CHAACUX_REALMS_PACK`.

## Framing and Parra motion

- **`fit` (default):** Scales each 3:1 panorama (`2172×724`) to fit inside a
  `1920×1080` obsidian (`#111619`) canvas without clipping either end, caching
  the prepared PNGs atomically under `${XDG_CACHE_HOME:-~/.cache}/chaacux/realms/`.
- **`native`:** Passes each source image directly to Parra so Parra covers the
  full output height and pans horizontally across the panorama.
- **Motion and blur:** [`parra-reduced-motion.toml`](parra-reduced-motion.toml)
  is the chosen Three Realms Parra profile (disabling vertical/horizontal
  parallax shift and setting `crop-ratio = 1.0`, while keeping Parra’s default
  non-empty workspace blur and Overview clear behavior). In live use, Parra
  continues to use `~/.config/parra/niri.toml` unless you explicitly adopt
  `parra-reduced-motion.toml`.

## Nested preview (safe, isolated)

From the repository root, inside a graphical session:

```sh
# Validate config and local artwork paths without touching Parra
python3 -B config/wallpaper/three_realms.py --check

# Preview with reduced motion (default) and fit framing
python3 -B config/wallpaper/preview_realms.py

# Render all three realms from their local scenes
python3 -B config/wallpaper/preview_realms.py --layered-realms

# Animate the real PNG layers in nested Niri
python3 -B config/wallpaper/preview_realms.py --layered-realms --animate-pan

# Render workspace 2 from the local Terrestrial scene
python3 -B config/wallpaper/preview_realms.py \
  --terrestrial-scene "$HOME/Downloads/ChaacUX-Three-Realms/terrestrial"

# Compare with your live ~/.config/parra/niri.toml motion/blur config
python3 -B config/wallpaper/preview_realms.py --live-motion

# Compare native cover framing
python3 -B config/wallpaper/preview_realms.py --framing native --live-motion
```

Inside the nested Niri window, use **Alt+1** (Celestial), **Alt+2**
(Terrestrial), **Alt+3** (Xibalba), **Alt+4** (Fallback — verifies
`parra restore` back to a saved obsidian image), and **Alt+Up/Down**. Close the
window or press **Alt+Shift+Q** to exit. The Parra modes use a private socket,
state, and cache. All preview modes run inside nested Niri.

With `--layered-realms`, workspaces 1–3 use the `scene.toml` beside each
configured image. With `--terrestrial-scene DIR`, only workspace 2 uses the
scene from `DIR`. Each scene needs three distinct PNG layers at the declared
dimensions, ordered back to front with an opaque base.

Each layered realm starts at its center frame. Use **Alt+Left/Right** to step
through the visible realm's left, center, and right frames. Positions stop
at either end and are remembered independently when you move between realms
with **Alt+Up/Down**. The preview swaps baked frames in place and removes
them when you close the window. Run without either scene option to preview
the configured composites.

`--animate-pan` selects a private GTK 3 layer-shell renderer. It eases each
horizontal step over 360 ms, draws the three PNGs independently at their
declared depths, and returns to the obsidian background on workspace 4.
Use `--layered-realms` alone or with `--reduced-motion` for instant baked
steps through Parra. The animated mode needs the same GTK 3, GI, Cairo, and
GtkLayerShell runtime used by the desktop panels.

## Automated tests

```sh
python3 -B -m unittest discover -s config/wallpaper -v
```

## Live activation and rollback (opt-in)

### Layered landscape

`live_realms.py` presents the animated PNG layers on one configured Niri
output. Keep the composite watcher and Parra running underneath. The
layered surface is visible on workspaces 1–3 and hides on workspace 4 and
other unmapped workspaces, exposing the saved Parra wallpaper. The layered
surface is drawn independently of Parra's blur.

Run `python3 -B config/wallpaper/live_realms.py --check` and confirm the
output name with `niri msg outputs`. Back up the active Niri configuration,
then add the startup line and include using the absolute checkout path.

```kdl
spawn-at-startup "/usr/bin/python3" "-B" "/absolute/path/to/chaacux/config/wallpaper/live_realms.py" "--output" "HDMI-A-1"
include "/absolute/path/to/KawiilWM/prototypes/niri-reference/config/niri/realm-pan.kdl"
```

The included bindings use `${CHAACUX_ROOT:-$HOME/Projects/chaacux}` for
the checkout. Adjust the path in the bindings or set `CHAACUX_ROOT` for
Niri if the checkout lives elsewhere. Validate the candidate with
`niri validate -c PATH`. After applying it, start the same command with
`niri msg action spawn --` to activate it without signing out.

Use **Super+Alt+Left/Right** for horizontal steps and the existing workspace
shortcuts to change realms. Add `--reduced-motion` to the startup command for
discrete steps. To roll back, restore the validated Niri backup and send
`TERM` to the `live_realms.py` instance started for the output. The Parra
watcher continues to provide the composite wallpapers.

### Focus-following Overview

To replace a fixed `swaybg` Overview backdrop, add `--overview-fallback PATH`
to the existing `live_realms.py` startup command. Use the absolute path to
the local fallback image (on the reference setup, Parra's saved `heaven.jpg`).
The renderer shows a centered, still rendition of the focused workspace's
realm on the configured output. Workspaces outside 1–3 use the supplied
image. The manual pan hotkeys continue to move only the workspace landscape.

Include the backdrop rule using the absolute checkout path:

```kdl
include "/absolute/path/to/KawiilWM/prototypes/niri-reference/config/niri/realm-overview.kdl"
```

Back up the active config. In the candidate, remove only the old Overview
`swaybg` startup entry and its `place-within-backdrop` rule. Run
`live_realms.py --check --overview-fallback PATH` and validate the candidate
with `niri validate -c PATH` before applying it. Restart only `live_realms.py`
using the updated startup command, then stop the old `swaybg` instance once
`niri msg layers` shows `chaacux-realm-overview`.

**Rollback:** Restore the validated pre-Overview Niri config, restart
`live_realms.py` without `--overview-fallback`, and start the original
`swaybg` command. Leave the composite watcher, Parra, and Waybar running.

### Composite watcher

Do **not** run `three_realms.py` and `earth_realm.py` on the same display at
the same time (`three_realms.py` refuses to start if `earth_realm.py` holds its
runtime lock).

To switch from `earth_realm.py` to `three_realms.py` after verifying the nested
preview:

1. Back up `~/.config/niri/config.kdl` first.
2. Replace only the `earth_realm.py` `spawn-at-startup` entry with:

   ```kdl
   spawn-at-startup "/usr/bin/python3" "-B" "/absolute/path/to/chaacux/config/wallpaper/three_realms.py"
   ```

3. Validate before activating: `niri validate -c ~/.config/niri/config.kdl`.
4. To switch the running session without logging out, stop `earth_realm.py`
   (`TERM`) so it restores its override, then launch `three_realms.py` via
   `niri msg action spawn -- /usr/bin/python3 -B /absolute/path/to/chaacux/config/wallpaper/three_realms.py`.
5. Optional reduced motion live: back up `~/.config/parra/niri.toml` before
   replacing it with `config/wallpaper/parra-reduced-motion.toml`, validate with
   `parra daemon --backend niri --config ~/.config/parra/niri.toml --check`, and
   run `parra reload`.

**Rollback:** Restore the backed-up `~/.config/niri/config.kdl` (and
`~/.config/parra/niri.toml` if changed), validate with `niri validate -c`, send
`TERM` to `three_realms.py` (which automatically restores all overridden
outputs; if interrupted abruptly, run `parra restore --output HDMI-A-1`), and
optionally restart `earth_realm.py`.
