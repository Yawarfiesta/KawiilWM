# ChaacUX launcher (fuzzel)

`fuzzel.ini` themes fuzzel with the ChaacUX palette: obsidian background,
limestone text, a jade border and prompt, a slate selection and gold match
highlights. Border width and radius match the mako notifications.

Install by copying it to `~/.config/fuzzel/fuzzel.ini`. Fuzzel reads the
file on every launch, so there is nothing to reload.

Useful commands:

```sh
fuzzel --check-config                              # validate the live config
fuzzel --config config/fuzzel/fuzzel.ini           # preview without installing
```

Rollback: delete `~/.config/fuzzel/fuzzel.ini` to return to fuzzel's
defaults.
