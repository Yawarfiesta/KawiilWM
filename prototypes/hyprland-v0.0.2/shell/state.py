"""Desktop state for the ChaacUX shell, read from Hyprland's IPC.

Pure Python (no GTK) so it can be tested without a compositor. Uses
`hyprctl -j` for snapshots and the event socket (.socket2.sock) to know when
to refresh; without the socket it polls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time

PLANES = {
    1: ("01 Software", "RAIN (FLOW)"),
    2: ("02 LLMs", "MAIZE (GROWTH)"),
    3: ("03 Research", "STONE (RECORD)"),
}


@dataclass
class Ribbon:
    column: int = 0          # 1-based column of the focused window, 0 if none
    columns: int = 0
    title: str = ""

    @property
    def zone(self) -> str:
        """LEFT, CENTER or RIGHT third of the ribbon, as on the footer."""
        if not self.columns or not self.column:
            return ""
        third = (self.column - 1) * 3 // self.columns
        return ("LEFT", "CENTER", "RIGHT")[third]


@dataclass
class Snapshot:
    workspace: int = 1
    ribbon: Ribbon = field(default_factory=Ribbon)

    @property
    def plane(self) -> tuple[str, str]:
        return PLANES.get(self.workspace, (f"{self.workspace:02d}", ""))


def column_of(clients: list[dict], workspace: int, address: str) -> tuple[int, int]:
    """Return (column, columns) for a window on a scrolling workspace.

    Columns are the distinct x positions of tiled windows, left to right.
    """
    xs = sorted({c["at"][0] for c in clients
                 if c.get("workspace", {}).get("id") == workspace and not c.get("floating")})
    for c in clients:
        if c.get("address") == address and not c.get("floating") and c["at"][0] in xs:
            return xs.index(c["at"][0]) + 1, len(xs)
    return 0, len(xs)


def snapshot_from(active_ws: dict, active_win: dict, clients: list[dict]) -> Snapshot:
    ws = int(active_ws.get("id", 1))
    column, columns = column_of(clients, ws, active_win.get("address", "")) if active_win else (0, 0)
    return Snapshot(ws, Ribbon(column, columns, (active_win or {}).get("title", "")))


def hyprctl(what: str):
    out = subprocess.run(["hyprctl", "-j", what], capture_output=True, text=True, timeout=3).stdout
    try:
        return json.loads(out or "null")
    except json.JSONDecodeError:
        return None


def read_snapshot() -> Snapshot:
    return snapshot_from(hyprctl("activeworkspace") or {}, hyprctl("activewindow") or {},
                         hyprctl("clients") or [])


def event_socket() -> Path | None:
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not sig or not runtime:
        return None
    path = Path(runtime) / "hypr" / sig / ".socket2.sock"
    return path if path.exists() else None


def watch(callback, poll: float = 1.0) -> None:
    """Call callback(Snapshot) on every change. Blocks; run it in a thread."""
    callback(read_snapshot())
    path = event_socket()
    if path is None:  # no event socket: poll
        last = None
        while True:
            time.sleep(poll)
            snap = read_snapshot()
            if snap != last:
                callback(snap)
                last = snap
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(str(path))
        for _line in sock.makefile():
            callback(read_snapshot())


# ---- status pills ----------------------------------------------------------

def kernel() -> str:
    release = os.uname().release
    return ".".join(release.split(".")[:2])


def battery() -> str:
    for supply in Path("/sys/class/power_supply").glob("BAT*"):
        try:
            return (supply / "capacity").read_text().strip() + "%"
        except OSError:
            pass
    return ""


def services_up(names: list[str], check: str) -> list[str]:
    if not check:
        return []
    cmd = check.split()
    if not shutil.which(cmd[0]):
        return []
    return [n for n in names if subprocess.run([*cmd, n], capture_output=True).returncode == 0]


def status_pills(env: dict | None = None) -> list[str]:
    env = os.environ if env is None else env
    pills = [f"{env.get('CHAACUX_DISTRO', 'linux')} {kernel()} · {env.get('CHAACUX_SEAT', '')}".rstrip(" ·")]
    up = services_up(env.get("CHAACUX_SERVICES", "").split(), env.get("CHAACUX_SERVICE_CHECK", ""))
    if "pipewire" in up:
        pills.append("pw")
    level = battery()
    if level:
        pills.append(f"bat {level}")
    pills.append(time.strftime("%H:%M %Z"))
    return pills
