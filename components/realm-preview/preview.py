#!/usr/bin/env python3
"""Generate a local faux-parallax preview from a Three Realms scene."""

import argparse
from html import escape
from pathlib import Path
import tomllib


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="path to a realm's scene.toml")
    parser.add_argument("output", type=Path, help="new HTML file (will not overwrite)")
    args = parser.parse_args()
    scene_file = args.scene.resolve()
    with scene_file.open("rb") as source:
        manifest = tomllib.load(source)
    scene = manifest["scene"]
    width, height, shift = (scene[key] for key in ("width", "height", "max_shift_px"))
    if width <= 0 or height <= 0 or not 0 <= shift < width / 2:
        parser.error("invalid scene dimensions or shift")
    name = escape(scene["name"].title())

    def image_uri(filename):
        path = scene_file.parent / filename
        if not path.is_file():
            parser.error(f"missing artwork: {path}")
        return escape(path.as_uri(), quote=True)

    fallback = image_uri("composite.png")
    layers = []
    for layer in manifest["layers"]:
        depth, opacity = layer["depth"], layer["opacity"]
        if not (0 <= depth <= 1 and 0 <= opacity <= 1):
            parser.error("layer depth and opacity must be in [0, 1]")
        src = image_uri(layer["file"])
        layers.append(
            f'<img class="layer" src="{src}" alt="" '
            f'style="--travel:{100 * shift * depth / width}%;opacity:{opacity}">'
        )
    if not layers:
        parser.error("the scene needs at least one layer")
    # One uniform scale preserves center registration and covers both travel extremes.
    scale = 1 + 2 * shift / width
    template = Path(__file__).with_name("preview.html").read_text(encoding="utf-8")
    page = template.format(name=name, width=width, height=height, scale=scale,
                           fallback=fallback, layers="\n".join(layers))
    with args.output.open("x", encoding="utf-8") as output:
        output.write(page)


if __name__ == "__main__":
    main()
