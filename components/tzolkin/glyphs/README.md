# Tzolk’in day-sign assets

This collection follows the calculator’s Yucatec day-name spellings and
order, from Imix’ to Ajaw. The numbered entries in [manifest.json](manifest.json)
identify the SVG, both PNG previews, the Commons file page, the original
download URL, the source credits, and the SVG’s SHA-256.

## Selection and provenance

The set uses Bluebalam’s twenty standard inscription forms from Wikimedia
Commons. For Day 10 it uses Bluebalam’s `MAYA-g-log-cal-D10-Ok b.svg`.
Commons also carries an unsuffixed Ok SVG credited to ExtendedPartition
and CJLL Wright under different license options. The category lists
`cdxW` codex forms and several alternate versions as well.
[Commons category](https://commons.wikimedia.org/wiki/Category:Maya_glyphs_of_days)
[Selected Day 10](https://commons.wikimedia.org/wiki/File:MAYA-g-log-cal-D10-Ok_b.svg)
[Alternate Day 10](https://commons.wikimedia.org/wiki/File:MAYA-g-log-cal-D10-Ok.svg)

These are modern vectors of standard forms. The SVG development notes
credit CJLL Wright’s PNGs as the basis for Bluebalam’s vectorization,
including on pages whose main source field says “Own work.” The pages
do not establish an artifact-level source for every sign. The Imix PNG
description mentions a redrawn freeware font and gives no font name or
license terms. The manifest records the immediate Commons sources and
their stated licenses.
[Imix vector](https://commons.wikimedia.org/wiki/File:MAYA-g-log-cal-D01-Imix.svg)
[Imix predecessor](https://commons.wikimedia.org/wiki/File:MAYA-g-log-cal-D01-Imix.png)
[Smithsonian day-name table](https://maya.nmai.si.edu/sites/default/files/resources/The%20Maya%20Calendar%20System.pdf)

## Licensing and attribution

Each selected SVG’s Commons page declares **CC BY-SA 4.0**. The matching
PNG predecessor pages list GFDL, CC BY-SA 3.0, and CC BY 2.5. CC BY-SA 3.0
permits adaptations under a later license version with the same license
elements. Credit **Bluebalam, based on PNGs credited to CJLL Wright**,
retain the per-file source links and license notices, and indicate any
changes. Share adaptations under CC BY-SA 4.0 or a compatible license.
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
[CC BY-SA 3.0 legal code, §4(b)](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en)

The SVGs in `originals/` are byte-for-byte Commons downloads. The PNGs
and contact sheet are provided under CC BY-SA 4.0. The previews were
rasterized with Inkscape and centered on transparent square canvases.
The [contact sheet](contact-sheet.png) adds labels and a light backdrop
and shows both preview sizes at actual pixel dimensions.

At 24 px on the light backdrop, the outlines remain visible, but fine
interior strokes in denser signs such as Chikchan, Men, and Kawak are
harder to distinguish. The 64 px previews retain more of that detail.

The Waybar indicator displays variants from `png/64-limestone/` at 32 px.
They use ChaacUX limestone (`#E5DDC9`) and preserve the alpha channel of
the manifest-listed 64 px previews. The copper variants in `png/24-copper/`
use `#C48B59` and preserve the alpha channel of the 24 px previews. Each
recolor retains its source basename and includes the creators, source
page, license, and modification notice in its PNG metadata. These recolors
are provided under CC BY-SA 4.0. The Imix font provenance remains unresolved.
