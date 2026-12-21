	# Three Realms parallax preview

From the ChaacUX root, with Python 3.11 or later and the extracted artwork:

```sh
python3 components/realm-preview/preview.py \
  "$HOME/Downloads/ChaacUX-Three-Realms/terrestrial/scene.toml" \
  "$HOME/terrestrial-preview.html"
```

Open the generated file in a browser. Switch between **Workspace 1**,
**Overview**, and **Workspace 2** to move from left to center to right.
Use **Static composite** to compare the original full framing. Motion
stops once the transition settles and is instant with reduced motion enabled.

The preview draws the PNGs back to front using the scene manifest's depth,
opacity, and maximum travel. All layers receive the same small uniform
overscan to keep their centers registered and prevent exposed edges. The static
composite is not enlarged. The HTML references the original local assets, so
keep them in place. Use a new output filename when regenerating.

This is a browser prototype, not a Niri wallpaper provider. It installs
nothing and leaves Niri, Parra, and the current Overview backdrop unchanged.
To undo the preview, close the browser tab and delete the generated HTML.

## Bake wallpaper stills

From the repository root, with Python 3.11 or later and Pillow available:

```sh
python3 components/realm-preview/bake.py \
  "$HOME/Downloads/ChaacUX-Three-Realms" \
  "$HOME/Downloads/ChaacUX-Three-Realms-Baked"
```

This writes left, center, and right RGB PNGs for each realm at the source
resolution. The three positions share the preview's overscan and depth
settings, including at center, so switching frames doesn't change the zoom.
Use the pack's original `composite.png` files for full framing without
overscan. The baker needs a new output directory and never changes the
original artwork or the live wallpaper.

## Adjacent workspaces in nested Niri

With Niri, Parra 0.2.1, and `dbus-run-session` available:

```sh
python3 -B components/realm-preview/adjacent.py
```

Pass the baked-frame directory as the first argument if it is not
`~/Downloads/ChaacUX-Three-Realms-Baked/`. Inside the preview, **Alt+1**,
**Alt+2**, and **Alt+3** show the left, center, and right Earth frames on
three named workspaces. **Alt+Up/Down** moves between adjacent workspaces.
These are cuts between stills, not live layer animation. Parra's extra
motion and zoom are turned off for this comparison.

Close the window or press **Alt+Shift+Q** to exit. The preview uses a
private Parra socket, state, and cache. It does not start a second live
wallpaper controller, switch live workspaces, or change the Earth watcher.

```sh
python3 -B -m unittest discover -s components/realm-preview -v
```

For the multi-realm workspace watcher and its nested preview across Celestial,
Terrestrial, Xibalba, and fallback restore, see
[Three Realms](../../config/wallpaper/three-realms.md).
