#!/bin/sh
# Append one idea from fuzzel to the local inbox.
set -eu

idea=$(fuzzel --config "$KAWIILWM_ROOT/config/fuzzel/fuzzel.ini" \
    --output "$1" --dmenu --prompt-only='Capture idea › ' --cache=/dev/null) || exit 0
case "$idea" in
    *[![:space:]]*) ;;
    *) exit 0 ;;
esac

umask 077
inbox_dir=${XDG_DATA_HOME:-"$HOME/.local/share"}/kawiilwm
if mkdir -p -- "$inbox_dir" &&
    printf -- '- [%s] %s\n' "$(date '+%Y-%m-%d %H:%M %z')" "$idea" >> "$inbox_dir/ideas.md"
then
    notify-send --app-name=KawiilWM 'Idea captured'
else
    notify-send --urgency=critical --app-name=KawiilWM 'Could not save idea' "$inbox_dir/ideas.md"
    exit 1
fi
