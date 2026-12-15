#!/bin/sh
# Launch the project from a logged-in TTY, without installing dotfiles.
set -eu

if [ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}${HYPRLAND_INSTANCE_SIGNATURE:-}" ] || ! [ -t 0 ]; then
    printf '%s\n' 'Use a logged-in TTY outside an existing graphical session.' >&2
    exit 1
fi

KAWIILWM_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
export KAWIILWM_ROOT
# Keep the candidate Power menu inert for a trial session.
export CHAACUX_POWER_PREVIEW=1
exec start-hyprland -- --config "$KAWIILWM_ROOT/config/hyprland/hyprland.lua"
