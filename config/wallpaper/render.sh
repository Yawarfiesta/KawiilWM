#!/usr/bin/env bash
set -euo pipefail

if (( $# != 1 )); then
  printf 'Usage: bash %s OUTPUT.png\n' "$0" >&2
  exit 2
fi

source_image=${CHAACUX_WALLPAPER_SOURCE:-${XDG_CONFIG_HOME:-$HOME/.config}/niri/assets/Maya Sacred City at Sunrise.png}
read -r source_width source_height < <(magick identify -ping -format '%w %h\n' "$source_image")

# Use the largest exact 16:9 rectangle that fits in the source.
units=$(( source_width / 16 ))
if (( source_height / 9 < units )); then
  units=$(( source_height / 9 ))
fi
if (( units == 0 )); then
  printf 'Source image is too small for a 16:9 crop.\n' >&2
  exit 2
fi
width=$(( units * 16 ))
height=$(( units * 9 ))
crop_x=${CHAACUX_WALLPAPER_X:-$(( (source_width - width) / 2 ))}
crop_y=${CHAACUX_WALLPAPER_Y:-$(( (source_height - height) / 2 ))}

if [[ ! $crop_x =~ ^(0|[1-9][0-9]*)$ || ! $crop_y =~ ^(0|[1-9][0-9]*)$ ]]; then
  printf 'Crop offsets must be non-negative integers.\n' >&2
  exit 2
fi

if (( crop_x > source_width - width || crop_y > source_height - height )); then
  printf 'The %sx%s crop falls outside the %sx%s source.\n' \
    "$width" "$height" "$source_width" "$source_height" >&2
  exit 2
fi

if [[ -e $1 || -L $1 ]]; then
  printf 'Choose a new output path to preserve the existing file.\n' >&2
  exit 2
fi

magick "$source_image" -crop "${width}x${height}+${crop_x}+${crop_y}" +repage \
  -resize 1920x1080 "PNG:$1"
