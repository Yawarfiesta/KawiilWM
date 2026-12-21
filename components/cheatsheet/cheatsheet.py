"""Keyboard reference for the KawiilWM desktop and Void Linux."""
import argparse
import curses
import os
import sys
import textwrap


def sections(creative):
    workspaces = [
        ("Super+1...0 / F11 / F12", "Go to a creative workspace"),
        ("Super+Ctrl+same key", "Move the focused window there"),
        ("Super+C", "Capture an idea"),
        ("Super+B / Super+Shift+B", "Return to / set your return point"),
    ] if creative else [
        ("Super+1...4", "Media / DEV / System / Private"),
        ("Super+5...8", "ChatGPT / Claude / Gemini / Factory"),
        ("Super+Shift+5...8", "Launch the associated provider tool"),
        ("Super+Ctrl+1...9", "Move the focused window to a workspace"),
    ]
    return [
        ("Keys", [
            ("Super+F1", "Open or refocus this cheat sheet"),
            ("Super+G", "Pick a directory in Projects and open a Ghostty shell"),
            ("Super+O", "Toggle Overview and Background Transformer"),
            ("Super+T / Super+D", "Open terminal / launcher"),
            ("Super+H J K L / arrows", "Focus a window or column"),
            ("Super+Ctrl+H / L", "Move the focused column left / right"),
            ("Super+R / Super+Shift+R", "Cycle column width forward / back"),
            ("Super+Ctrl+F / Super+Shift+F", "Fit column / toggle fullscreen"),
            ("Super+V / Super+Q", "Toggle floating / close window"),
            ("Super+S / Super+Ctrl+S", "Show scratchpad / move window into it"),
            ("Print", "Copy a full screenshot to the clipboard"),
            ("Super+Alt+L", "Lock the screen"),
            *workspaces,
        ]),
        ("KawiilWM", [
            ("hyprctl binds", "List the active Hyprland bindings"),
            ("hyprctl clients", "Show windows, classes, and workspaces"),
            ("hyprctl monitors all", "Find output names and monitor modes"),
            ("hyprctl layers", "Inspect Waybar, Ribbon, and wallpaper surfaces"),
            ("hyprctl configerrors", "Check configuration errors"),
            ("hyprctl reload", "Reload the Hyprland configuration"),
            ("./scripts/check.sh", "Run project checks from the checkout"),
            ("./scripts/run-hyprland.sh", "Start the trial from a logged-in TTY"),
            ("awww query", "Inspect displayed wallpapers (swww query on Void)"),
        ]),
        ("Void", [
            ("xbps-query -Rs <term>", "Search package repositories"),
            ("xbps-query -l", "List installed packages"),
            ("xbps-query -o <path>", "Find the owner of an installed file"),
            ("sudo xbps-install -S <pkg>", "Sync indexes and install a package"),
            ("sudo xbps-install -Su", "Update the Void system"),
            ("xbps-pkgdb -a", "Check the installed package database"),
            ("sv status /var/service/*", "Inspect enabled runit services"),
            ("sudo sv restart <service>", "Restart an enabled runit service"),
            ("loginctl session-status", "Inspect the elogind session"),
        ]),
        ("Common", [
            ("command -v <tool>", "Check whether a command is on PATH"),
            ("man <command>", "Open the local manual page"),
            ("lsblk -f", "List disks, filesystems, and mount points"),
            ("df -h", "Show available space on mounted filesystems"),
            ("ip -br addr", "Summarize network addresses"),
            ("wpctl status", "Inspect PipeWire audio devices and streams"),
            ("grim shot.png", "Save a screenshot in the current directory"),
            ("grim - | wl-copy --type image/png", "Copy a full Wayland screenshot"),
            ("wl-paste --list-types", "Inspect Wayland clipboard formats"),
        ]),
    ]


def print_reference(catalog):
    for title, entries in catalog:
        print(f"[{title}]")
        for command, detail in entries:
            print(f"  {command:<34} {detail}")
        print()


def visible_rows(catalog, tab, query, width):
    entries = catalog[tab][1]
    if query:
        entries = [
            (command, f"[{title}] {detail}")
            for title, rows in catalog for command, detail in rows
            if query.casefold() in f"{title} {command} {detail}".casefold()
        ]
    for command, detail in entries:
        if width >= 76:
            for index, line in enumerate(textwrap.wrap(detail, width - 38)):
                yield f"{command if index == 0 else '':<35}   {line}"
        else:
            yield from textwrap.wrap(command, width)
            yield from textwrap.wrap(detail, width - 2, initial_indent="  ", subsequent_indent="  ")


