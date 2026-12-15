#!/bin/sh
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
config="$here/columns-preview.kdl"
if [ "${1:-}" = "--baseline" ]; then
    config="$here/columns-preview-base.kdl"
    shift
fi
if [ "$#" -gt 1 ] || [ -z "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]; then
    printf '%s\n' "Run from a graphical session: $0 [--baseline] [WALLPAPER]" >&2
    exit 2
fi
wallpaper=${1:-}
baked="$HOME/Downloads/ChaacUX-Three-Realms-Baked/terrestrial-center.png"
if [ -z "$wallpaper" ] && [ -r "$baked" ]; then
    wallpaper="$baked"
fi
if [ -n "$wallpaper" ]; then
    if [ ! -f "$wallpaper" ] || [ ! -r "$wallpaper" ]; then
        printf '%s\n' "Wallpaper must be a readable image file." >&2
        exit 2
    fi
    wallpaper=$(realpath -- "$wallpaper")
fi
unset NIRI_SOCKET NIRI_CONFIG
niri validate -c "$config"

exec dbus-run-session -- niri -c "$config" -- sh -eu -c '
    if [ -n "$1" ]; then
        niri msg action spawn -- swaybg -i "$1" -m fill
    else
        niri msg action spawn -- swaybg -c "#111619"
    fi
    for column in 1 2 3; do
        niri msg action spawn -- env GIO_USE_VFS=local \
            ghostty --config-default-files=false \
            --gtk-single-instance=false --theme="$2" \
            --background-opacity=0.88 --title="Column $column" \
            -e sh -c '"'"'printf "\n  FOLIO %s\n\n  Alt+Left/Right: Focus\n  Alt+O: Overview\n  Alt+Shift+Q: Quit\n" "$1"; exec sleep infinity'"'"' \
            sh "$column"
    done
' sh "$wallpaper" "$here/../../../../config/ghostty/Xibalba"
