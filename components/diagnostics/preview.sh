#!/bin/sh
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ]; then
    printf '%s\n' "Run this preview from a graphical session." >&2
    exit 1
fi

export CHAACUX_DIAGNOSTICS_DIR="$here"
export CHAACUX_POWER_PREVIEW=1
CHAACUX_ROOT=$(CDPATH= cd -- "$here/../.." && pwd)
export CHAACUX_ROOT
case "${1:-}" in
    '') bar="$here/waybar.json"; style="$here/waybar.css" ;;
    --live-layout) bar="$CHAACUX_ROOT/prototypes/niri-reference/waybar.json"
                   style="$CHAACUX_ROOT/config/waybar/style.css" ;;
    *) printf '%s\n' "Usage: $0 [--live-layout]" >&2; exit 2 ;;
esac
unset NIRI_SOCKET NIRI_CONFIG
niri validate -c "$here/preview.kdl"
exec dbus-run-session -- niri -c "$here/preview.kdl" -- \
    env GDK_BACKEND=wayland GIO_USE_VFS=local waybar -c "$bar" -s "$style"
