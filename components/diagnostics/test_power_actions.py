import os
import unittest
from unittest.mock import Mock, patch

from power_actions import COMMANDS, commands_for, detect_init, request_action

SESSION = (
    ("Lock", ("/usr/bin/swaylock", "--daemonize")),
    ("Log out", ("/usr/bin/niri", "msg", "action", "quit", "--skip-confirmation")),
)
EXPECTED = {
    "systemd": SESSION + (
        ("Restart", ("/usr/bin/systemctl", "--check-inhibitors=yes", "reboot")),
        ("Shut down", ("/usr/bin/systemctl", "--check-inhibitors=yes", "poweroff")),
    ),
    "elogind": SESSION + (
        ("Restart", ("/usr/bin/loginctl", "reboot")),
        ("Shut down", ("/usr/bin/loginctl", "poweroff")),
    ),
    None: SESSION,
}


class PowerActionsTests(unittest.TestCase):
    def test_nested_preview_cannot_dispatch_even_with_live_config(self):
        for env in ({}, {"CHAACUX_POWER_ACTIONS": "preview"},
                    {"CHAACUX_POWER_ACTIONS": "live", "CHAACUX_POWER_PREVIEW": "1"}):
            for init in EXPECTED:
                with self.subTest(env=env, init=init):
                    spawn = Mock()
                    commands = commands_for(init)
                    for action in commands:
                        self.assertIsNone(request_action(action, env, spawn, commands))
                    spawn.assert_not_called()

    def test_live_commands_are_fixed_per_init_and_do_not_force_power_actions(self):
        for init, cases in EXPECTED.items():
            commands = commands_for(init)
            self.assertEqual(list(commands), [action for action, _ in cases])
            for action, command in cases:
                with self.subTest(init=init, action=action):
                    spawn = Mock()
                    self.assertIs(request_action(action, {"CHAACUX_POWER_ACTIONS": "live"},
                                                 spawn, commands), spawn.return_value)
                    spawn.assert_called_once_with(command)

    def test_detection_uses_only_the_executable_for_the_current_init(self):
        cases = (
            (True, {"/usr/bin/systemctl", "/usr/bin/loginctl"}, "systemd"),
            (True, {"/usr/bin/loginctl"}, None),
            (False, {"/usr/bin/systemctl", "/usr/bin/loginctl"}, "elogind"),
            (False, {"/usr/bin/systemctl"}, None),
            (False, set(), None),
        )
        for systemd_booted, executables, init in cases:
            with (
                self.subTest(systemd_booted=systemd_booted, executables=executables),
                patch("power_actions.os.path.isdir", return_value=systemd_booted),
                patch("power_actions.which", side_effect=executables.__contains__),
            ):
                self.assertEqual(detect_init(), init)

    def test_unknown_or_unavailable_action_never_executes(self):
        for action, commands in (("Unknown", COMMANDS), ("Restart", commands_for(None))):
            with self.subTest(action=action):
                spawn = Mock()
                with self.assertRaises(KeyError):
                    request_action(action, {"CHAACUX_POWER_ACTIONS": "live"}, spawn, commands)
                spawn.assert_not_called()

    def test_this_host_keeps_its_commands(self):
        session = os.environ.get("KAWIILWM_SESSION") or os.environ.get("CHAACUX_SESSION")
        self.assertEqual(COMMANDS, commands_for(detect_init(), session))

    def test_hyprland_logout_targets_hyprland(self):
        commands = commands_for("systemd", "hyprland")
        spawn = Mock()
        env = {"CHAACUX_POWER_ACTIONS": "live", "CHAACUX_POWER_PREVIEW": "1"}
        self.assertIsNone(request_action("Log out", env, spawn, commands))
        spawn.assert_not_called()
        del env["CHAACUX_POWER_PREVIEW"]
        request_action("Log out", env, spawn, commands)
        spawn.assert_called_once_with(("/usr/bin/hyprctl", "dispatch", "hl.dsp.exit()"))


if __name__ == "__main__":
    unittest.main()
