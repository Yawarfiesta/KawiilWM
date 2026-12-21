#!/usr/bin/env python3
"""Show ChaacUX Three Realms wallpapers on Niri workspaces 1-3 using Parra."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
import tomllib
from typing import BinaryIO

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE / "three_realms.toml"
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
VALID_FRAMINGS = ("fit", "native")


@dataclass(frozen=True)
class RealmsConfig:
    framing: str
    canvas_size: tuple[int, int]
    canvas_color: str
    cache_dir: Path
    workspace_realms: dict[int, str]
    realm_sources: dict[str, Path]


def expand_path(raw: str | Path) -> Path:
    return Path(os.path.expandvars(str(raw))).expanduser()


def default_cache_dir() -> Path:
    base = expand_path(os.environ.get("XDG_CACHE_HOME", "~/.cache"))
    return base / "chaacux" / "realms"


def load_config(
    config_path: Path = DEFAULT_CONFIG,
    pack_override: Path | None = None,
    framing_override: str | None = None,
    cache_dir_override: Path | None = None,
) -> RealmsConfig:
    with config_path.open("rb") as source:
        raw = tomllib.load(source)

    general = raw.get("general", {})
    pack_raw = pack_override if pack_override is not None else os.environ.get("CHAACUX_REALMS_PACK") or general.get("pack_dir", "")
    pack_dir = expand_path(pack_raw) if pack_raw else config_path.parent

    framing = framing_override if framing_override is not None else general.get("framing", "fit")
    if framing not in VALID_FRAMINGS:
        raise ValueError(f"Unsupported framing {framing!r}; expected one of {VALID_FRAMINGS}")

    width = int(general.get("canvas_width", 1920))
    height = int(general.get("canvas_height", 1080))
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid canvas size: {width}x{height}")

    canvas_color = str(general.get("canvas_color", "#111619"))
    if not HEX_COLOR_RE.match(canvas_color):
        raise ValueError(f"Invalid canvas color {canvas_color!r}; expected #RRGGBB")

    if cache_dir_override is not None:
        cache_dir = expand_path(cache_dir_override)
    elif general.get("cache_dir"):
        cache_dir = expand_path(general["cache_dir"])
    else:
        cache_dir = default_cache_dir()

    raw_workspaces = raw.get("workspaces", {})
    if not raw_workspaces:
        raise ValueError("Configuration must define at least one workspace mapping under [workspaces]")

    raw_realms = raw.get("realms", {})
    workspace_realms: dict[int, str] = {}
    realm_sources: dict[str, Path] = {}

    for key, realm_name in raw_workspaces.items():
        try:
            idx = int(key)
        except ValueError as exc:
            raise ValueError(f"Workspace key {key!r} must be a positive integer") from exc
        if idx < 1:
            raise ValueError(f"Workspace index must be >= 1, got {idx}")
        if realm_name not in raw_realms:
            raise ValueError(f"Workspace {idx} references undefined realm {realm_name!r}")
        workspace_realms[idx] = realm_name

    for realm_name in sorted(set(workspace_realms.values())):
        entry = raw_realms[realm_name]
        image_raw = entry.get("image")
        if not image_raw:
            raise ValueError(f"Realm {realm_name!r} is missing an 'image' path")
        image_path = expand_path(image_raw)
        if not image_path.is_absolute():
            image_path = pack_dir / image_path
        image_path = image_path.resolve()
        if not image_path.is_file():
            raise FileNotFoundError(f"Missing artwork for realm {realm_name!r}: {image_path}")
        realm_sources[realm_name] = image_path

    return RealmsConfig(
        framing=framing,
        canvas_size=(width, height),
        canvas_color=canvas_color,
        cache_dir=cache_dir,
        workspace_realms=workspace_realms,
        realm_sources=realm_sources,
    )


def prepare_image(
    realm_name: str,
    source_path: Path,
    framing: str,
    canvas_size: tuple[int, int],
    canvas_color: str,
    cache_dir: Path,
) -> Path:
    if framing == "native":
        return source_path

    stat = source_path.stat()
    width, height = canvas_size
    key = f"{source_path.resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{width}x{height}|{canvas_color.lower()}"
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"{realm_name}-fit-{width}x{height}-{digest}.png"
    if target.is_file():
        return target

    with Image.open(source_path) as src:
        rgba = src.convert("RGBA")
        fitted = ImageOps.contain(rgba, (width, height), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), canvas_color)
        offset = ((width - fitted.width) // 2, (height - fitted.height) // 2)
        canvas.paste(fitted, offset, fitted.getchannel("A"))

    fd, tmp_name = tempfile.mkstemp(prefix=f".{realm_name}-", suffix=".png", dir=cache_dir)
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        canvas.save(tmp_path, format="PNG")
        tmp_path.replace(target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return target


def prepare_workspace_images(config: RealmsConfig) -> dict[int, Path]:
    prepared_by_realm = {
        realm: prepare_image(
            realm_name=realm,
            source_path=source,
            framing=config.framing,
            canvas_size=config.canvas_size,
            canvas_color=config.canvas_color,
            cache_dir=config.cache_dir,
        )
        for realm, source in config.realm_sources.items()
    }
    return {
        idx: prepared_by_realm[realm]
        for idx, realm in sorted(config.workspace_realms.items())
    }


def plan_transitions(
    active_overrides: dict[str, Path],
    workspaces: list[dict],
    workspace_images: dict[int, Path],
    outputs_filter: set[str] | None = None,
) -> tuple[list[str], list[tuple[str, Path]]]:
    active_by_output: dict[str, int] = {}
    for ws in workspaces:
        output = ws.get("output")
        if not output or not ws.get("is_active"):
            continue
        if outputs_filter is not None and output not in outputs_filter:
            continue
        active_by_output[output] = int(ws["idx"])

    to_restore: list[str] = []
    to_set: list[tuple[str, Path]] = []

    for output, idx in sorted(active_by_output.items()):
        wanted = workspace_images.get(idx)
        current = active_overrides.get(output)
        if wanted is None:
            if current is not None:
                to_restore.append(output)
        elif current != wanted:
            to_set.append((output, wanted))

    return to_restore, to_set


def parra_flags(
    parra_config: Path | None = None,
    parra_socket: Path | None = None,
    parra_state: Path | None = None,
    parra_cache_dir: Path | None = None,
) -> tuple[str, ...]:
    flags: list[str] = []
    if parra_config is not None:
        flags.extend(["--config", str(parra_config)])
    if parra_socket is not None:
        flags.extend(["--socket", str(parra_socket)])
    if parra_state is not None:
        flags.extend(["--state", str(parra_state)])
    if parra_cache_dir is not None:
        flags.extend(["--cache-dir", str(parra_cache_dir)])
    return tuple(flags)


def find_parra() -> str:
    return shutil.which("parra") or str(Path.home() / ".local/bin/parra")


def niri_workspaces() -> list[dict]:
    return json.loads(sp.check_output(["niri", "msg", "--json", "workspaces"], timeout=5))


def stop_process(process: sp.Popen | None) -> None:
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except sp.TimeoutExpired:
            process.kill()
            process.wait()


def apply_current(
    parra: str,
    flags: tuple[str, ...],
    active_overrides: dict[str, Path],
    workspace_images: dict[int, Path],
    outputs_filter: set[str] | None = None,
) -> None:
    to_restore, to_set = plan_transitions(
        active_overrides,
        niri_workspaces(),
        workspace_images,
        outputs_filter=outputs_filter,
    )
    for output in to_restore:
        sp.run([parra, "restore", "--output", output, *flags], check=True, timeout=8)
        active_overrides.pop(output, None)
    for output, image in to_set:
        sp.run([parra, "set", "--no-save", "--output", output, *flags, str(image)], check=True, timeout=8)
        active_overrides[output] = image


def is_workspace_event(line: bytes) -> bool:
    return bool(json.loads(line).keys() & {"WorkspacesChanged", "WorkspaceActivated"})


def workspace_updates(events: BinaryIO) -> Iterable[None]:
    for line in events:
        if is_workspace_event(line):
            yield


def watch(
    parra: str,
    workspace_images: dict[int, Path],
    flags: tuple[str, ...] = (),
    outputs_filter: set[str] | None = None,
    *,
    updates: Callable[[BinaryIO], Iterable[None]] = workspace_updates,
) -> None:
    active_overrides: dict[str, Path] = {}
    events = sp.Popen(["niri", "msg", "--json", "event-stream"], stdout=sp.PIPE)
    try:
        apply_current(parra, flags, active_overrides, workspace_images, outputs_filter=outputs_filter)
        assert events.stdout is not None
        for _ in updates(events.stdout):
            apply_current(parra, flags, active_overrides, workspace_images, outputs_filter=outputs_filter)
    finally:
        stop_process(events)
        for output in sorted(active_overrides):
            sp.run([parra, "restore", "--output", output, *flags], check=False, timeout=8)


def ensure_earth_watcher_inactive(runtime_dir: Path, display: str) -> None:
    earth_lock = runtime_dir / f"chaacux-earth-{display}.lock"
    if not earth_lock.exists():
        return
    with earth_lock.open("r+") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(
                "earth_realm.py is already active on this display; stop it before starting three_realms.py"
            ) from exc
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def ensure_parra_daemon(parra: str, flags: tuple[str, ...]) -> sp.Popen | None:
    quiet = {"stdout": sp.DEVNULL, "stderr": sp.DEVNULL}
    ping = [parra, "ping", *flags]
    if sp.run(ping, timeout=3, **quiet).returncode == 0:
        return None
    daemon = sp.Popen([parra, "daemon", "--backend", "niri", *flags])
    try:
        for _ in range(60):
            if daemon.poll() is not None:
                raise RuntimeError("Parra daemon exited before becoming ready")
            if sp.run(ping, timeout=3, **quiet).returncode == 0:
                return daemon
            time.sleep(0.08)
        raise RuntimeError("Parra daemon did not become ready")
    except BaseException:
        # Also reap the child if a shutdown signal interrupts readiness.
        stop_process(daemon)
        raise


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_cfg = expand_path(os.environ.get("CHAACUX_REALMS_CONFIG", DEFAULT_CONFIG))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=default_cfg, help="TOML configuration file")
    parser.add_argument("--pack", type=Path, default=None, help="Override artwork pack directory")
    parser.add_argument("--framing", choices=VALID_FRAMINGS, default=None, help="Override framing mode")
    parser.add_argument("--cache-dir", type=Path, default=None, help="Override prepared image cache directory")
    parser.add_argument("--parra-config", type=Path, default=None, help="Optional Parra config path")
    parser.add_argument("--parra-socket", type=Path, default=None, help="Optional Parra socket path")
    parser.add_argument("--parra-state", type=Path, default=None, help="Optional Parra state path")
    parser.add_argument("--parra-cache-dir", type=Path, default=None, help="Optional Parra cache dir")
    parser.add_argument("--check", action="store_true", help="Validate config and artwork paths, then exit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        config = load_config(
            config_path=args.config,
            pack_override=args.pack,
            framing_override=args.framing,
            cache_dir_override=args.cache_dir,
        )
    except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as exc:
        print(f"three_realms.py: {exc}", file=sys.stderr)
        return 1

    if args.check:
        print(f"config   {args.config}")
        print(f"framing  {config.framing} ({config.canvas_size[0]}x{config.canvas_size[1]} {config.canvas_color})")
        print(f"cache    {config.cache_dir}")
        for idx, realm in sorted(config.workspace_realms.items()):
            print(f"ws {idx:<2}    {realm:<12} {config.realm_sources[realm]}")
        return 0

    parra = find_parra()
    flags = parra_flags(args.parra_config, args.parra_socket, args.parra_state, args.parra_cache_dir)
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    display = Path(os.environ["WAYLAND_DISPLAY"]).name

    if args.parra_socket is None:
        try:
            ensure_earth_watcher_inactive(runtime, display)
        except RuntimeError as exc:
            print(f"three_realms.py: {exc}", file=sys.stderr)
            return 1

    lock_path = runtime / f"chaacux-realms-{display}.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0

        def stop(*_):
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)

        workspace_images = prepare_workspace_images(config)
        daemon = None
        try:
            daemon = ensure_parra_daemon(parra, flags)
            watch(parra, workspace_images, flags=flags)
        except SystemExit:
            return 0
        finally:
            stop_process(daemon)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
