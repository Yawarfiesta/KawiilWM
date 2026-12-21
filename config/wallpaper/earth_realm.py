"""Show the local Earth layers on Niri workspace index 2 using Parra."""

import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import tempfile
import time


def compose():
    assets = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "niri/assets"
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "chaacux"
    cache.mkdir(exist_ok=True, parents=True)
    scene = cache / "earth-panorama.png"
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        ready = Path(temp) / scene.name
        sp.run(["magick", assets / "earth_hp1.png", assets / "earth_hp2.png",
                "-compose", "over", "-composite", "-resize", "1920x1080",
                "-background", "#111619", "-gravity", "center", "-extent", "1920x1080",
                ready], check=True)
        ready.replace(scene)
    return scene


def watch(parra, scene):
    active = set()
    with sp.Popen(["niri", "msg", "--json", "event-stream"], stdout=sp.PIPE, text=True) as events:
        try:
            for line in events.stdout:
                event = json.loads(line)
                if not (event.keys() & {"WorkspacesChanged", "WorkspaceActivated"}):
                    continue
                spaces = json.loads(sp.check_output(["niri", "msg", "--json", "workspaces"]))
                wanted = {w["output"] for w in spaces if w["is_active"] and w["idx"] == 2 and w["output"]}
                for output in active - wanted:
                    sp.run([parra, "restore", "--output", output], check=True)
                    active.remove(output)
                for output in wanted - active:
                    sp.run([parra, "set", "--no-save", "--output", output, scene], check=True)
                    active.add(output)
        finally:
            events.terminate()
            for output in active:
                sp.run([parra, "restore", "--output", output], check=False)


def main():
    parra = shutil.which("parra") or str(Path.home() / ".local/bin/parra")
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    display = Path(os.environ["WAYLAND_DISPLAY"]).name
    with (runtime / f"chaacux-earth-{display}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return

        def stop(*_):
            raise SystemExit

        signal.signal(signal.SIGTERM, stop)
        scene = compose()
        ping = [parra, "ping"]
        quiet = {"stdout": sp.DEVNULL, "stderr": sp.DEVNULL}
        daemon = None
        try:
            if sp.run(ping, **quiet).returncode:
                daemon = sp.Popen([parra, "daemon"])
                for _ in range(50):
                    if sp.run(ping, **quiet).returncode == 0:
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Parra did not become ready")
            watch(parra, scene)
        finally:
            if daemon and daemon.poll() is None:
                daemon.terminate()
                daemon.wait()


if __name__ == "__main__":
    main()
