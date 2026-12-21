# Maya Sacred City at Sunrise

The existing `Maya Sacred City at Sunrise.png` in Niri’s assets is 2172×724.
The candidate takes a centered 1280×720 crop starting at (446, 2) and scales
it uniformly to 1920×1080 for `HDMI-A-1`. The full panorama remains available
in the source for future positioning.

## Preview and rollback

Run from the repository root in a terminal inside Niri:

```bash
(
  preview_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$preview_dir/wallpaper.png"; rmdir -- "$preview_dir"' EXIT
  bash config/wallpaper/render.sh "$preview_dir/wallpaper.png" || exit 1
  swaybg -o HDMI-A-1 -i "$preview_dir/wallpaper.png" -m fit -c '#111619'
)
```

Press **Ctrl+C** in the launching terminal to stop the preview and return
to Niri’s prior background. The preview uses a temporary crop. Swaybg
draws on the background layer, beneath Waybar and application windows,
and reserves no screen space. Check the crop on an empty workspace with
Waybar visible.

To change the framing, export `CHAACUX_WALLPAPER_X` and
`CHAACUX_WALLPAPER_Y` before previewing. These are the top-left crop
coordinates in source pixels. For the sunrise image, valid offsets are
`0–892` horizontally and `0–4` vertically. Set
`CHAACUX_WALLPAPER_SOURCE` to use a different local source image. The
default is `${XDG_CONFIG_HOME:-$HOME/.config}/niri/assets/Maya Sacred City at Sunrise.png`.
