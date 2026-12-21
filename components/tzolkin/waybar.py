"""Present the existing Tzolk’in calendar and glyphs as one Waybar module."""

from __future__ import annotations

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path

from tzolkin import GMT_CORRELATION, calculate, oslo_today

GLYPHS = Path(__file__).resolve().parent / "glyphs"


def glyph_entry(name: str, glyphs: Path) -> dict:
    try:
        manifest = json.loads((glyphs / "manifest.json").read_text(encoding="utf-8"))
        return next(item for item in manifest if item["day_name"] == name)
    except (OSError, ValueError, TypeError, KeyError, StopIteration):
        return {}


def glyph_preview(name: str, glyphs: Path, *, limestone: bool = False) -> Path | None:
    size, color = ("64", "limestone") if limestone else ("24", "copper")
    try:
        preview_name = Path(glyph_entry(name, glyphs)["previews"][size]).name
        path = (glyphs / "png" / f"{size}-{color}" / preview_name).resolve()
        # Waybar reads this path literally from a directive in Pango markup.
        if (
            path.is_relative_to(glyphs.resolve())
            and path.is_file()
            and not any(char in str(path) for char in "&<>\\\r\n")
        ):
            return path
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def payload(day: date, glyphs: Path = GLYPHS, *, limestone: bool = False) -> dict[str, str]:
    number, name = calculate(day)
    text = escape(f"{number} {name}")
    tooltip = f"{day.isoformat()} (Europe/Oslo)\nYucatec Mayan (Smithsonian NMAI)\nGMT {GMT_CORRELATION}"
    image = glyph_preview(name, glyphs, limestone=limestone)
    if image is not None:
        text = rf"\0icon\1f{image}\n" + text
        color = "limestone" if limestone else "copper"
        tooltip += f"\nGlyph: Bluebalam, after CJLL Wright · {color} recolor · CC BY-SA 4.0"
    result = {"text": text, "tooltip": escape(tooltip)}
    if image is None:
        result["class"] = "glyph-unavailable"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limestone", action="store_true", help="use the larger limestone glyph")
    args = parser.parse_args()
    print(json.dumps(payload(oslo_today(), limestone=args.limestone)))


if __name__ == "__main__":
    main()
