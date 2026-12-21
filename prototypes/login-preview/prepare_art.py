"""Make local 16:9 backgrounds from the Three Realms wallpaper pack."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

PALETTES = {
    "celestial": ((40, 62, 83), (196, 171, 121)),
    "terrestrial": ((38, 60, 63), (167, 169, 155)),
    "xibalba": ((16, 24, 36), (52, 50, 70)),
}
OUTPUT = Path(__file__).resolve().parent / "chaacux-realms" / "art"


def prepare(pack):
    width, height = 1440, 810
    OUTPUT.mkdir(exist_ok=True)
    for realm, (sky, horizon) in PALETTES.items():
        with Image.open(pack / realm / "composite.png") as original:
            artwork = original.convert("RGB")
            artwork = artwork.resize((width, round(width * artwork.height / artwork.width)),
                                     Image.Resampling.LANCZOS)
        # Extend the upper field while keeping the entire panorama visible.
        backdrop = Image.new("RGB", (width, height))
        top = height - artwork.height
        draw = ImageDraw.Draw(backdrop)
        for y in range(height):
            share = min(1, y / (top + 145))
            color = tuple(round(a * (1 - share) + b * share) for a, b in zip(sky, horizon))
            draw.line((0, y, width, y), fill=color)
        blend = Image.new("L", (1, artwork.height))
        blend.putdata([min(255, round(255 * (y / 145) ** 0.9)) for y in range(artwork.height)])
        backdrop.paste(artwork, (0, top), blend.resize(artwork.size))
        backdrop.save(OUTPUT / f"{realm}.jpg", quality=94, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=Path.home() / "Downloads" / "ChaacUX-Three-Realms")
    prepare(parser.parse_args().pack)
