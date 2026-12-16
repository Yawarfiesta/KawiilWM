#!/bin/sh
# Launch KawiilWM from a logged-in TTY, without installing dotfiles.
set -eu

if [ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}${HYPRLAND_INSTANCE_SIGNATURE:-}" ] || ! [ -t 0 ]; then
    printf '%s\n' 'Use a logged-in TTY outside an existing graphical session.' >&2
    exit 1
fi

KAWIILWM_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
export KAWIILWM_ROOT
# Keep the candidate Power menu inert for a trial session.
export CHAACUX_POWER_PREVIEW=1
config="$KAWIILWM_ROOT/config/hyprland/hyprland.lua"

if [ -d /run/systemd/system ] && command -v uwsm >/dev/null 2>&1; then
    exec uwsm start -e -D Hyprland hyprland.desktop -- --config "$config"
fi

if command -v start-hyprland >/dev/null 2>&1; then
    set -- start-hyprland -- --config "$config"
elif command -v Hyprland >/dev/null 2>&1; then
    set -- Hyprland --config "$config"
else
    printf '%s\n' 'Hyprland is not installed on PATH.' >&2
    exit 1
fi

# Non-systemd hosts (such as Void Linux / runit) need a session D-Bus for
# mako, portals, polkit prompts, and secret-tool / gnome-keyring.
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && command -v dbus-run-session >/dev/null 2>&1; then
    exec dbus-run-session -- "$@"
fi

exec "$@"
