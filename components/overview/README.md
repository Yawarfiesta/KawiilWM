# Overview & Background Transformer

KawiilWM's native Hyprland Overview reveals workspace categories vertically
down a carved glyph rail, with each category's primary and sub-workspaces
extending horizontally, while smoothly transforming the full-bleed background
behind the lanes as you navigate (`Super+O`).

## Category lanes & invented glyphs

Each vertical lane is labeled with an **invented geometric vector glyph**
(drawn directly in Cairo; not historical Maya epigraphy) chosen to reflect the
associative role of that category:

- **`compartments` profile**
  - **Media** (`01 Media`) — play-aperture triangle with acoustic waves
  - **DEV** (`02 DEV` → sub-workspaces `05 ChatGPT`, `06 Claude`, `07 Gemini`, `08 Factory/Droid`) — code chevrons framing a central diamond node
  - **System** (`03 System`) — 8-toothed solar telemetry wheel
  - **Private** (`04 Private`) — stepped vault shield with keyhole seal
- **`creative` profile**
  - **Creation Arc** (`01 Inspiration` → `05 Fruition`) — ascending stepped arch with rising apex seed
  - **Exploration** (`06 Experimentation`, `07 Reflection`, `08 Renewal`) — obsidian mirror ring with crescent and ripple
  - **Companion** (`09 Read`, `10 Dialogue`, `11 Memory`, `12 Witness`) — upright portrait folio with witness eye

## Architecture

- [`catalog.py`](catalog.py) — Vertical category specs, root/sub-workspace
  lane builder, live Hyprland JSON snapshots (`hyprctl -j`), Socket 2 event
  filtering, normalized window geometry tiles, and 2D lane navigation. Titles
  on `Private`, `special:`, and `KeePassXC` windows are redacted to app class
  only.
- [`transformer.py`](transformer.py) — The **Background Transformer**,
  evolving smoothstep easing, viewport framing, and multi-layer depth
  compositing from `config/wallpaper/animated_preview.py`. Moving vertically
  across categories glides `pan_y` and crossfades backdrops; moving
  horizontally across sub-workspaces sweeps `pan_x`. Supports single raster
  wallpapers and 3-layer `scene.toml` stacks, sharing accent sampling with
  `config/waybar/wallpaper_style.py`.
- [`overview.py`](overview.py) — Single-instance GTK 3 + `GtkLayerShell`
  overlay with a per-display Unix control socket (`--daemon`, `--toggle`),
  reduced-motion support (`--reduced-motion`), offline `--demo` mode, and
  headless PNG rendering (`--render-png`).

## Controls

| Input | Action |
|---|---|
| `Super+O` | Toggle Overview |
| `Up` / `Down` or `k` / `j` | Move vertically across workspace categories |
| `Left` / `Right` or `h` / `l` | Move horizontally across sub-workspaces in the lane |
| `Tab` / `Shift+Tab` / scroll wheel | Step sequentially across all visible workspaces |
| `Enter` / `Space` / click card or glyph | Switch to selected workspace |
| `m` / `Shift+Enter` / `Shift+click` | Move focused window to selected workspace |
| `1`–`9`, `0`, `F11`, `F12` | Jump directly to a workspace |
| `/` then type | Filter by category, workspace name, number, or app class |
| `Esc` / click outside lanes | Clear filter, or smoothly dismiss Overview |

## Standalone & headless commands

```sh
# Open an interactive preview using sample workspaces (no Hyprland IPC needed)
python3 -B components/overview/overview.py --demo --profile compartments
python3 -B components/overview/overview.py --demo --profile creative

# Render a static frame headlessly for inspection
python3 -B components/overview/overview.py --demo --profile compartments \
  --render-png /tmp/overview-compartments.png
```

## Candidate check

On 21 December 2026, an isolated Hyprland candidate opened Overview with
`Super+O`, accepted navigation and narrowed the display to Claude when
filtering. Escape dismissed the overlay when the filter was clear. Pressing
Enter on the filtered Claude card left Media active. Reduced motion and
moving a window between workspaces still need an interactive check.
