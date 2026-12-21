#!/usr/bin/env python3
"""Bake left, center, and right PNGs from the Three Realms asset pack."""

import argparse
from pathlib import Path
import tomllib

from PIL import Image


REALMS = ("celestial", "terrestrial", "xibalba")
POSITIONS = (("left", -1), ("center", 0), ("right", 1))


def load_scene(folder, *, layer_count=None):
    with (folder / "scene.toml").open("rb") as source:
        manifest = tomllib.load(source)
    scene = manifest["scene"]
    size = (scene["width"], scene["height"])
    shift = scene["max_shift_px"]
    if min(size) <= 0 or not 0 <= shift < size[0] / 2:
        raise ValueError(f"{folder.name}: invalid scene dimensions or shift")
    entries = manifest.get("layers", [])
    if layer_count is not None and len(entries) != layer_count:
        raise ValueError(f"{folder.name}: expected exactly {layer_count} layers")
    layers = []
    paths = set()
    for entry in entries:
        depth, opacity = entry["depth"], entry["opacity"]
        if not (0 <= depth <= 1 and 0 <= opacity <= 1):
            raise ValueError(f"{folder.name}: depth and opacity must be in [0, 1]")
        path = (folder / entry["file"]).resolve()
        if layer_count is not None and path in paths:
            raise ValueError(f"{folder.name}: layers must reference distinct files: {path.name}")
        paths.add(path)
        with Image.open(path) as source:
            if layer_count is not None and source.format != "PNG":
                raise ValueError(f"{path}: layer must be a PNG")
            if source.size != size:
                raise ValueError(f"{source.filename}: expected {size}")
            layers.append((source.convert("RGBA"), depth, opacity))
    if not layers or layers[0][0].getchannel("A").getextrema() != (255, 255) or layers[0][2] != 1:
        raise ValueError(f"{folder.name}: first layer must be opaque")
    return size, shift, layers


def bake(size, shift, layers, position):
    width, height = size
    scale = 1 + 2 * shift / width
    inverse = 1 / scale
    margin_x = width * (scale - 1) / 2
    margin_y = height * (scale - 1) / 2
    frame = Image.new("RGBA", size)
    for source, depth, opacity in layers:
        offset = position * shift * depth
        layer = source.transform(
            size, Image.Transform.AFFINE,
            (inverse, 0, (margin_x - offset) * inverse,
             0, inverse, margin_y * inverse),
            Image.Resampling.BICUBIC,
        )
        if opacity != 1:
            layer.putalpha(layer.getchannel("A").point(lambda value: round(value * opacity)))
        frame.alpha_composite(layer)
    if frame.getchannel("A").getextrema() != (255, 255):
        raise ValueError("bake left uncovered pixels")
    return frame.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="extracted Three Realms folder")
    parser.add_argument("output", type=Path, help="new output directory (must not exist)")
    args = parser.parse_args()
    try:
        scenes = {realm: load_scene(args.pack / realm) for realm in REALMS}
        args.output.mkdir()
        for realm, (size, shift, layers) in scenes.items():
            for name, position in POSITIONS:
                path = args.output / f"{realm}-{name}.png"
                bake(size, shift, layers, position).save(path)
                print(path)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
