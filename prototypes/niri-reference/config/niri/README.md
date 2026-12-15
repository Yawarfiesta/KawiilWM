# Niri column separation preview

Compare both layouts from the checkout root:

```sh
sh prototypes/niri-reference/config/niri/columns-preview.sh --baseline
sh prototypes/niri-reference/config/niri/columns-preview.sh
```

Both commands open an isolated Niri window with three Ghostty columns on a
single workspace. They use the baked Earth center frame from
`~/Downloads/ChaacUX-Three-Realms-Baked/` if present, or an obsidian
background otherwise. The baseline uses the
reference session's 32 px gaps and focus ring. The candidate uses 56 px
gaps and 3 px borders, jade on the focused window and copper on the
others. Niri applies its gap setting to vertical window spacing too.

Use **Alt+Left** and **Alt+Right** to move between columns. Use **Alt+O**
to compare Overview and the regular view. Resize both preview windows to the
same size for a fair comparison. To use a different frame, pass its file path
after `--baseline` or as the first argument. The preview fills the nested
output with a static crop, not Parra's zoom, blur, or motion.

Close the window or press **Alt+Shift+Q** to exit. The preview does not
load or change live Niri settings, switch live workspaces, start Parra,
or touch the Earth watcher.
