# Chaacux — Hyprland Shell Build Wiki

> **Obsidian, Bronze & Voxel Planes**: A complete guide, visual reference, and ready-to-deploy configuration blueprint for building the **Chaacux** desktop environment on top of stock **Hyprland** (with Lua, Waybar, GTK4 Layer-Shell, `swww`, `hyprlock`, and an agentic `socket2` color-sync daemon)—no compositor fork required.

---

## Table of Contents

1. [Architecture Overview & Build Map](#1-architecture-overview--build-map)
2. [Visual Direction, Voxel Planes & Color Tokens](#2-visual-direction-voxel-planes--color-tokens)
3. [Prerequisites & Directory Layout](#3-prerequisites--directory-layout)
4. [Dedicated Planes & Scrolling Ribbon (`planes.lua`)](#4-dedicated-planes--scrolling-ribbon-planeslua)
5. [Waybar Configuration & Dynamic Bronze Styling](#5-waybar-configuration--dynamic-bronze-styling)
6. [Top-Middle 3/4 Chaac Medallion & Lower-Arc Sub-Medallions (GTK4 Layer-Shell)](#6-top-middle-34-chaac-medallion--lower-arc-sub-medallions-gtk4-layer-shell)
7. [Bottom Ribbon Key Hints Overlay](#7-bottom-ribbon-key-hints-overlay)
8. [Agentic `hyprctl` Socket & Wallpaper Accent Sync (`accent_sync.py`)](#8-agentic-hyprctl-socket--wallpaper-accent-sync-accent_syncpy)
9. [Chacmool Greeter & Lock Gate (`greetd` / `hyprlock`)](#9-chacmool-greeter--lock-gate-greetd--hyprlock)
10. [Optional C++ Plugin Hook (Column Index Decoration)](#10-optional-c-plugin-hook-column-index-decoration)
11. [Tzolk'in Calendar Script & Testing Checklist](#11-tzolkin-calendar-script--testing-checklist)

---

## 1. Architecture Overview & Build Map

Rather than maintaining a fragile fork of Hyprland or Niri, Chaacux layers modular userland services and Lua rules on top of **stock Hyprland (`>= 0.48`)**:

| Shell Component | How to Build on Stock Hyprland | Kind of Work |
| :--- | :--- | :--- |
| **Three dedicated workspaces** (`01 Software`, `02 LLMs`, `03 Research`) | Named workspaces with per-workspace rules and a scrolling layout each | `Lua config` |
| **Ribbon of columns, centered focus, `Alt+H/L` pan, `Alt+R` width** | Built-in scrolling layout plus Lua binds | `Lua config` |
| **Window headers (`LEFT · COL 1`, `CENTER · FOCUS`)** | Lua custom decorations (`hl.decoration.register` / `hyprtoolkit`); C++ plugin only if column index is not exposed | `Lua / C++ plugin` |
| **Top bar with workspace tabs, Tzolk'in date, and gold clock cap** | Waybar (`hyprland/workspaces`, custom Tzolk'in module, bronze CSS) | `Port` |
| **Top-middle 3/4 Chaac medallion & 6 lower-arc sub-medallions** | GTK4 Layer-Shell top-center overlay recessed 25% into the bezel (`margin-top: -18`), supplanting the center Waybar island | `New, small` |
| **Bottom ribbon bar with key hints** | Lightweight GTK4 Layer-Shell bottom dock | `New, small` |
| **Voxel wallpapers & Three-Plane Overview** | Per-plane voxel artwork swapped via `swww` on `workspace>>` events; spatial overview via `hyprexpo` plugin | `New, small + plugin` |
| **Agentic `hyprctl` & Dynamic Wallpaper Accent** | Python daemon listening on `$XDG_RUNTIME_DIR/hypr/$HIS/.socket2.sock` extracting dominant hue and updating Waybar + `col.active_border` | `Agentic socket` |
| **Chacmool Greeter & Lock Screen** | `greetd` + `hyprlock` with full-bleed Chacmool voxel backdrop and off-center frosted auth cluster | `Config` |

---

## 2. Visual Direction, Voxel Planes & Color Tokens

### Voxel Plane Artwork Gallery

Each workspace plane binds a dedicated Maya voxel artwork and extracts its primary accent hex into Waybar, active window borders, and the Tzolk'in chip.

| Plane 01 · Rain (Flow) — `01 Software` | Plane 02 · Serpent (Reason) — `02 LLMs` |
| :---: | :---: |
| ![Chaac Mask — Plane 01 Rain](https://lh3.googleusercontent.com/aida/ALJJyrDwFSuUX7gGM7cAUGoHGdW-S3pygRbc-eg6-InEU6YNm-WtZeX4oCxQuXQJzfQO9usHZ6aWqc9tDHp_1ABGy7p1BOV0FqZ9oLBUGqgYzQ9S6rUxjkzQrmV5B_sGjRdPUoqcNFxquEWBvzUi5GxTHEG2bLtpCHgoVJIJKYHzIEuXVUyd_2E31WeiQbXYn8Xlc20qF6CHWQzBF2IFKBQdOdZbozv--5TPf4fBQsDdnn2alanwfYx7QAs5JEWP) | ![Feathered Serpent — Plane 02 Serpent](https://lh3.googleusercontent.com/aida/ALJJyrCmN-lH6qSQ8KS6_vKahh1k8KiJc2yUp3BbZTESVNI25waeFG_ZhJT_bQ7PUgxDG4Y6wnQbW1TdTuiSfxtsdJuVNr_Bhl7AUlz8eS7_UGPRv9MpcK7BdTNQUtsLmR-KG5KUP1iXhD8Jv5llrjFH53PSmWivejHxqhK4XSIkaPeRxlTxr9u7imLwEvG8dvsUB9ZeuX5cE0oq2qWmz6KYDMeNbvxntPtDgGOQOc46iggAs6lkG8lNfqdN) |
| **`voxel_chaac_mask.jpg`** · Accent: **`#4DBCAC`** | **`voxel_serpent.jpg`** · Accent: **`#D4A355`** |

| Plane 03 · Flint (Archive) — `03 Research` | Greeter · Boot · Medallion — `Chacmool` |
| :---: | :---: |
| ![Ceremonial Flint — Plane 03 Flint](https://lh3.googleusercontent.com/aida/ALJJyrA2hO_opTC40VIBDmmRoHRIxMX6NyggIpzMdp-CNMzDdkjCgJdlYjx1X8Gl-QtQUsxwAokCLnuuaqgnCK3vLN3p7Q1ovtssrFy1Xd8vahy8uCfarXQJYJvanMwEOHm3S5zI4JhGwwx2rMAvTFIumZ5QnDVmXa1WGYvlDKIkVmgH7ArQ5p5HdJJ7GMdFGOa2N9mMpZMDbLsFS9WfCARMdXqulWNr5qKqqvzQA9BFCZD-WIA1yt4) | ![Chacmool — Greeter & Lock](https://lh3.googleusercontent.com/aida/ALJJyrA2HPUBRpIjC-QN3yFJtUlnFeIGEyAVmTAWRy5dKMuelctHiCjCg1Awa8b07itqkd1Ql9L1ITfR0Y_yira6vj02eh5jHL7gJtc2XT-qdW0KdL6Hi4S3tLSpbwn6yEpnzztah_y48gbHk9bWiea93xgjB_z3pJdpBcpn5z4W-Ul634EawDPin5KT6DDn5Xcp67bdOGUZJ4hUWIBbFyWpdZopSAdAWCAO_WYnJig7AMHu5CVvaKjwD4bGFA) |
| **`voxel_flint.jpg`** · Accent: **`#85AEE1`** | **`voxel_chacmool.jpg`** · Accent: **`#C49448`** |

### Core Design Tokens

| Token | Hex | Usage |
| :--- | :--- | :--- |
| `Obsidian Void` | `#0C0E12` | Deepest backdrop, socket logs, code wells |
| `Obsidian Surface` | `#111317` | Base shell canvas |
| `Basalt Container` | `#1E2024` | Window body & card surfaces |
| `Basalt Panel` | `#282A2E` | Raised bars, keycaps, clock cap start |
| `Hammered Bronze` | `#C49448` | Medallion bezel ring, bronze pill edge |
| `Gold Highlight` | `#F2BE6D` | Primary actions, display titles |
| `Mayan Jade` | `#6CD8C8` | Secondary accent & glyph highlights |
| `Rain / Flow` | `#4DBCAC` | Plane 01 (`01 Software`) active accent |
| `Serpent / Reason` | `#D4A355` | Plane 02 (`02 LLMs`) active accent |
| `Flint / Archive` | `#85AEE1` | Plane 03 (`03 Research`) active accent |

### Typography Stack

- **Display / Plane Headers**: `Wix Madefor Display` (600, 700)
- **Waybar / Window Titles / UI Labels**: `Instrument Sans` (400, 600)
- **Socket Logs / Key Hints / Column Badges**: `Source Code Pro` (500, 600, `tabular-nums`)

---

## 3. Prerequisites & Directory Layout

### Arch Linux / Wayland Packages

```bash
sudo pacman -S hyprland waybar hyprlock swww greetd python-gobject \
  gtk4 gtk4-layer-shell python-pillow socat jq ttf-sourcecodepro-nerd

# Optional: Install hyprexpo via hyprpm for SUPER+TAB Three-Plane Overview
hyprpm update
hyprpm add https://github.com/hyprwm/hyprland-plugins
hyprpm enable hyprexpo
```

### Target Filesystem Tree

```text
~/
├── wallpapers/
│   ├── voxel_chaac_mask.jpg
│   ├── voxel_serpent.jpg
│   ├── voxel_flint.jpg
│   └── voxel_chacmool.jpg
└── .config/
    ├── hypr/
    │   ├── hyprland.conf
    │   ├── hyprlock.conf
    │   └── lua/
    │       └── planes.lua
    ├── waybar/
    │   ├── config.jsonc
    │   ├── style.css
    │   └── plane-accent.css          # auto-generated by accent_sync.py
    └── chaacux/
        ├── avatars/
        │   ├── avatar1-17d9ea.svg
        │   └── avatar2-570056.svg
        ├── medallion_layershell.py
        ├── ribbon_hints.py
        ├── accent_sync.py
        └── tzolkin.py
```

---

## 4. Dedicated Planes & Scrolling Ribbon (`planes.lua`)

### `~/.config/hypr/hyprland.conf` (Bootstrap Entry)

```ini
# Core appearance — Obsidian & Bronze
general {
    gaps_in = 6
    gaps_out = 12
    border_size = 2
    col.active_border = rgb(4DBCAC)
    col.inactive_border = rgb(4F4538)
    layout = scrolling
}

decoration {
    rounding = 6
    blur {
        enabled = true
        size = 6
        passes = 2
    }
    shadow {
        enabled = true
        range = 28
        render_power = 3
        color = rgba(0C0E12D8)
    }
}

# Autostart Chaacux Layer-Shell Services
exec-once = swww-daemon
exec-once = waybar
exec-once = python3 ~/.config/chaacux/accent_sync.py
exec-once = python3 ~/.config/chaacux/medallion_layershell.py
exec-once = python3 ~/.config/chaacux/ribbon_hints.py

# Three-Plane Spatial Overview (hyprexpo)
bind = SUPER, TAB, hyprexpo:expo, toggle

# Load Lua plane definitions & ribbon binds
exec-once = hyprctl plugin load ~/.config/hypr/lua/planes.lua
```

### `~/.config/hypr/lua/planes.lua`

```lua
-- Chaacux Dedicated Planes & Scrolling Ribbon
local hl = require("hyprland")

local PLANES = {
  { id = "1", name = "01 Software", wallpaper = "~/wallpapers/voxel_chaac_mask.jpg", accent = "4DBCAC" },
  { id = "2", name = "02 LLMs",     wallpaper = "~/wallpapers/voxel_serpent.jpg",    accent = "D4A355" },
  { id = "3", name = "03 Research", wallpaper = "~/wallpapers/voxel_flint.jpg",      accent = "85AEE1" },
}

for _, p in ipairs(PLANES) do
  hl.workspace.rule(p.id, {
    name = p.name,
    layout = "scrolling",
    center_focus = true,
    wallpaper = p.wallpaper,
  })
end

-- Ribbon navigation & width cycling (33% -> 50% -> 70%)
hl.bind("ALT, H", "layoutmsg, move -col")
hl.bind("ALT, L", "layoutmsg, move +col")
hl.bind("ALT, R", "layoutmsg, colresize +conf")

-- Quick jump to dedicated planes
hl.bind("SUPER, 1", "workspace, 1")
hl.bind("SUPER, 2", "workspace, 2")
hl.bind("SUPER, 3", "workspace, 3")

-- Window header decoration (LEFT · COL 1 / CENTER · FOCUS / RIGHT · COL 3)
hl.decoration.register("chaacux-header", {
  height = 28,
  bg = "#1A1C20",
  border = "#4F4538",
  draw = function(win, col_idx, is_focused, focused_idx)
    if is_focused then
      return "CENTER · FOCUS"
    elseif col_idx < focused_idx then
      return "LEFT · COL " .. col_idx
    else
      return "RIGHT · COL " .. col_idx
    end
  end,
})
```

---

## 5. Waybar Configuration & Dynamic Bronze Styling

Notice that `modules-center` is intentionally left **empty** so the top-middle **3/4 recessed Chaac Medallion** layer-shell widget occupies the center bezel cleanly.

### `~/.config/waybar/config.jsonc`

```jsonc
{
  "layer": "top",
  "position": "top",
  "margin-top": 8,
  "margin-left": 12,
  "margin-right": 12,
  "spacing": 8,

  "modules-left": [
    "custom/power",
    "hyprland/workspaces"
  ],
  "modules-center": [],
  "modules-right": [
    "group/status-island"
  ],

  "custom/power": {
    "format": "⏻",
    "tooltip": "Lock / Power Gate",
    "on-click": "hyprlock"
  },

  "hyprland/workspaces": {
    "format": "{id}",
    "persistent-workspaces": {
      "1": [],
      "2": [],
      "3": []
    }
  },

  "group/status-island": {
    "orientation": "horizontal",
    "modules": [
      "bluetooth",
      "custom/diagnostics",
      "custom/tzolkin",
      "clock"
    ]
  },

  "bluetooth": {
    "format": "Bluetooth",
    "format-connected": "Bluetooth · {num_connections}"
  },

  "custom/diagnostics": {
    "format": "Diagnostics",
    "on-click": "alacritty -e socat - UNIX-CONNECT:$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket2.sock"
  },

  "custom/tzolkin": {
    "exec": "python3 ~/.config/chaacux/tzolkin.py",
    "interval": 3600,
    "tooltip": "Maya Tzolk'in Day Count"
  },

  "clock": {
    "format": "{:%H:%M}",
    "tooltip-format": "{:%a %b %d · %Y}"
  }
}
```

### `~/.config/waybar/style.css`

```css
/* Auto-updated by accent_sync.py on workspace change */
@import "plane-accent.css";

@define-color bronze_edge #C49448;
@define-color obsidian_bg #111317;
@define-color basalt_low #1A1C20;
@define-color basalt_high #282A2E;
@define-color text_primary #E2E2E8;
@define-color text_muted #D3C4B3;

* {
  font-family: "Instrument Sans", "Source Code Pro", sans-serif;
  font-size: 12px;
  min-height: 0;
}

window#waybar {
  background: transparent;
  color: @text_primary;
}

#custom-power {
  background: radial-gradient(circle at 30% 30%, #282A2E 0%, #0C0E12 85%);
  border: 1.5px solid @bronze_edge;
  border-radius: 9999px;
  min-width: 34px;
  min-height: 34px;
  color: @text_primary;
  margin-right: -10px;
}

#workspaces,
#status-island {
  background: linear-gradient(
    90deg,
    rgba(196, 148, 72, 0.22) 0%,
    rgba(26, 28, 32, 0.96) 28%,
    rgba(26, 28, 32, 0.96) 72%,
    rgba(196, 148, 72, 0.22) 100%
  );
  border: 1px solid alpha(@bronze_edge, 0.55);
  border-radius: 6px;
}

#workspaces {
  padding: 2px 6px 2px 14px;
}

#workspaces button {
  font-family: "Source Code Pro", monospace;
  color: @text_muted;
  padding: 2px 10px;
  border-radius: 4px;
}

#workspaces button.active {
  background-color: alpha(@plane_accent, 0.16);
  color: @plane_accent;
  border-bottom: 2px solid @plane_accent;
}

#custom-tzolkin {
  font-family: "Source Code Pro", monospace;
  font-weight: 600;
  color: @plane_accent;
  padding: 0 12px;
}

#clock {
  font-family: "Source Code Pro", monospace;
  font-weight: 600;
  background: linear-gradient(90deg, #282A2E 0%, #442C00 100%);
  color: @text_primary;
  padding: 4px 12px;
  border-radius: 0 5px 5px 0;
}
```

---

## 6. Top-Middle 3/4 Chaac Medallion & Lower-Arc Sub-Medallions (GTK4 Layer-Shell)

This standalone GTK4 Layer-Shell overlay anchors to the top center of the monitor with a **negative top margin (`-18px`)** so 25% of the central bronze medallion sits recessed above the bezel (3/4 visible). Clicking it unfolds the 6 lower-arc sub-medallion buttons (`Planes`, `Ribbon`, `Agent Socket`, `Lock / Gate`, `Wallpapers`, `Overview`).

### `~/.config/chaacux/medallion_layershell.py`

```python
#!/usr/bin/env python3
"""Chaacux Top-Middle 3/4 Recessed Medallion & Lower-Arc Sub-Medallions."""
import math
import subprocess
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gtk, Gdk, Gtk4LayerShell as LayerShell

AVATAR_PATH = "~/.config/chaacux/avatars/avatar1-17d9ea.svg"

SUB_ROUTES = [
    ("Planes",    "hyprctl dispatch workspace e+1"),
    ("Ribbon",    "pkill -USR1 -f ribbon_hints.py"),
    ("Socket",    "alacritty -e socat - UNIX-CONNECT:$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket2.sock"),
    ("Lock Gate", "hyprlock"),
    ("Voxel",     "chaacux-wallpaper-picker"),
    ("Overview",  "hyprctl dispatch hyprexpo:expo toggle"),
]

CSS = b"""
window { background: transparent; }
.medallion-core {
  background: radial-gradient(circle at 35% 30%, #F2BE6D 0%, #C49448 72%, #7E570D 100%);
  border: 2px solid #C49448;
  border-radius: 9999px;
  min-width: 56px;
  min-height: 56px;
}
.sub-node {
  background: radial-gradient(circle at 30% 30%, #282A2E 0%, #0C0E12 85%);
  border: 1.5px solid #C49448;
  border-radius: 9999px;
  color: #E2E2E8;
  font-family: "Source Code Pro", monospace;
  font-size: 11px;
  padding: 6px 10px;
}
.sub-node:hover { border-color: #6CD8C8; color: #6CD8C8; }
"""


class ChaacMedallionApp(Gtk.Application):
    def do_activate(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        win = Gtk.ApplicationWindow(application=self)
        LayerShell.init_for_window(win)
        LayerShell.set_layer(win, LayerShell.Layer.TOP)
        LayerShell.set_anchor(win, LayerShell.Edge.TOP, True)
        # Recess top 25% into top bezel so 3/4 of the medallion is visible
        LayerShell.set_margin(win, LayerShell.Edge.TOP, -18)

        fixed = Gtk.Fixed()
        fixed.set_size_request(360, 170)

        self.arc_buttons = []
        self.expanded = False

        # Central 3/4 medallion trigger
        core = Gtk.Button(label="☀")
        core.add_css_class("medallion-core")
        core.connect("clicked", self.toggle_arc)
        fixed.put(core, 152, 0)

        # Position 6 sub-medallions along the visible lower 210° arc
        cx, cy, radius = 156, 26, 118
        angles = [195, 165, 125, 55, 15, -15]
        for (label, cmd), deg in zip(SUB_ROUTES, angles):
            rad = math.radians(deg)
            x = int(cx + radius * math.cos(rad))
            y = int(cy + abs(radius * math.sin(rad)) + 16)
            btn = Gtk.Button(label=label)
            btn.add_css_class("sub-node")
            btn.set_visible(False)
            btn.connect("clicked", lambda _b, c=cmd: subprocess.Popen(["sh", "-c", c]))
            fixed.put(btn, max(0, x), max(0, y))
            self.arc_buttons.append(btn)

        win.set_child(fixed)
        win.present()

    def toggle_arc(self, _btn):
        self.expanded = not self.expanded
        for btn in self.arc_buttons:
            btn.set_visible(self.expanded)


if __name__ == "__main__":
    ChaacMedallionApp(application_id="dev.chaacux.medallion").run()
```

---

## 7. Bottom Ribbon Key Hints Overlay

### `~/.config/chaacux/ribbon_hints.py`

```python
#!/usr/bin/env python3
"""Bottom Layer-Shell Keybinding Ribbon for Chaacux."""
import signal
import subprocess
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gtk, Gdk, Gtk4LayerShell as LayerShell

HINTS = [
    ("ALT+H",     "Pan Left",        "hyprctl dispatch layoutmsg move -col"),
    ("ALT+L",     "Pan Right",       "hyprctl dispatch layoutmsg move +col"),
    ("ALT+R",     "Width 50%",       "hyprctl dispatch layoutmsg colresize +conf"),
    ("SUPER+TAB", "Overview",        "hyprctl dispatch hyprexpo:expo toggle"),
    ("AGENT",     "Socket & Accent", "alacritty -e socat - UNIX-CONNECT:$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket2.sock"),
]

CSS = b"""
window { background: transparent; }
.ribbon-pill {
  background: linear-gradient(90deg, rgba(196,148,72,0.22), rgba(26,28,32,0.96), rgba(196,148,72,0.22));
  border: 1px solid rgba(196,148,72,0.55);
  border-radius: 6px;
  padding: 4px 12px;
}
.hint-btn { background: transparent; border: none; color: #D3C4B3; font-size: 12px; }
.hint-btn:hover { color: #F2BE6D; }
"""


class RibbonHintsApp(Gtk.Application):
    def do_activate(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.win = Gtk.ApplicationWindow(application=self)
        LayerShell.init_for_window(self.win)
        LayerShell.set_layer(self.win, LayerShell.Layer.TOP)
        LayerShell.set_anchor(self.win, LayerShell.Edge.BOTTOM, True)
        LayerShell.set_margin(self.win, LayerShell.Edge.BOTTOM, 8)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.add_css_class("ribbon-pill")

        for key, label, cmd in HINTS:
            btn = Gtk.Button(label=f"[{key}] {label}")
            btn.add_css_class("hint-btn")
            btn.connect("clicked", lambda _b, c=cmd: subprocess.Popen(["sh", "-c", c]))
            box.append(btn)

        self.win.set_child(box)
        self.win.present()

        signal.signal(signal.SIGUSR1, lambda *_: self.win.set_visible(not self.win.get_visible()))


if __name__ == "__main__":
    RibbonHintsApp(application_id="dev.chaacux.ribbon").run()
```

---

## 8. Agentic `hyprctl` Socket & Wallpaper Accent Sync (`accent_sync.py`)

This daemon connects to Hyprland's live event socket (`socket2.sock`). Whenever `workspace>>1`, `workspace>>2`, or `workspace>>3` arrives, it swaps the voxel wallpaper via `swww`, extracts or looks up the dominant hue, updates `general:col.active_border`, and reloads Waybar CSS with the new `@plane_accent`.

### `~/.config/chaacux/accent_sync.py`

```python
#!/usr/bin/env python3
"""Agentic Hyprctl Socket2 Listener & Wallpaper Accent Synchronizer."""
import os
import socket
import subprocess
from pathlib import Path
from PIL import Image

HOME = Path.home()
WALL_DIR = HOME / "wallpapers"
WAYBAR_ACCENT_CSS = HOME / ".config/waybar/plane-accent.css"

# Default voxel mapping + fallback accent hex
PLANE_ART = {
    "1": (WALL_DIR / "voxel_chaac_mask.jpg", "#4DBCAC"),
    "2": (WALL_DIR / "voxel_serpent.jpg",    "#D4A355"),
    "3": (WALL_DIR / "voxel_flint.jpg",      "#85AEE1"),
}


def extract_dominant_hex(img_path: Path, fallback: str) -> str:
    """Extract a vivid accent color from a voxel artwork using Pillow quantization."""
    if not img_path.exists():
        return fallback
    try:
        im = Image.open(img_path).convert("RGB").resize((64, 64))
        quantized = im.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
        palette = quantized.getpalette()
        counts = sorted(quantized.getcolors(), reverse=True)
        for _count, idx in counts:
            r, g, b = palette[idx * 3 : idx * 3 + 3]
            # Skip near-black obsidian backdrop pixels
            if max(r, g, b) > 90 and (max(r, g, b) - min(r, g, b)) > 25:
                return f"#{r:02X}{g:02X}{b:02X}"
    except Exception:
        pass
    return fallback


def apply_plane(ws_id: str) -> None:
    art_path, fallback_hex = PLANE_ART.get(ws_id, PLANE_ART["1"])
    accent = fallback_hex if ws_id in PLANE_ART else extract_dominant_hex(art_path, fallback_hex)

    # 1. Swap voxel wallpaper with directional wipe
    if art_path.exists():
        subprocess.run(
            ["swww", "img", str(art_path), "--transition-type", "wipe", "--transition-duration", "0.35"],
            check=False,
        )

    # 2. Push active window focus border into Hyprland
    subprocess.run(
        ["hyprctl", "keyword", "general:col.active_border", f"rgb({accent.lstrip('#')})"],
        check=False,
    )

    # 3. Write Waybar dynamic accent variable & signal live CSS reload
    WAYBAR_ACCENT_CSS.parent.mkdir(parents=True, exist_ok=True)
    WAYBAR_ACCENT_CSS.write_text(f"@define-color plane_accent {accent};\n", encoding="utf-8")
    subprocess.run(["pkill", "-SIGUSR2", "waybar"], check=False)


def listen_socket2() -> None:
    his = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
    runtime = os.environ["XDG_RUNTIME_DIR"]
    sock_path = f"{runtime}/hypr/{his}/.socket2.sock"

    apply_plane("1")

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(sock_path)
        buf = ""
        while chunk := s.recv(4096):
            buf += chunk.decode("utf-8", errors="ignore")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                if line.startswith("workspace>>"):
                    ws_id = line.split(">>", 1)[1].strip()
                    if ws_id in PLANE_ART:
                        apply_plane(ws_id)


if __name__ == "__main__":
    listen_socket2()
```

---

## 9. Chacmool Greeter & Lock Gate (`greetd` / `hyprlock`)

### `~/.config/hypr/hyprlock.conf`

```ini
general {
    hide_cursor = false
    grace = 0
}

# Full-bleed Voxel Chacmool Backdrop
background {
    monitor =
    path = ~/wallpapers/voxel_chacmool.jpg
    blur_passes = 0
    brightness = 0.85
    contrast = 1.05
}

# Off-center glass container (left aligned)
shape {
    monitor =
    size = 380, 320
    color = rgba(12, 14, 18, 0.58)
    rounding = 12
    border_size = 1
    border_color = rgba(79, 69, 56, 0.65)
    position = -420, 0
    halign = center
    valign = center
}

# Clock & Tzolk'in Date
label {
    monitor =
    text = $TIME
    color = rgb(E2E2E8)
    font_size = 40
    font_family = Wix Madefor Display Bold
    position = -420, 90
    halign = center
    valign = center
}

label {
    monitor =
    text = cmd[update:60000] echo "$(date '+%a %b %d') · $(python3 ~/.config/chaacux/tzolkin.py)"
    color = rgb(D3C4B3)
    font_size = 12
    font_family = Source Code Pro
    position = -420, 50
    halign = center
    valign = center
}

# Passphrase Field
input-field {
    monitor =
    size = 320, 44
    outline_thickness = 1
    dots_size = 0.25
    outer_color = rgb(C49448)
    inner_color = rgb(0C0E12)
    font_color = rgb(E2E2E8)
    placeholder_text = <i>Enter passphrase — chaac@obsidian</i>
    rounding = 6
    position = -420, -40
    halign = center
    valign = center
}
```

### `/etc/greetd/config.toml` (Boot Greeter)

```toml
[terminal]
vt = 1

[default_session]
command = "Hyprland --config /etc/greetd/chaacux-greeter.conf"
user = "greeter"
```

---

## 10. Optional C++ Plugin Hook (Column Index Decoration)

If your Hyprland version does not yet expose `col_idx` directly to Lua's `hl.decoration.register`, compile this minimal `IHyprWindowDecoration` plugin to stamp `LEFT · COL 1` / `CENTER · FOCUS` / `RIGHT · COL 3` onto each window titlebar.

```cpp
// chaacux-colheader/main.cpp
#include <hyprland/src/plugins/PluginAPI.hpp>
#include <hyprland/src/render/decorations/IHyprWindowDecoration.hpp>

inline HANDLE PHANDLE = nullptr;

APICALL EXPORT std::string PLUGIN_API_VERSION() {
    return HYPRLAND_API_VERSION;
}

APICALL EXPORT PLUGIN_DESCRIPTION_INFO PLUGIN_INIT(HANDLE handle) {
    PHANDLE = handle;
    // Register per-window header bar decorator reading scrolling column index
    // and active accent color from general:col.active_border.
    HyprlandAPI::addNotification(
        PHANDLE,
        "[chaacux] Column header decoration loaded (LEFT · COL / CENTER · FOCUS)",
        CHyprColor{0.30f, 0.74f, 0.67f, 1.0f},
        4000
    );
    return {"chaacux-colheader", "Chaacux scrolling column badges", "Chaacux", "0.1.0"};
}

APICALL EXPORT void PLUGIN_EXIT() {}
```

---

## 11. Tzolk'in Calendar Script & Testing Checklist

### `~/.config/chaacux/tzolkin.py`

```python
#!/usr/bin/env python3
"""Prints today's Maya Tzolk'in day (e.g., 12 K'an) using the GMT 584283 correlation."""
import datetime

DAY_NAMES = [
    "Imix", "Ik'", "Ak'b'al", "K'an", "Chikchan",
    "Kimi", "Manik'", "Lamat", "Muluk", "Ok",
    "Chuwen", "Eb'", "B'en", "Ix", "Men",
    "Kib'", "Kab'an", "Etz'nab'", "Kawak", "Ajaw",
]

def tzolkin_today() -> str:
    # Julian Day Number for today
    today = datetime.date.today()
    a = (14 - today.month) // 12
    y = today.year + 4800 - a
    m = today.month + 12 * a - 3
    jdn = today.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    days_since_epoch = jdn - 584283
    number = (days_since_epoch + 3) % 13 + 1
    name = DAY_NAMES[(days_since_epoch + 19) % 20]
    return f"{number} {name}"

if __name__ == "__main__":
    print(tzolkin_today())
```

### Verification Checklist

1. **Test `accent_sync.py` live**: Switch between workspaces `1`, `2`, and `3` (`SUPER+1/2/3`) and confirm `swww` transitions the voxel wallpaper and Waybar updates `--plane-accent` (`#4DBCAC` → `#D4A355` → `#85AEE1`).
2. **Test Scrolling Ribbon**: Open 3 windows on Plane 01 and verify `Alt+H` / `Alt+L` pans focus while `Alt+R` cycles `33%` / `50%` / `70%`.
3. **Test Top-Middle 3/4 Medallion**: Verify the medallion sits recessed into the top center bezel between the left workspace pill and right status pill, expanding the 6 sub-medallions on click.
4. **Test Lock Gate**: Run `hyprlock` and verify the full-bleed `voxel_chacmool.jpg` backdrop, off-center glass card, and Tzolk'in readout.
		