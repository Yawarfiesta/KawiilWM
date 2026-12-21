#!/usr/bin/env python3
"""Assemble a self-contained local KawiilWM SDDM theme without installing it."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
ASSETS_DIR = REPO_ROOT / "assets"
DEFAULT_VIDEO = Path(
    os.environ.get(
        "KAWIILWM_SDDM_VIDEO",
        str(Path.home() / "Downloads/Body_swaying_in_continuous_loop_98b829fd_1080p.mp4"),
    )
)
DEFAULT_THEME = HERE / ".local-build/kawiilwm"
JADE_TINT = "#6F9E96"
TINTED_AVATARS = {"av5", "av6", "av7", "av8", "av9", "av10", "av11"}


def _default_avatar() -> Path | None:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    for prefs in (config_home / "kawiilwm" / "ribbon.json", config_home / "chaacux" / "ribbon.json"):
        try:
            data = json.loads(prefs.read_text(encoding="utf-8"))
            name = data.get("avatar", "")
            if isinstance(name, str) and re.fullmatch(r"av[0-9]+", name):
                candidate = ASSETS_DIR / f"{name}.svg"
                if candidate.is_file():
                    return candidate
        except (OSError, ValueError, TypeError):
            pass
    fallback = ASSETS_DIR / "av5.svg"
    return fallback if fallback.is_file() else None


def _stage_avatar(avatar: Path, target: Path) -> None:
    if avatar.suffix.lower() == ".svg" and avatar.stem in TINTED_AVATARS:
        svg = avatar.read_text(encoding="utf-8")
        svg = re.sub(r"fill\s*:\s*(?:#000000|#000\b|black\b)", f"fill:{JADE_TINT}", svg, flags=re.IGNORECASE)
        svg = re.sub(r'fill="(?:#000000|#000|black)"', f'fill="{JADE_TINT}"', svg, flags=re.IGNORECASE)
        target.write_text(svg, encoding="utf-8")
    else:
        shutil.copyfile(avatar, target)


def _run_ffmpeg(args: list[str]) -> None:
    result = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit status {result.returncode}"
        raise RuntimeError(f"ffmpeg failed: {detail}")


def stage(
    video: Path,
    destination: Path,
    poster: Path | None = None,
    avatar: Path | None = None,
) -> None:
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {destination}")
    if not video.is_file():
        raise FileNotFoundError(f"Missing local login animation: {video}")
    if poster is not None and not poster.is_file():
        raise FileNotFoundError(f"Missing poster image: {poster}")
    resolved_avatar = avatar if avatar is not None else _default_avatar()
    if avatar is not None and not avatar.is_file():
        raise FileNotFoundError(f"Missing avatar image: {avatar}")

    destination.mkdir(parents=True)
    try:
        for source in (HERE / "theme").iterdir():
            if source.suffix in {".qml", ".desktop", ".conf"}:
                shutil.copyfile(source, destination / source.name)

        artwork = destination / "artwork"
        artwork.mkdir(parents=True)
        backdrop = artwork / "backdrop.mp4"
        poster_out = artwork / "poster.png"
        ffmpeg = shutil.which("ffmpeg")

        if ffmpeg:
            # Copy the video bitstream losslessly, strip audio, and move moov
            # to the front so SDDM playback starts immediately and silently.
            _run_ffmpeg(
                [
                    "-i",
                    str(video),
                    "-map",
                    "0:v:0",
                    "-c:v",
                    "copy",
                    "-an",
                    "-movflags",
                    "+faststart",
                    str(backdrop),
                ]
            )
        else:
            shutil.copyfile(video, backdrop)

        if poster is not None:
            shutil.copyfile(poster, poster_out)
        elif ffmpeg:
            _run_ffmpeg(["-i", str(video), "-frames:v", "1", str(poster_out)])

        if resolved_avatar is not None and resolved_avatar.is_file():
            _stage_avatar(resolved_avatar, artwork / "avatar.svg")
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--poster", type=Path, help="Optional fallback PNG frame (defaults to frame 0 of --video)")
    parser.add_argument("--avatar", type=Path, help="Optional avatar SVG for the sign-in medallion (defaults to ribbon avatar or av5.svg)")
    parser.add_argument("--output", type=Path, default=DEFAULT_THEME)
    args = parser.parse_args()
    try:
        stage(
            args.video.expanduser(),
            args.output.expanduser(),
            args.poster.expanduser() if args.poster else None,
            args.avatar.expanduser() if args.avatar else None,
        )
    except (OSError, RuntimeError) as error:
        print(f"stage.py: {error}", file=sys.stderr)
        return 1
    print(args.output.expanduser().absolute())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
