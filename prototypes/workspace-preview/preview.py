#!/usr/bin/env python3
"""Launch the ChaacUX workspace-role preview inside a new Niri window."""

import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
ROLES = ("build", "research", "lab", "play")


def load_roles(settings):
    with settings.open("rb") as source:
        data = tomllib.load(source)
    if set(data) != set(ROLES):
        raise ValueError("Settings must contain build, research, lab and play sections.")
    roles = {}
    for key in ROLES:
        role = data[key]
        name = role.get("name", "").strip()
        accent = role.get("accent", "")
        image = settings.parent / role.get("wallpaper", "")
        if not name or not name.isprintable():
            raise ValueError(f"{key}.name must be printable and nonempty.")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            raise ValueError(f"{key}.accent must be a six-digit hex color.")
        if not image.is_file():
            raise ValueError(f"{key}.wallpaper is missing: {image}")
        roles[key] = {"name": name, "accent": accent, "wallpaper": image.resolve()}
    return roles


def write_bar(roles, folder):
    config = {
        "layer": "top",
        "height": 42,
        "modules-left": ["niri/workspaces"],
        "niri/workspaces": {
            "format": "{icon}",
            "display-condition": "keep-named",
            "disable-markup": True,
            "format-icons": {key: role["name"] for key, role in roles.items()},
        },
    }
    (folder / "waybar.json").write_text(json.dumps(config))
    style = (HERE / "style.css").read_text()
    for key, role in roles.items():
        selector = f"#workspaces button#niri-workspace-{key}"
        style += f"\n{selector} {{ color: {role['accent']}; }}\n"
        style += f"{selector}.active {{ border-bottom-color: {role['accent']}; }}\n"
    (folder / "style.css").write_text(style)


def query(message):
    return json.loads(subprocess.check_output(["niri", "msg", "--json", message], timeout=5))


def stop(process):
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_worker(settings, host_display, host_socket):
    display = os.environ.get("WAYLAND_DISPLAY")
    socket = os.environ.get("NIRI_SOCKET")
    if not display or not socket or display == host_display or socket == host_socket:
        raise RuntimeError("Expected a private Niri display and IPC socket.")
    if set(query("outputs")) != {"winit"}:
        raise RuntimeError("Expected a nested Niri window.")

    def interrupt(*_):
        raise SystemExit

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    roles = load_roles(settings)
    with tempfile.TemporaryDirectory(prefix="chaacux-waybar-") as temp:
        folder = Path(temp)
        write_bar(roles, folder)
        bar = background = events = None
        current = None
        try:
            bar = subprocess.Popen(["waybar", "-c", folder / "waybar.json", "-s", folder / "style.css"])
            events = subprocess.Popen(["niri", "msg", "--json", "event-stream"], stdout=subprocess.PIPE, text=True)
            print(f"ChaacUX preview socket: {socket}", flush=True)
            for line in events.stdout:
                if not json.loads(line).keys() & {"WorkspacesChanged", "WorkspaceActivated"}:
                    continue
                name = next((ws["name"] for ws in query("workspaces") if ws["is_active"]), None)
                if name == current and background is not None and background.poll() is None:
                    continue
                role = roles.get(name)
                replacement = subprocess.Popen(
                    ["swaybg", "-i", role["wallpaper"], "-m", "fill"] if role else ["swaybg", "-c", "#16171a"]
                )
                stop(background)
                background, current = replacement, name
        finally:
            for process in (events, background, bar):
                stop(process)


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--nested-worker":
        run_worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=HERE / "roles.toml")
    args = parser.parse_args()
    settings = args.settings.resolve()
    try:
        load_roles(settings)
    except (ValueError, OSError, TypeError, AttributeError) as exc:
        parser.error(str(exc))

    env = os.environ.copy()
    host_display = env.get("WAYLAND_DISPLAY", "")
    if not host_display:
        parser.error("Run this preview from a Wayland desktop.")
    host_socket = env.pop("NIRI_SOCKET", "")
    env.pop("NIRI_CONFIG", None)
    env.pop("WAYLAND_SOCKET", None)
    env["GIO_USE_VFS"] = "local"
    env["GTK_USE_PORTAL"] = "0"
    config = HERE / "niri.kdl"
    subprocess.run(["niri", "validate", "-c", config], check=True, env=env)
    os.execvpe("dbus-run-session", [
        "dbus-run-session", "--", "niri", "-c", str(config), "--",
        sys.executable, str(Path(__file__).resolve()), "--nested-worker",
        str(settings), host_display, host_socket,
    ], env)


if __name__ == "__main__":
    main()
