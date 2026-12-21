# KawiilWM Waybar

Hyprland starts Waybar with `hyprland.json` and `style.css`. The
Hyprland profile adds workspace and window controls to the common
widgets in `config.json`. To launch it manually from the project root
in a Hyprland session without a running bar:

```sh
KAWIILWM_ROOT="$PWD" KAWIILWM_SESSION=hyprland CHAACUX_POWER_PREVIEW=1 \
  /usr/bin/python3 -B config/waybar/wallpaper_style.py config/waybar/hyprland.json
```

The manually launched bar keeps power actions inert. Close it with
**Ctrl+C** in the launch terminal.

Workspace cells show the compartment name. A jade underline and slate
fill indicate the active workspace. The window label shortens long
titles. Both side blocks have top and outside edges. A gold and copper wash
fans inward from the outside corners, with a small outward spill below each
island that fades into the desktop. The right group
shows idle inhibition, audio and microphone volume, network status, the tray,
Bluetooth, Noise, Diagnostics, the clock, and the Tzolk’in date. The Tzolk’in
medallion sits at the far right, opposite the Power menu. Click the audio
levels to open the installed `pavucontrol` mixer.

Both Hyprland profiles place the islands' visible borders 42 px in from the
screen edges, aligned with the lower Ribbon. Waybar's surface has a 32 px
margin and the islands add a 10 px inset.

The Hyprland launcher samples the primary screen's wallpaper and updates the
two islands and lower Ribbon with the same accent colors. It checks the
wallpaper reported by `awww` or `swww` every two seconds. With multiple outputs, set
`KAWIILWM_PRIMARY_OUTPUT` to select which wallpaper drives the shared colors.
The bundled System wallpaper uses a dark rose palette, and the Media
wallpaper uses an ember-orange palette.
The base theme and medallions keep their own colors. The standard copper and
gold appear when Pillow is unavailable or there is no readable wallpaper.

The Power and Tzolk’in medallions cast a small diagonal shadow.

The far-left **Power menu** opens from a dark, copper-tinted medallion with a
limestone ⏻ symbol and a black shadow over the copper backing.
Its Lock action uses `swaylock`. Log out ends the current
Hyprland session. Restart and Shut down use `systemctl` on systemd hosts and
elogind’s `loginctl` on hosts such as Void, with the normal inhibitor checks.
The menu omits both entries if the corresponding executable is unavailable.
Log out, Restart, and Shut down require confirmation, with **Cancel** focused
by default. The nested preview blocks all four actions. The idle inhibitor
remains a separate control. See the [Hyprland session guide](../hyprland/README.md) for the candidate session.

**Diagnostics** shows CPU, GPU, and RAM usage with 20 minutes of in-memory
history. **Bluetooth** lists paired devices and their connection and battery
status without changing any devices. **Noise**, immediately to the left of
Diagnostics, measures relative room noise in dBFS. It uses the default
microphone only while the panel is open. Click a tab again or press
**Escape** to close its dropdown. The tabs are aligned for the single-output
reference layout. Use the [nested dropdown preview](../../components/diagnostics/README.md)
to try Noise without reloading your live bar.

The Tzolk’in indicator polls the [standalone calculator](../../components/tzolkin/README.md)
every 30 seconds. The number, name, and 32 px limestone day sign update
together after Oslo midnight. The day sign sits in a 40 px circle with a
2 px copper rim that extends below the visible bar. The fill fades from
copper-tinted obsidian on the right to obsidian on the left. Waybar reserves
52 px so the rim stays visible and clickable.
The tooltip shows the civil date, name convention,
GMT correlation, and glyph credit. If the glyph is unavailable, the text
stays visible. If the command fails, Waybar hides the indicator.
Set `KAWIILWM_ROOT` to the absolute checkout path when launching Waybar
elsewhere. The default checkout path is `$HOME/Projects/KawiilWM`.

The indicator uses Waybar 0.16.0’s embedded image support and the existing
[glyph manifest and licensed previews](../../components/tzolkin/glyphs/README.md).
The Imix predecessor’s unnamed font remains an open provenance question.

Waybar 0.16.0 sends the custom module’s tooltip to GTK as Pango text
markup. Its embedded image directive applies to the bar label. The
existing tooltip stays text-only. Click the indicator to open a GTK 3
inset with a 120 px copper sign. It renders the manifest’s original SVG
at display scale with the bar’s copper color and can fall back to the
existing copper PNG. The GTK 3 layer-shell inset opens below the bar at the upper right. The Fedora reference host already provides
`gtk-layer-shell` with the `GtkLayerShell-0.1` typelib. Only 23–27 November
2026 (Europe/Oslo) show the dated notes. The note links open John Montgomery’s
day-sign catalog and the Komon Tohil K’iche’ day keepers’ own account of the
Chol Q’ij, published by the Smithsonian National Museum of the American
Indian. The modern ChaacUX invitation is text in the inset. Repeated clicks
focus the same inset. Press
**Escape** or select **Close** to dismiss it independently of Waybar.
[Waybar custom module and tooltip implementation](https://github.com/Alexays/Waybar/blob/0.16.0/src/modules/custom.cpp)
[Waybar label implementation](https://github.com/Alexays/Waybar/blob/0.16.0/src/ALabel.cpp)

The candidate omits battery and backlight indicators because the host exposes
neither, and omits the inactive power-profiles service.

Update [the shared palette](../../themes/palette.toml) first when changing colors,
then sync [the GTK color definitions](palette.css). Layout and state styles
live in [style.css](style.css).
