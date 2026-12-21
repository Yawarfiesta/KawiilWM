#!/usr/bin/env python3
"""Preview ChaacUX Three Realms in an isolated nested Niri and Parra session."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import ExitStack, suppress
from dataclasses import replace
from functools import partial
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import subprocess as sp
import sys
import tempfile
from typing import BinaryIO

from PIL import Image

HERE = Path(__file__).resolve().parent
SCENE_RENDERER = HERE.parent.parent / "components" / "realm-preview"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.path.insert(1, str(SCENE_RENDERER))

import three_realms  # noqa: E402
from bake import POSITIONS, REALMS, bake, load_scene  # noqa: E402

OUTPUT = "winit"
PREVIEW_KDL = HERE / "preview-realms.kdl"
REDUCED_MOTION_TOML = HERE / "parra-reduced-motion.toml"


def resolve_parra_config(reduced_motion: bool = True) -> Path | None:
    if reduced_motion:
        return REDUCED_MOTION_TOML
    user_config = three_realms.expand_path(
        os.environ.get("XDG_CONFIG_HOME", "~/.config")
    ) / "parra" / "niri.toml"
    return user_config if user_config.is_file() else None


def niri_outputs() -> dict:
    return json.loads(sp.check_output(["niri", "msg", "--json", "outputs"], timeout=5))


def active_workspace(output: str = OUTPUT) -> int | None:
    return next((
        ws["idx"] for ws in three_realms.niri_workspaces()
        if ws.get("output") == output and ws.get("is_active")
    ), None)


def scene_folders(
    config: three_realms.RealmsConfig, scene: Path | None, layered_realms: bool,
) -> dict[int, Path]:
    if layered_realms:
        required = dict(enumerate(REALMS, start=1))
        if any(config.workspace_realms.get(idx) != realm for idx, realm in required.items()):
            raise ValueError("--layered-realms requires workspaces 1–3 to map to Celestial, Terrestrial, and Xibalba")
        return {idx: config.realm_sources[realm].parent for idx, realm in required.items()}
    if scene is not None:
        if config.workspace_realms.get(2) != "terrestrial":
            raise ValueError("--terrestrial-scene requires workspace 2 to map to terrestrial")
        return {2: scene}
    return {}


def prepare_preview_images(
    config: three_realms.RealmsConfig, scene: Path | None, private: Path,
    *, layered_realms: bool = False,
) -> tuple[dict[int, Path], dict[int, tuple[Path, ...]]]:
    scenes = scene_folders(config, scene, layered_realms)
    if not scenes:
        return three_realms.prepare_workspace_images(config), {}

    workspaces = {idx: realm for idx, realm in config.workspace_realms.items() if idx not in scenes}
    sources = {realm: config.realm_sources[realm] for realm in workspaces.values()}
    images = three_realms.prepare_workspace_images(
        replace(config, workspace_realms=workspaces, realm_sources=sources)
    )
    frames_by_workspace = {}
    for idx, folder in scenes.items():
        realm = config.workspace_realms[idx]
        size, shift, layers = load_scene(folder, layer_count=3)
        frames = []
        for name, position in POSITIONS:
            frame_name = f"{realm}-{name}"
            source = private / f"{frame_name}.png"
            bake(size, shift, layers, position).save(source)
            frames.append(three_realms.prepare_image(
                frame_name, source, config.framing, config.canvas_size,
                config.canvas_color, config.cache_dir,
            ))
        images[idx] = frames[1]
        frames_by_workspace[idx] = tuple(frames)
    return images, frames_by_workspace


def horizontal_updates(
    events: BinaryIO, control: socket.socket, images: dict[int, Path],
    frames_by_workspace: dict[int, tuple[Path, ...]],
) -> Iterator[None]:
    pending = b""
    with selectors.DefaultSelector() as selector:
        selector.register(events, selectors.EVENT_READ)
        selector.register(control, selectors.EVENT_READ)
        while True:
            for key, _ in selector.select():
                if key.fileobj is control:
                    command = control.recv(32)
                    if command not in (b"left", b"right"):
                        continue
                    idx = active_workspace()
                    if idx is None or idx not in frames_by_workspace:
                        continue
                    frames = frames_by_workspace[idx]
                    position = frames.index(images[idx])
                    step = -1 if command == b"left" else 1
                    next_position = max(0, min(len(frames) - 1, position + step))
                    if next_position != position:
                        images[idx] = frames[next_position]
                        yield
                    continue

                # Read the pipe directly so select can see every complete line.
                data = os.read(events.fileno(), 65536)
                if not data:
                    return
                lines = (pending + data).split(b"\n")
                pending = lines.pop()
                for line in lines:
                    if three_realms.is_workspace_event(line):
                        yield


def pan_socket_path(niri_socket: str) -> Path:
    if private_socket := os.environ.get("CHAACUX_ANIMATED_PAN_SOCKET"):
        return Path(private_socket)
    return Path(niri_socket).with_suffix(".chaacux-pan")


def open_pan_control(stack: ExitStack, path: Path | None = None) -> socket.socket:
    control = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
    if path is None:
        path = pan_socket_path(os.environ["NIRI_SOCKET"])
    control.bind(str(path))
    stack.callback(path.unlink, missing_ok=True)
    return control


def send_pan(direction: str, path: Path | None = None) -> int:
    niri_socket = os.environ.get("NIRI_SOCKET")
    if niri_socket:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
            with suppress(FileNotFoundError, ConnectionRefusedError):
                sender.sendto(direction.encode("ascii"), str(path or pan_socket_path(niri_socket)))
    return 0


def run_nested_worker(args: argparse.Namespace) -> int:
    if (
        not os.environ.get("WAYLAND_DISPLAY")
        or not os.environ.get("NIRI_SOCKET")
        or os.environ["WAYLAND_DISPLAY"] == args.host_display
        or os.environ["NIRI_SOCKET"] == args.host_socket
        or set(niri_outputs()) != {OUTPUT}
    ):
        raise RuntimeError("Three Realms preview requires a private nested Niri output")

    def interrupt(*_):
        raise SystemExit(0)

    if args.animate_pan:
        try:
            from animated_preview import run

            config = three_realms.load_config(
                config_path=args.config, pack_override=args.pack, framing_override=args.framing,
            )
            folders = scene_folders(config, None, True)
            with ExitStack() as stack:
                return run(config, folders, open_pan_control(stack), active_workspace)
        except (ImportError, OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
            print(f"preview_realms.py: {error}", file=sys.stderr)
            return 1

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)
    with tempfile.TemporaryDirectory(
        prefix="cx-realms-", dir=os.environ["XDG_RUNTIME_DIR"]
    ) as tmp, ExitStack() as stack:
        private = Path(tmp)
        config = three_realms.load_config(
            config_path=args.config,
            pack_override=args.pack,
            framing_override=args.framing,
            cache_dir_override=private / "prepared",
        )
        try:
            workspace_images, frames = prepare_preview_images(
                config, args.terrestrial_scene, private, layered_realms=args.layered_realms
            )
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"preview_realms.py: {error}", file=sys.stderr)
            return 1

        fallback = private / "fallback.png"
        Image.new("RGB", (64, 64), config.canvas_color).save(fallback, format="PNG")

        parra = three_realms.find_parra()
        parra_cfg = resolve_parra_config(reduced_motion=not args.live_motion)
        flags = three_realms.parra_flags(
            parra_config=parra_cfg,
            parra_socket=private / "p.sock",
            parra_state=private / "state.toml",
            parra_cache_dir=private / "cache",
        )
        daemon = None
        try:
            updates = three_realms.workspace_updates
            if frames:
                updates = partial(
                    horizontal_updates, control=open_pan_control(stack), images=workspace_images,
                    frames_by_workspace=frames,
                )
            daemon = three_realms.ensure_parra_daemon(parra, flags)
            sp.run(
                [parra, "set", "--output", OUTPUT, *flags, str(fallback)],
                check=True,
                timeout=8,
            )
            three_realms.watch(
                parra,
                workspace_images,
                flags=flags,
                outputs_filter={OUTPUT},
                updates=updates,
            )
        except SystemExit:
            return 0
        finally:
            three_realms.stop_process(daemon)
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_cfg = three_realms.expand_path(
        os.environ.get("CHAACUX_REALMS_CONFIG", three_realms.DEFAULT_CONFIG)
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=default_cfg, help="TOML configuration file")
    parser.add_argument("--pack", type=Path, default=None, help="Override artwork pack directory")
    scenes = parser.add_mutually_exclusive_group()
    scenes.add_argument(
        "--terrestrial-scene", type=Path, metavar="DIR",
        help="Render workspace 2 from a three-layer scene.toml in DIR",
    )
    scenes.add_argument(
        "--layered-realms", action="store_true",
        help="Render workspaces 1–3 from the scene.toml beside each configured image",
    )
    parser.add_argument(
        "--framing",
        choices=three_realms.VALID_FRAMINGS,
        default=None,
        help="Override framing mode (fit or native)",
    )
    motion = parser.add_mutually_exclusive_group()
    motion.add_argument(
        "--animate-pan", action="store_true",
        help="Animate layer movement in the private preview (requires --layered-realms)",
    )
    motion.add_argument(
        "--reduced-motion",
        action="store_true",
        help="Use parra-reduced-motion.toml (default; disables Parra scroll and zoom)",
    )
    motion.add_argument(
        "--live-motion",
        action="store_true",
        help="Use ~/.config/parra/niri.toml instead of parra-reduced-motion.toml",
    )
    parser.add_argument("--nested-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--pan", choices=("left", "right"), help=argparse.SUPPRESS)
    parser.add_argument("--host-display", default="", help=argparse.SUPPRESS)
    parser.add_argument("--host-socket", default="", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.animate_pan and not args.layered_realms:
        parser.error("--animate-pan requires --layered-realms")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.pan:
        return send_pan(args.pan)
    if args.nested_worker:
        return run_nested_worker(args)

    # Validate config, artwork paths, Niri KDL, and Parra config before launching nested Niri.
    three_realms.load_config(
        config_path=args.config,
        pack_override=args.pack,
        framing_override=args.framing,
    )

    env = os.environ.copy()
    if not (env.get("WAYLAND_DISPLAY") or env.get("DISPLAY")):
        raise SystemExit("preview_realms.py: run from a graphical session")

    host_display = env.get("WAYLAND_DISPLAY", "")
    host_socket = env.pop("NIRI_SOCKET", "")
    env.pop("NIRI_CONFIG", None)
    env["CHAACUX_PREVIEW_PYTHON"] = sys.executable
    env["CHAACUX_PREVIEW_SCRIPT"] = str(Path(__file__).resolve())

    sp.run(["niri", "validate", "-c", str(PREVIEW_KDL)], check=True, env=env)
    parra_cfg = None if args.animate_pan else resolve_parra_config(reduced_motion=not args.live_motion)
    if parra_cfg is not None:
        sp.run(
            [three_realms.find_parra(), "daemon", "--backend", "niri", "--config", str(parra_cfg), "--check"],
            check=True,
            env=env,
        )

    worker_cmd = [
        sys.executable,
        "-B",
        str(Path(__file__).resolve()),
        "--nested-worker",
        "--host-display",
        host_display,
        "--host-socket",
        host_socket,
        "--config",
        str(args.config.resolve()),
    ]
    if args.pack is not None:
        worker_cmd.extend(["--pack", str(args.pack.resolve())])
    if args.terrestrial_scene is not None:
        worker_cmd.extend(["--terrestrial-scene", str(args.terrestrial_scene.resolve())])
    if args.layered_realms:
        worker_cmd.append("--layered-realms")
    if args.animate_pan:
        worker_cmd.append("--animate-pan")
    if args.framing is not None:
        worker_cmd.extend(["--framing", args.framing])
    if args.live_motion:
        worker_cmd.append("--live-motion")

    command = ["dbus-run-session", "--", "niri", "-c", str(PREVIEW_KDL), "--", *worker_cmd]
    if args.animate_pan:
        # GDK can terminate the worker on a Wayland disconnect. Keep cleanup in the launcher.
        with tempfile.TemporaryDirectory(prefix="cx-anim-", dir=env["XDG_RUNTIME_DIR"]) as tmp:
            env["CHAACUX_ANIMATED_PAN_SOCKET"] = str(Path(tmp) / "pan.sock")
            return sp.run(command, env=env).returncode
    os.execvpe(command[0], command, env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
