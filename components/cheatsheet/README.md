# KawiilWM cheat sheet

Press **Super+F1** in KawiilWM to open or refocus a floating Xibalba terminal.
Press **1–4** for desktop shortcuts, KawiilWM commands, Void commands, or
common commands. **/** searches all four pages. Use the arrow keys or Page
Up and Page Down to scroll. **Esc** clears a search or closes the sheet.
Commands are displayed for reference.

The shortcut page reflects the running KawiilWM profile. From the checkout,
run the sheet in an existing terminal or print its contents.

```sh
python3 -B components/cheatsheet/cheatsheet.py
python3 -B components/cheatsheet/cheatsheet.py --plain
```

The interactive view uses Python's standard-library curses module and needs
a terminal at least 40 columns by 12 rows. Set `NO_COLOR=1` for monochrome.
Use `--plain` for screen readers, pipes, or a printable reference.

## Screenshots on Hyprland

**Print** uses Grim and wl-clipboard to copy the desktop. Add **Slurp** for
region selection and **Satty** if you need annotations. [Hyprland screenshot guide](https://wiki.hypr.land/useful-utilities/screenshots-and-recording/)

```sh
grim shot.png
region=$(slurp) && grim -g "$region" - | wl-copy --type image/png
```

The Void commands use the package manager and service manager described in
the Void Handbook. [XBPS](https://docs.voidlinux.org/xbps/) · [runit services](https://docs.voidlinux.org/config/services/index.html)
