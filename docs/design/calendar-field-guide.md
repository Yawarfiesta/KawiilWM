---
marp: true
theme: default
size: 16:9
paginate: true
title: "ChaacUX: From a date to a day sign"
description: "A five-minute field guide to the desktop and read-only work with Droid CLI."
footer: "CHAACUX   /   DESKTOP FIELD GUIDE"
style: |
  section { background: #f5f0e6; color: #182629; font: 29px/1.32 Arial, Helvetica, sans-serif; padding: 57px 76px; border-top: 9px solid #4fae91; }
  h1, h2 { font-family: Georgia, serif; font-weight: normal; letter-spacing: -1.8px; color: inherit; margin: 0 0 18px; }
  h1 { font-size: 66px; } h2 { font-size: 51px; }
  h3 { font: bold 17px Arial, sans-serif; letter-spacing: 2.5px; color: #286953; margin: 0 0 17px; text-transform: uppercase; }
  p { margin: 10px 0; }
  strong { color: #236752; }
  pre { background: #243238; color: #f5f0e6; border: 0; border-left: 6px solid #c48b59; border-radius: 0; padding: 17px 23px; margin: 15px 0; }
  pre code { font: 25px/1.38 "DejaVu Sans Mono", monospace; background: transparent; color: inherit; }
  code { background: #dde6dc; color: #193931; }
  blockquote { border: 0; border-left: 5px solid #4fae91; padding: 4px 19px; margin: 18px 0 0; color: inherit; font-family: Georgia, serif; }
  blockquote::before, blockquote::after { display: none; }
  footer, section::after { color: #546862; font: bold 13px Arial; letter-spacing: 2px; }
  section.night { background: #111619; color: #eee8da; }
  section.night h3, section.night strong { color: #89d0b7; }
  section.night footer, section.night::after { color: #b7c6ba; }
  section.night :not(pre) > code { background: #243238; color: #e5ddc9; }
---

<!-- _class: night -->

### Field guide · Five minutes

# From a date to a day sign

```text
┌─ Niri workspace ─────────────────────────┐
│  Terminal window      │  Another window  │
├─ Waybar ──────────────┴──────────────────┤
│  1  2  3                 4 Ajaw · 09:41  │
└────────────────────────────▲──────────────┘
                             Who draws this?
```

Follow one label through ChaacUX. Then use Droid CLI to diagnose a missing image without changing the desktop.

<!-- 0:00–0:35. Ask who owns the label: the compositor, the bar, or the calendar calculator? Keep that question open until slide three. The picture is a schematic, not a screenshot. -->

---

### 01 / The desktop

## Niri arranges the windows. Waybar draws the bar.

```text
Niri candidate
  ├─ at startup → waybar     workspaces, window title, status
  └─ on Mod+T   → ghostty    terminal window

Wallpaper preview → swaybg   image behind the windows
```

ChaacUX configures these existing tools; it is not a Linux distribution. Even the wallpaper separates preparation (crop the image) from display.

> **Checkout ≠ live session.** Niri starts `waybar` by name. The preview command explicitly selects the checkout’s Waybar config and CSS.

<!-- 0:35–1:20. Compare prototypes/niri-reference/config.kdl with config/waybar/README.md. The terminal shortcut does not itself select the Xibalba theme. GNOME remains a fallback. -->

---

<!-- _class: night -->

### 02 / The calendar

## One date, two views

```text
21 Dec 2012  →  tzolkin.py calculates 4 Ajaw
                  ├─ waybar.py → label + small copper sign
                  └─ popup.py  → click to see a larger sign
```

Both views use the same calculator. The glyph manifest connects the day name to artwork; the date calculation does not depend on that artwork.

**In the live bar:** Waybar polls every 30 seconds. The calculator uses today’s civil date in Oslo.

<!-- 1:20–2:05. The example can be reproduced with python3 -B components/tzolkin/tzolkin.py 2012-12-21. It prints 4 Ajaw. Waybar consumes JSON from the adapter. Clicking launches the separate GTK popup; it does not enlarge the bar itself. -->

---

### 03 / A diagnostic exercise

## The date appears. The sign does not.

**What can you rule out before touching a configuration file?**

```text
Visible:  4 Ajaw     → the candidate module produced text
Missing:  day sign   → trace Ajaw → manifest → copper PNG
```

Ask Droid: “Where does `waybar.py` fall back to text? Show me the asset it expects for Ajaw. Don’t change or launch anything.”

> **Limit of the evidence:** this reasoning assumes you are looking at the candidate bar. A repo review alone cannot identify the running configuration.

<!-- 2:05–3:00. Pause after asking the question. If the candidate is active, the date does not implicate the arithmetic. A missing or unsuitable image path can leave the text intact. If the expected asset is present, verify the running configuration rather than immediately proposing a fix. -->

---

### 04 / A change-impact exercise

## If copper changes, what follows?

```text
palette.toml     ── manual sync ──→  Ghostty theme
                 └─ manual sync ──→  Waybar palette.css
                                         └─ imported by popup.css
Copper bar PNGs  ── separate assets; the color is in the pixels
```

Changing the palette file alone does **not** recolor the desktop. Updating the shared CSS reaches the popup; it still won’t recolor the small PNGs.

**Ask Droid:** “Which files would a copper change touch? Separate manual edits, inherited styles, and assets. Cite the paths.”

<!-- 3:00–3:55. Follow themes/palette.toml to config/ghostty/Xibalba and config/waybar/palette.css. The popup imports the CSS and normally colors its SVG at display time. The bar's copper PNGs are already rasterized. A human should still judge contrast at real size. -->

---

<!-- _class: night -->

### 05 / Your first Droid session

## Start with one read-only question.

From the ChaacUX checkout, run:

```sh
droid exec "Compare Niri's Waybar startup with the preview command.
Which config does each explicitly select? Cite the files.
Do not launch or change anything."
```

Use `droid exec` **without `--auto`** for a one-off read-only report. For a conversation, start `droid` and state your read-only boundary.

> Let Droid trace dependencies and explain tests. Keep visual judgment and activation with the person at the desktop.

<!-- 3:55–5:00. The quoted shell argument can span lines as shown. Ask the audience to name one question that needs the live desktop rather than the checkout. AGENTS.md records the project's backup and approval rules. Droid Exec reference: https://docs.factory.com/droid-exec/overview.md -->
