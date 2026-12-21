"""Compare three baked Earth frames in a private Niri and Parra session."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
DEFAULT_FRAMES = Path.home() / "Downloads/ChaacUX-Three-Realms-Baked"
OUTPUT = "winit"
WORKSPACES = ("Left", "Center", "Right")


def frames_in(folder):
    frames = {name: (folder / f"terrestrial-{name.lower()}.png").resolve()
              for name in WORKSPACES}
    for path in frames.values():
        if not path.is_file():
            raise FileNotFoundError(f"Missing baked frame: {path}")
    return frames


def niri_query(command):
    return json.loads(sp.check_output(["niri", "msg", "--json", command], timeout=5))


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except sp.TimeoutExpired:
            process.kill()
            process.wait()


def trial(folder, host_display, host_socket):
    if (not os.environ.get("WAYLAND_DISPLAY") or not os.environ.get("NIRI_SOCKET")
        or os.environ["WAYLAND_DISPLAY"] == host_display
        or os.environ["NIRI_SOCKET"] == host_socket
        or set(niri_query("outputs")) != {OUTPUT}):
        raise RuntimeError("The wallpaper trial requires a private nested Niri output")
    frames = frames_in(folder)

    def interrupt(*_):
        raise SystemExit

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)
    with tempfile.TemporaryDirectory(prefix="cx-earth-", dir=os.environ["XDG_RUNTIME_DIR"]) as tmp:
        private = Path(tmp)
        flags = ("--config", HERE / "adjacent.toml", "--socket", private / "p.sock",
                 "--state", private / "state.toml", "--cache-dir", private / "cache")
        daemon = sp.Popen(["parra", "daemon", "--backend", "niri", *flags])
        events = None
        try:
            for _ in range(60):
                if daemon.poll() is not None:
                    raise RuntimeError("Private Parra daemon exited")
                if sp.run(["parra", "ping", *flags], stdout=sp.DEVNULL,
                          stderr=sp.DEVNULL, timeout=3).returncode == 0:
                    break
                time.sleep(0.08)
            else:
                raise RuntimeError("Private Parra daemon did not become ready")

            events = sp.Popen(["niri", "msg", "--json", "event-stream"],
                              stdout=sp.PIPE, text=True)
            current = None
            for line in events.stdout:
                if not json.loads(line).keys() & {"WorkspacesChanged", "WorkspaceActivated"}:
                    continue
                workspace = next((w["name"] for w in niri_query("workspaces")
                                  if w["output"] == OUTPUT and w["is_active"]), None)
                frame = frames.get(workspace)
                if frame == current:
                    continue
                if frame is None:
                    command = ["parra", "restore", "--output", OUTPUT, *flags]
                else:
                    command = ["parra", "set", "--output", OUTPUT, "--no-save", *flags, frame]
                sp.run(command, check=True, timeout=8)
                current = frame
        finally:
            if events is not None:
                stop(events)
            stop(daemon)


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--nested-worker":
        trial(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", nargs="?", type=Path, default=DEFAULT_FRAMES)
    args = parser.parse_args()
    frames_in(args.frames)
    env = os.environ.copy()
    if not (env.get("WAYLAND_DISPLAY") or env.get("DISPLAY")):
        parser.error("run from a graphical session")
    host_display = env.get("WAYLAND_DISPLAY", "")
    host_socket = env.pop("NIRI_SOCKET", "")
    env.pop("NIRI_CONFIG", None)
    config = str(HERE / "adjacent.kdl")
    sp.run(["niri", "validate", "-c", config], check=True, env=env)
    os.execvpe("dbus-run-session", [
        "dbus-run-session", "--", "niri", "-c", config, "--",
        sys.executable, "-B", str(Path(__file__).resolve()), "--nested-worker",
        str(args.frames.resolve()), host_display, host_socket,
    ], env)


if __name__ == "__main__":
    main()
