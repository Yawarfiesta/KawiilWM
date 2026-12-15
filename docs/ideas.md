# Next Waybar iteration

- Give main categories more visual weight than their expanded entries. Start
  with Diagnostics: style the clickable label as a control and use a distinct
  surface or divider for the CPU, RAM, and temperature readouts. Keep the
  readouts legible and check the distinction with the drawer open and closed.

- Try an archive-folder HUD for Diagnostics. Keep **Diagnostics** as the main
  label and open a compact panel beneath the bar, with a folder-tab header and
  three stacked rows for CPU, RAM, and CPU temperature. Give each row a current
  value and a small, one-hour line graph. Use a shared time axis and label the
  units (% for CPU and RAM, °C for temperature).
- Keep collection lightweight. Sample Linux counters and the existing
  `k10temp` sensor every 15 seconds with one background sampler tied to the
  preview. Keep only the latest hour, open the HUD on click, and dismiss it
  with Escape. Show the available history during the first hour and leave
  gaps where data is missing.

# Creative workspace parking lot

- Consider a manual reduced-motion switch after the static wallpaper fades
  have been tried in a normal session.
- Revisit a minimal portrait status strip once Read, Dialogue, Memory, and
  Witness have been used on the physical display.
- Defer shaders, complex animations, reactive wallpaper, and new wallpaper
  infrastructure until the functional baseline has been accepted.

# KawiilWM compositor

- Build KawiilWM as a new Wayland compositor, named for K’awiil (God K). This
  is a direction, not a milestone; nothing here is implemented, and Niri stays
  the reference.
- Before any code, write a short scoping note: what Niri's scrolling columns
  cannot do that ChaacUX needs, and which parts (column gutters, realm-aware
  wallpaper, Overview backdrop) are really compositor features rather than
  config.
- Compare foundations first: a wlroots-based compositor or Smithay (Rust), or
  a Niri fork. Check NVIDIA RTX 2070 support on each, since the current
  driver setup is a known risk (see `nvidia-diagnosis.md`).
- Keep the GNOME session and the Niri configuration working throughout.

# KawiilWM on Hyprland (alternative to the section above)

- Instead of a new compositor, KawiilWM could be ChaacUX's Hyprland edition.
  Hyprland 0.57 (installed from the nett00n COPR) has a Lua config and a
  built-in scrolling layout. A minimal trial lives in `config/hyprland/`;
  decide after using it side by side with Niri.
- Compositor-neutral parts carry over: Waybar (via
  `config/waybar/hyprland.json`), Tzolk'in, power panel, mako, polkit agent,
  Ghostty, the SDDM Three Realms theme. Niri-bound parts need a Hyprland
  backend: `three_realms.py`/`live_realms.py` (Niri event stream), Parra,
  the realm Overview.
- Open questions from the KawiilWM spec draft, before any of it is built:
  - Per-window "kawiil-header" title bars are not possible from Lua; they
    need a C++ plugin. Same for `hyprexpo` (overview). Plugins built with
    `hyprpm` must be rebuilt after each Hyprland update.
  - The greetd greeter would replace SDDM, a system service change; keep
    SDDM and use hyprlock only.
  - Wallpaper-derived accent colours conflict with the fixed, restrained
    jade/copper/ochre palette.
  - Avatar art such as "Hunger Emblem" or "Solar Glyph" must be labelled as
    invented, not presented as historical glyphs.
  - The 3/4 medallion overlay (GTK4 layer shell, negative top margin) needs a
    quick test of whether Hyprland clips layer surfaces at the screen edge.

# Why Hyprland (impression from the trial, 2026-12-13)

- Niri feels constrained, a finished ("worked") design to arrange rather than
  build on. Hyprland feels like open space for ChaacUX's own widgets and
  ideas.
- The opportunity: build tools, not tools taped onto tools. Hyprland's Lua
  config is programmable (events, `hyprctl eval`), so ChaacUX parts can be
  designed as one coherent desktop instead of layered on top of another
  compositor's finished model.
- Trade-offs to keep in view: Hyprland's config format has changed between
  versions, so custom parts need upkeep; and an open space invites sprawl,
  so keep building one milestone at a time.
- This is an impression, not a decision; Niri remains the reference until
  the trial is concluded.

# AI workspaces inside DEV

- The [first version](../config/hyprland/README.md#dev-provider-workspaces)
  gives ChatGPT, Claude, Gemini, and Factory/Droid one named workspace each.
  DEV remains the shared workspace for the editor, diffs, and test output.
- Consider a second workspace for a provider when two tasks need separate
  windows and context. Consider adding direct jumps to the Ribbon after
  trying the keyboard and Waybar navigation.
- Evaluate browser routing if each provider gets a dedicated browser profile
  or browser app with its own window class.

# Compartment advisor (app clusters)

- A small local service listens to Hyprland window events (`window.open`,
  `window.active`, `workspace.active`) and records in SQLite which apps are
  used together, in which compartment, and in what order.
- Clusters come from plain statistics (co-occurrence, focus sequences); an AI
  model is optional and only words the proposals, e.g. "Kleopatra opened after
  Feather 9 times this week: add it to Private?"
- Record app classes only, never window titles (they reveal Tor pages and the
  KeePassXC database). Skip the Private compartment entirely.
- Proposals only: never edit `hyprland.lua` without the user's approval.
- Depends on the compartments (`config/hyprland/README.md#compartments`) being
  in daily use first.
