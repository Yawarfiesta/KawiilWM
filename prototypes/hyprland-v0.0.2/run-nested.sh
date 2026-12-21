#!/bin/sh
# Start the ChaacUX Hyprland prototype as a window inside your current
# Wayland session (GNOME or niri). It uses this folder's hyprland.lua and
# leaves ~/.config/hypr, ~/.config/niri and GNOME untouched. Close the window
# or press Alt+Shift+Q to exit.
set -eu
here=$(cd "$(dirname "$0")" && pwd)

if [ -z "${WAYLAND_DISPLAY:-}" ]; then
    echo "Run this from inside a Wayland session (GNOME or niri)." >&2
    exit 1
fi
if ! command -v start-hyprland >/dev/null 2>&1; then
    echo "start-hyprland not found. See README.md for installing Hyprland." >&2
    exit 1
fi

# Distro-specific settings (Fedora, Void, ...) from platform/*.env.
. "$here/platform/detect.sh"
echo "ChaacUX platform layer: $CHAACUX_PLATFORM"

# A private session bus keeps the prototype's portals and notifications
# away from the live session.
cd "$here"
export CHAACUX_HYPR_ROOT="$here"
exec dbus-run-session -- start-hyprland -- --config "$here/hyprland.lua"
