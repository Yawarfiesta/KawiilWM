"""Open a Ghostty shell in a directory from your projects tree."""

import argparse
import curses
import os
from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys
import unicodedata


@dataclass(frozen=True)
class Row:
    path: Path
    prefix: str
    depth: int
    linked: bool = False


def read_tree(root, expanded, hidden):
    rows, unreadable = [Row(root, "", 0)], set()

    def walk(parent, prefix, depth):
        try:
            with os.scandir(parent) as children:
                entries = [
                    (Path(entry.path), entry.is_symlink())
                    for entry in children
                    if entry.name != ".git" and (hidden or not entry.name.startswith("."))
                    and entry.is_dir()
                ]
        except OSError:
            unreadable.add(parent)
            return
        entries.sort(key=lambda entry: (entry[0].name.casefold(), entry[0].name))
        for i, (path, linked) in enumerate(entries):
            last = i == len(entries) - 1
            rows.append(Row(path, prefix + ("└─ " if last else "├─ "), depth, linked))
            if not linked and path in expanded:
                walk(path, prefix + ("   " if last else "│  "), depth + 1)

    if root in expanded:
        walk(root, "", 1)
    return rows, unreadable


def label(name):
    return "".join(
        "?" if unicodedata.category(char) in {"Cc", "Cs"} or char in "\u2028\u2029" else char
        for char in name
    )


def row_text(row, expanded, unreadable):
    name = label(row.path.name + "/" if row.path.name else row.path.anchor)
    marker = "↗" if row.linked else "▾" if row.path in expanded else "▸"
    return f"{row.prefix}{marker} {name}" + (" [unreadable]" if row.path in unreadable else "")


class Tree:
    def __init__(self, root):
        self.root = root
        self.hidden = False
        self.expanded = {root}
        self.index = 0
        self.refresh()

    @property
    def selected(self):
        return self.rows[self.index]

    def refresh(self, keep=None):
        self.rows, self.unreadable = read_tree(self.root, self.expanded, self.hidden)
        indices = {row.path: index for index, row in enumerate(self.rows)}
        if keep is None:
            return
        while keep not in indices:
            keep = keep.parent
        self.index = indices[keep]

    def move(self, step):
        self.index = max(0, min(self.index + step, len(self.rows) - 1))

    def handle(self, key, capacity):
        row = self.selected
        path = row.path
        if key in (curses.KEY_UP, "k"):
            self.move(-1)
        elif key in (curses.KEY_DOWN, "j"):
            self.move(1)
        elif key in (curses.KEY_PPAGE, curses.KEY_NPAGE):
            self.move(-capacity if key == curses.KEY_PPAGE else capacity)
        elif key == curses.KEY_HOME:
            self.index = 0
        elif key == curses.KEY_END:
            self.index = len(self.rows) - 1
        elif key == ".":
            self.hidden = not self.hidden
            self.refresh(path)
        elif key == "r":
            self.refresh(path)
        elif key in ("\n", "\r", curses.KEY_ENTER):
            return path
        elif not row.linked and key in (curses.KEY_RIGHT, "l"):
            if path not in self.expanded:
                self.expanded.add(path)
                self.refresh(path)
            elif self.index + 1 < len(self.rows) and self.rows[self.index + 1].depth > row.depth:
                self.move(1)
        elif key in (curses.KEY_LEFT, "h"):
            if path in self.expanded:
                self.expanded.remove(path)
                self.refresh(path)
            elif row.depth:
                self.refresh(path.parent)
        return None


def open_shell(path, scratchpad):
    if not path.is_dir():
        return "Folder unavailable. Press r to refresh."
    ghostty = shutil.which("ghostty")
    if not ghostty:
        return "Ghostty is not installed."
    command = [ghostty, "--gtk-single-instance=false", f"--working-directory={path}"]
    if root := os.getenv("KAWIILWM_ROOT"):
        command.append(f"--theme={root}/config/ghostty/Xibalba")
    if scratchpad:
        try:
            subprocess.run(
                ["hyprctl", "eval", 'hl.dispatch(hl.dsp.workspace.toggle_special("project-tree"))'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=2,
            )
        except (OSError, subprocess.SubprocessError):
            return "Could not hide the project picker."
    try:
        subprocess.Popen(
            command, cwd=path, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
    except OSError:
        return "Could not open a shell in this folder."
    return ""


def draw(screen, tree, offset, status):
    height, width = screen.getmaxyx()
    screen.erase()

    def line(y, value, style=0):
        if width < 2:
            return
        # Keep clipping on this row even when a wide character reaches the edge.
        region = screen.derwin(1, width - 1, y, 0)
        try:
            region.addnstr(0, 0, value, width - 1, style)
        except curses.error:
            pass

    if height < 10 or width < 44:
        line(0, "Resize to 44 × 10  •  q closes", curses.A_BOLD)
        screen.refresh()
        return offset, 1

    line(0, "  OPEN A PROJECT SHELL", curses.A_BOLD)
    line(1, "  " + label(str(tree.root)), curses.A_DIM)
    capacity = height - 7
    offset = min(max(0, len(tree.rows) - capacity), offset)
    offset = max(0, min(offset, tree.index), tree.index - capacity + 1)
    for i, row in enumerate(tree.rows[offset:offset + capacity], offset):
        style = curses.A_REVERSE if i == tree.index else curses.A_BOLD
        line(i - offset + 3, "  " + row_text(row, tree.expanded, tree.unreadable), style)

    count = f"{tree.index + 1}/{len(tree.rows)}"
    hidden = "  •  Hidden folders shown" if tree.hidden else ""
    line(height - 4, "  " + (status or count + hidden), curses.A_DIM)
    line(height - 3, "  ↑↓ Move   ←→ Branch   Enter Open shell")
    line(height - 2, "  Home Root   . Hidden   r Refresh")
    line(height - 1, "  Super+G Hide   q Close")
    screen.refresh()
    return offset, capacity


def display(screen, tree, scratchpad):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    if curses.has_colors():
        try:
            curses.use_default_colors()
        except curses.error:
            pass
    offset, status = 0, ""
    while True:
        offset, capacity = draw(screen, tree, offset, status)
        key = screen.get_wch()
        if key in ("q", "\x1b"):
            return
        if key != curses.KEY_RESIZE:
            choice = tree.handle(key, capacity)
            status = open_shell(choice, scratchpad) if choice is not None else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_root = os.getenv("KAWIILWM_PROJECTS_ROOT") or Path.home() / "Projects"
    parser.add_argument("root", type=Path, nargs="?", default=default_root)
    parser.add_argument("--scratchpad", action="store_true", help="hide the Hyprland picker when opening a shell")
    parser.add_argument("--plain", action="store_true", help="print the top level and exit")
    args = parser.parse_args()
    root = args.root.expanduser().absolute()
    if not root.is_dir():
        parser.error(f"not a directory: {label(str(root))}")
    tree = Tree(root)
    if args.plain or not (sys.stdin.isatty() and sys.stdout.isatty()) or os.getenv("TERM") in (None, "", "dumb"):
        if tree.unreadable:
            parser.exit(1, f"Cannot read {label(str(root))}\n")
        print(label(str(root)))
        for row in tree.rows[1:]:
            print(label(row.path.name) + "/")
    else:
        os.environ.setdefault("ESCDELAY", "25")
        try:
            curses.wrapper(display, tree, args.scratchpad)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
