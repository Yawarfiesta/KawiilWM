# Earth on workspace 2

`earth_realm.py` composites `earth_hp2.png` over `earth_hp1.png` from
`${XDG_CONFIG_HOME:-~/.config}/niri/assets/`. It fits the panorama to a
1920×1080 obsidian canvas without clipping either end of the source, then
caches it under `${XDG_CACHE_HOME:-~/.cache}/chaacux/earth-panorama.png`.
The original artwork stays local. This is one composite image, not
independent layer motion. Parra still applies its own zoom, scrolling and blur.

The watcher follows Niri’s displayed workspace index, not its internal ID.
For each output on workspace 2 it sets a temporary Parra override; when
leaving Earth it restores that output’s recorded choice. It does not assign
new images to Heaven or Xibalba. It reuses Parra if running or starts it if
needed. Requires Python 3, Niri, ImageMagick and Parra with `restore --output`.

For login, back up the effective Niri config and add one startup entry (use the
actual absolute checkout path):

```kdl
spawn-at-startup "/usr/bin/python3" "-B" "/absolute/path/to/chaacux/config/wallpaper/earth_realm.py"
```

Validate with `niri validate -c PATH` before activating. To start immediately,
use `niri msg action spawn -- /usr/bin/python3 -B /absolute/path/to/chaacux/config/wallpaper/earth_realm.py`.
Duplicate launches on the same display exit without changing the wallpaper.
Check `parra state` on workspace 2 and again after leaving. An occupied
workspace can be blurred by Parra even when the correct image is selected.

To roll back, remove only the added startup entry, validate the config, and
send `TERM` to the specific `earth_realm.py` process. It restores any temporary
Earth overrides on exit. If it was interrupted without cleanup, run
`parra restore --output OUTPUT` on each affected connected output.
