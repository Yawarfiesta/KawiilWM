"""Fixed commands for the live Power menu, with a fail-closed preview.

Restart and Shut down depend on the host's login manager:
systemd hosts (Fedora) use systemctl; systemd-less hosts with elogind
(Void) use loginctl. A host with neither gets no power-off entries.
"""

import os
from shutil import which

SESSION_COMMANDS = {
    "Lock": ("/usr/bin/swaylock", "--daemonize"),
    "Log out": ("/usr/bin/niri", "msg", "action", "quit", "--skip-confirmation"),
}
HYPRLAND_LOGOUT = ("/usr/bin/hyprctl", "dispatch", "hl.dsp.exit()")

POWER_COMMANDS = {
    "systemd": {
        "Restart": ("/usr/bin/systemctl", "--check-inhibitors=yes", "reboot"),
        "Shut down": ("/usr/bin/systemctl", "--check-inhibitors=yes", "poweroff"),
    },
    # Use elogind's default inhibitor checks and polkit authorization.
    "elogind": {
        "Restart": ("/usr/bin/loginctl", "reboot"),
        "Shut down": ("/usr/bin/loginctl", "poweroff"),
    },
}


def detect_init():
    # /run/systemd/system is systemd's own "booted with systemd" marker.
    if os.path.isdir("/run/systemd/system"):
        return "systemd" if which("/usr/bin/systemctl") else None
    if which("/usr/bin/loginctl"):
        return "elogind"
    return None


def commands_for(init, session=None):
    commands = {**SESSION_COMMANDS, **POWER_COMMANDS.get(init, {})}
    if session == "hyprland":
        commands["Log out"] = HYPRLAND_LOGOUT
    return commands


COMMANDS = commands_for(
    detect_init(), os.environ.get("KAWIILWM_SESSION") or os.environ.get("CHAACUX_SESSION")
)


def live_enabled(env):
    return env.get("CHAACUX_POWER_ACTIONS") == "live" and "CHAACUX_POWER_PREVIEW" not in env


def request_action(action, env, spawn, commands=None):
    if live_enabled(env):
        return spawn((COMMANDS if commands is None else commands)[action])
    return None
