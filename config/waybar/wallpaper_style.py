"""Run Waybar with island colors sampled from the current wallpaper."""

import colorsys
from functools import lru_cache
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
WARM_WALLPAPER_COLORS = {
    "chaacux-kinich-ahau-crimson-4k.png": ("#873044", "#d45c7c"),
    "chaacux-chacmool-ember-4k.png": ("#b84624", "#ff812f"),
}

try:
    from PIL import Image
except ImportError:
    Image = None


def wallpaper_path(query, primary):
    outputs = {}
    for line in query.splitlines():
        head, separator, content = line.partition(", currently displaying: ")
        if separator:
            output = head.lstrip(": ").split(":", 1)[0]
            outputs[output] = content
    if not outputs:
        return None
    content = outputs.get(primary, outputs[min(outputs)])
    if content.startswith("image: "):
        return Path(content.removeprefix("image: "))
    return None


def current_wallpaper(tool, primary):
    try:
        query = subprocess.run([tool, "query"], capture_output=True, text=True, timeout=1, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return wallpaper_path(query.stdout, primary)


def css_color(hsv, minimum, maximum):
    hue, saturation, value = hsv
    rgb = colorsys.hsv_to_rgb(hue, min(saturation, .82), min(max(value, minimum), maximum))
    return "#" + bytes(round(channel * 255) for channel in rgb).hex()


@lru_cache(maxsize=16)
def wallpaper_colors(path, _mtime, _size):
    with Image.open(path) as source:
        if path.name in WARM_WALLPAPER_COLORS:
            return WARM_WALLPAPER_COLORS[path.name]
        source.thumbnail((160, 160))
        pixels = Image.new("RGBA", source.size, "#111619")
        pixels.alpha_composite(source.convert("RGBA"))
    sampled = pixels.convert("RGB").quantize(colors=16)
    palette = sampled.getpalette()
    swatches = [
        (count, colorsys.rgb_to_hsv(*(channel / 255 for channel in palette[3 * index:3 * index + 3])))
        for count, index in sampled.getcolors()
    ]
    # Ignore near-black and neutral shades when the wallpaper has a clear hue.
    colored = [(count, hsv) for count, hsv in swatches
               if count >= pixels.width * pixels.height * .01 and hsv[1] >= .22 and hsv[2] >= .18]
    _, dominant = max(colored or swatches, key=lambda swatch: swatch[0])

    def accent_weight(swatch):
        count, (hue, saturation, value) = swatch
        hue_distance = abs(hue - dominant[0])
        separation = 2 * min(hue_distance, 1 - hue_distance)
        return count**.5 * (.25 + saturation) * value * (.35 + separation)

    _, accent = max(colored or swatches, key=accent_weight)
    return css_color(dominant, .58, .82), css_color(accent, .74, .92)


def wallpaper_css(wallpaper):
    if wallpaper is None:
        return "/* Use the standard copper and gold palette. */\n"
    try:
        info = wallpaper.stat()
        dominant, accent = wallpaper_colors(wallpaper, info.st_mtime_ns, info.st_size)
    except (OSError, ValueError, Image.DecompressionBombError):
        return wallpaper_css(None)
    return (
        f"@define-color island-dominant {dominant};\n"
        f"@define-color island-accent {accent};\n"
        "@define-color island-edge mix(@island-dominant, @obsidian, .27);\n"
        "@define-color island-shade mix(@island-dominant, @obsidian, .57);\n"
    )


def publish_palette(path, css):
    if path is None:
        return
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
            pending = Path(temporary.name)
            try:
                temporary.write(css)
                temporary.flush()
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)
    except OSError as exc:
        print(f"Waybar palette: {exc}", file=sys.stderr)


def run_waybar(config):
    tool = shutil.which("awww") or shutil.which("swww")
    command = ["/usr/bin/waybar", "-c", config]
    base = HERE / "style.css"
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    display = Path(os.environ.get("WAYLAND_DISPLAY", "wayland-0")).name
    # Ribbon watches this per-display stylesheet for the shared colors.
    shared = Path(runtime_dir) / f"kawiilwm-wallpaper-{display}.css" if runtime_dir else None
    if not tool or Image is None:
        publish_palette(shared, wallpaper_css(None))
        os.execv(command[0], [*command, "-s", str(base)])

    primary = os.environ.get("KAWIILWM_PRIMARY_OUTPUT", "HDMI-A-2")
    with tempfile.TemporaryDirectory(prefix="kawiilwm-waybar-", dir=runtime_dir) as runtime:
        style = Path(runtime) / "style.css"
        base_import = f'@import url("{base.as_uri()}");\n'
        css = wallpaper_css(current_wallpaper(tool, primary))
        style.write_text(base_import + css, encoding="utf-8")
        publish_palette(shared, css)
        bar = subprocess.Popen([*command, "-s", str(style)])

        def forward(signum, _frame):
            bar.send_signal(signum)

        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGUSR1, signal.SIGUSR2):
            signal.signal(signum, forward)

        try:
            while True:
                try:
                    return bar.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    updated = wallpaper_css(current_wallpaper(tool, primary))
                    if updated != css:
                        # Write in place so Waybar's file monitor sees the completed write.
                        style.write_text(base_import + updated, encoding="utf-8")
                        publish_palette(shared, updated)
                        css = updated
        finally:
            if bar.poll() is None:
                bar.terminate()
                bar.wait()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {Path(sys.argv[0]).name} WAYBAR_CONFIG")
    result = run_waybar(sys.argv[1])
    raise SystemExit(result if result >= 0 else 128 - result)
