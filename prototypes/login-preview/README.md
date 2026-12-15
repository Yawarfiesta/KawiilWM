# ChaacUX Three Realms login

Open the isolated Qt 6 preview from this directory:

```sh
python -B preview.py
```

Use the buttons at the bottom left to switch between **Celestial**, **Terrestrial**, and **Xibalba**. Tab to a theme and press Space to select it. The preview uses a demo account and mock actions. It neither authenticates nor controls the machine.

Use `python -B preview.py --realm xibalba` to start one preview with a specific realm. To set the default for future launches, put this in `chaacux-realms/theme.conf.user`:

```ini
[General]
Realm=xibalba
```

Accepted values are `celestial`, `terrestrial`, and `xibalba`. Celestial is the shipped default. Remove the override to restore it. Selecting a button changes the current greeter window only.

## Local artwork and checks

This preview uses PySide6. The prepared artwork in `chaacux-realms/art/` is local. To regenerate it with Pillow, run `python -B prepare_art.py`. Pass `--pack` if the Three Realms wallpaper pack is outside `~/Downloads/ChaacUX-Three-Realms`.

Run `QT_QPA_PLATFORM=offscreen python -B verify.py` for the isolated Qt test. It also saves review screenshots under `/tmp/chaacux-login-screens/`.

## SDDM candidate

The `chaacux-realms/` directory is a Qt 6 SDDM theme candidate. In an environment with the matching greeter, use `sddm-greeter-qt6 --test-mode --theme "$PWD/chaacux-realms"` from this directory and verify the available sessions and keyboard behavior. The actual greeter reads the same theme override on startup. SDDM is currently absent on CHAAC and GDM remains the configured display manager.

[SDDM theme and greeter documentation](https://github.com/sddm/sddm/blob/develop/docs/THEMING.md)
