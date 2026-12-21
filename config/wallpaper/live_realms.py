#!/usr/bin/env python3
"""Run the layered Three Realms wallpaper on one configured Niri output."""

import argparse
from contextlib import ExitStack
import fcntl
from functools import partial
import os
from pathlib import Path
import subprocess as sp
import sys

from PIL import Image

from animated_preview import run
from preview_realms import active_workspace, niri_outputs, open_pan_control, scene_folders, send_pan
from three_realms import DEFAULT_CONFIG, expand_path, load_config
from bake import load_scene


def output_geometry(outputs: dict, name: str) -> tuple[int, int, int, int]:
    logical = outputs.get(name, {}).get("logical")
    if logical is None:
        raise ValueError(f"Niri output {name!r} is not active")
    return logical["x"], logical["y"], logical["width"], logical["height"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="Name of the Niri output for the landscape")
    parser.add_argument("--reduced-motion", action="store_true", help="Step between positions without animation")
    parser.add_argument("--overview-fallback", type=expand_path, metavar="PATH",
                        help="Enable the realm Overview backdrop, using PATH on unmapped workspaces")
    parser.add_argument("--check", action="store_true", help="Validate the scenes and any Overview fallback")
    parser.add_argument("--pan", choices=("left", "right"), help=argparse.SUPPRESS)
    parser.add_argument("--config", type=Path, default=expand_path(
        os.environ.get("CHAACUX_REALMS_CONFIG", DEFAULT_CONFIG)
    ))
    args = parser.parse_args(argv)
    if not (args.pan or args.check or args.output):
        parser.error("--output is required")

    try:
        if args.check:
            config = load_config(config_path=args.config)
            for folder in scene_folders(config, None, True).values():
                load_scene(folder, layer_count=3)
                print(f"Validated {folder / 'scene.toml'}")
            if args.overview_fallback is not None:
                with Image.open(args.overview_fallback) as image:
                    image.load()
                print(f"Validated Overview fallback {args.overview_fallback}")
            return 0

        display = os.environ.get("WAYLAND_DISPLAY")
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        if not os.environ.get("NIRI_SOCKET") or not display or not runtime:
            raise RuntimeError("Run this command in a Niri Wayland session")
        path = Path(runtime) / f"chaacux-live-{Path(display).name}.sock"
        if args.pan:
            return send_pan(args.pan, path)

        config = load_config(config_path=args.config)
        folders = scene_folders(config, None, True)
        geometry = output_geometry(niri_outputs(), args.output)
        with ExitStack() as stack:
            lock = stack.enter_context(path.with_suffix(".lock").open("a"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            path.unlink(missing_ok=True)
            return run(
                config, folders, open_pan_control(stack, path), partial(active_workspace, args.output),
                live_geometry=geometry, animate=not args.reduced_motion,
                overview_fallback=args.overview_fallback,
            )
    except (ImportError, OSError, RuntimeError, ValueError, KeyError, TypeError, sp.CalledProcessError) as error:
        print(f"live_realms.py: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
