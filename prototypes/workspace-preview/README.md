# ChaacUX workspace preview

Open a nested Niri window from a Wayland desktop with Python 3.11+, Niri,
Waybar with niri/workspaces support, swaybg, and dbus-run-session installed.

```bash
python3 preview.py
```

Run from this directory. The original local wallpaper references are in
`roles.toml`. For a fresh checkout, supply images at those paths or pass your
own settings file.

Inside the window, click a Waybar label or press **Alt+1–4** for Build,
Research, Lab, and Play. **Alt+O** opens Overview. Close the window or
press **Alt+Shift+Q** to quit the preview.

Edit [roles.toml](roles.toml) and reopen the window to try different names,
colors, or wallpaper files. Use `#RRGGBB` for the Waybar accent. Wallpaper
paths are relative to the settings file, and absolute paths also work.
To try a separate set of settings, pass `--settings /path/to/roles.toml`.

The preview runs a separate Niri compositor with its own IPC socket, Waybar,
and wallpaper process. It reads the configs in this folder.
