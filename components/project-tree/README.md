# Ghostty project tree

Press **Super+G** in KawiilWM to pick a folder under `~/Projects`. The first
row is `Projects/` itself. Press **Enter** on any row to open a regular
Ghostty shell in that directory and hide the picker. It never changes the
directory of a shell that's already running.

Press **Super+G** again to recall the picker with its selection and expanded
branches intact. Set `KAWIILWM_PROJECTS_ROOT` in the session environment if
you keep your projects elsewhere.

| Keys | Action |
|---|---|
| ↑ / ↓ or `k` / `j` | Move the selection |
| ← / → or `h` / `l` | Collapse, go to the parent, expand, or enter a branch |
| Page Up / Page Down, Home / End | Page through the tree, jump to the Projects root, or jump to the end |
| Enter | Open a new Ghostty shell in the selected directory |
| `.` / `r` | Toggle hidden directories / refresh the tree |
| `q` / Esc | Close the window |

The picker only lists directories. Symlinked directories can be selected
but don't expand. `.git` is always omitted.

From a checkout, run the tree in an existing terminal:

```sh
python3 -B components/project-tree/project_tree.py
python3 -B components/project-tree/project_tree.py --plain "$HOME/Projects"
```

The interactive view requires Python 3.11+ with curses and a UTF-8 terminal
at least 44 columns by 10 rows. It uses the terminal's own colors. Use
`--plain` to list the top level in a pipe or a screen reader. From the
checkout, run the tests with `./scripts/check.sh`.

On 21 December 2026, an isolated Hyprland candidate opened the picker with
`Super+G`, expanded a folder, and started Ghostty in a nested test directory.
`Super+G` recalled the existing picker, and `Home` then `Enter` opened a
shell in the test Projects root and hid the picker. At the candidate's
1280×720 output with 2× scaling, the desktop medallion overlapped part of the
picker's path line.
