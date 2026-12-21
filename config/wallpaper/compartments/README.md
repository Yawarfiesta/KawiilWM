# Compartment wallpapers

One voxel-style scene per Hyprland compartment, set by
`config/hyprland/hyprland.lua` with `awww` on each workspace change. All are
3840×2160, taken from the ChaacUX 0.0.2 wallpaper set.

| File | Compartment | Scene |
|---|---|---|
| `chaacux-chacmool-ember-4k.png` | 1 Media | Reclining Chac Mool figure with a fire offering bowl, ember glow |
| `chaacux-kawiil-maya-blue-4k.png` | 2 DEV | Censer with Maya-blue smoke, named for K'awiil (God K) |
| `chaacux-kinich-ahau-crimson-4k.png` | 3 System | Sun-god mask (Kinich Ajaw) on a plinth, crimson glow |
| `chaacux-ah-puch-jade-4k.png` | 4 Private | Death-god figure (Ah Puch, God A) with an offering, jade glow |

All four are AI-generated concept art inspired by Maya imagery, not
historical artwork. Carvings, cartouches and glyph-like marks in them are
invented decoration, not authentic Maya writing, and must not be presented as
real glyphs. Two names are later conventions: "Chac Mool" is a 19th-century
name for the reclining-figure type (it does not depict the rain god Chaac),
and "Ah Puch" is a colonial-era Yucatec name; scholars call the death god
God A.

To swap one, replace the file name in the `compartments` table in
`hyprland.lua` and run `hyprctl reload`.