def display(screen, catalog, profile):
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    jade = copper = curses.A_BOLD
    if curses.has_colors() and "NO_COLOR" not in os.environ:
        curses.start_color()
        try:
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_GREEN, -1)
            curses.init_pair(2, curses.COLOR_YELLOW, -1)
        except curses.error:
            pass
        else:
            jade |= curses.color_pair(1)
            copper |= curses.color_pair(2)

    tab, offset = 0, 0
    query, editing = "", False
    while True:
        height, width = screen.getmaxyx()
        screen.erase()

        def put(y, x, value, style=0):
            if y < height and x < width - 1:
                screen.addnstr(y, x, value, width - x - 1, style)

        if height < 12 or width < 40:
            put(0, 0, "Resize to 40 x 12. Esc closes.", curses.A_BOLD)
            capacity, limit = 1, 0
        else:
            compact = height < 20
            title_row = 0 if compact else 1
            tabs_row = 2 if compact else 4
            body_row = 4 if compact else 7
            if not compact:
                put(0, 3, "_", jade)
                put(2, 7, profile)
            put(title_row, 2, "[_]", jade)
            put(title_row, 7, "KawiilWM cheat sheet", copper)
            column = 2
            for index, (title, _) in enumerate(catalog):
                label = f"{index + 1} {title}"
                active = not query and not editing and index == tab
                put(tabs_row, column, label, jade | curses.A_REVERSE if active else 0)
                column += len(label) + 2

            rows = list(visible_rows(catalog, tab, query, width - 4))
            footer_row = height - (1 if compact else 2)
            capacity = footer_row - body_row - 1
            limit = max(0, len(rows) - capacity)
            offset = min(offset, limit)
            heading = f"/ {query}{'_' if editing else ''}" if editing or query else catalog[tab][0]
            if not compact or editing or query:
                put(body_row - 1, 2, heading, jade)
            for y, line in enumerate(rows[offset:offset + capacity], body_row):
                put(y, 2, line)
            if not rows:
                put(body_row, 2, "No matches.")
            if limit:
                put(footer_row - 1, 2, f"{offset + 1}-{min(offset + capacity, len(rows))} of {len(rows)}")
            if editing:
                keys = "Type search  Enter keep  Esc clear"
            elif query:
                keys = "Up/Down scroll  / edit  Esc clear"
            else:
                keys = "1-4 tabs  j/k scroll  / find  Esc exit"
            put(footer_row, 2, keys, copper)

        screen.refresh()
        key = screen.get_wch()
        if key == "\x1b":
            if query or editing:
                query, editing, offset = "", False, 0
            else:
                return
        elif editing:
            if key in ("\n", "\r", curses.KEY_ENTER):
                editing = False
            elif key in ("\x7f", "\b", curses.KEY_BACKSPACE):
                query, offset = query[:-1], 0
            elif isinstance(key, str) and key.isascii() and key.isprintable():
                query, offset = (query + key)[:80], 0
        elif key == "q":
            return
        elif key == "/":
            editing = True
        elif isinstance(key, str) and key in "1234":
            tab, offset, query = int(key) - 1, 0, ""
        elif key in (curses.KEY_DOWN, "j"):
            offset = min(offset + 1, limit)
        elif key in (curses.KEY_UP, "k"):
            offset = max(offset - 1, 0)
        elif key == curses.KEY_NPAGE:
            offset = min(offset + capacity, limit)
        elif key == curses.KEY_PPAGE:
            offset = max(offset - capacity, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plain", action="store_true", help="print a text reference")
    args = parser.parse_args()
    creative = os.environ.get("KAWIILWM_PROFILE") == "creative"
    catalog = sections(creative)
    if args.plain or not (sys.stdin.isatty() and sys.stdout.isatty()) or os.environ.get("TERM") in (None, "", "dumb"):
        print_reference(catalog)
    else:
        os.environ.setdefault("ESCDELAY", "25")
        profile = "Creative profile" if creative else "Compartments profile"
        try:
            curses.wrapper(display, catalog, profile)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
