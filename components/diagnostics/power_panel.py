"""Waybar Power menu with real actions enabled only by the live config."""

import os
import sys

from dropdown import Dropdown, Gdk, Gio, GLib, Gtk, GtkLayerShell
from power_actions import COMMANDS, live_enabled, request_action

PREVIEW_NOTICE = "Preview only. No session actions are run."


class PowerMenu(Dropdown):
    def __init__(self):
        # Center the 40 px medallion after the group margin, border, and inset.
        super().__init__("power-menu", "Power menu", 34,
                         edge=GtkLayerShell.Edge.LEFT, minimum_margin=11)
        self.tab_text = "⏻ Power menu"
        self.selected = None
        self.pending = None
        if not live_enabled(os.environ):
            self.default_notice = PREVIEW_NOTICE
        elif "Restart" in COMMANDS:
            self.default_notice = "Log out, restart, and shut down require confirmation."
        else:
            self.default_notice = "Log out requires confirmation. Restart and shutdown are unavailable."

    def build_content(self):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_size_request(270, -1)
        content.get_style_context().add_class("power-panel")

        self.pages = Gtk.Stack()
        content.add(self.pages)
        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pages.add_named(menu, "menu")
        self.actions = {}
        for action in COMMANDS:
            button = Gtk.Button(label=action)
            button.connect("clicked", self.request, action)
            menu.add(button)
            self.actions[action] = button

        confirmation = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pages.add_named(confirmation, "confirmation")
        self.question = Gtk.Label(xalign=0)
        self.question.get_style_context().add_class("power-question")
        confirmation.add(self.question)
        controls = Gtk.Box(spacing=6, homogeneous=True)
        self.cancel_button = Gtk.Button(label="Cancel")
        self.cancel_button.connect("clicked", self.cancel)
        self.confirm_button = Gtk.Button()
        self.confirm_button.connect("clicked", self.confirm)
        controls.add(self.cancel_button)
        controls.add(self.confirm_button)
        confirmation.add(controls)

        self.notice = Gtk.Label(label=self.default_notice, xalign=0, wrap=True, max_width_chars=34)
        content.add(self.notice)
        return content

    def show_menu(self, focus="Lock"):
        self.selected = None
        self.pages.set_visible_child_name("menu")
        self.actions[focus].grab_focus()

    def on_open(self):
        if self.pending is None:
            self.notice.set_text(self.default_notice)
        self.show_menu()

    def request(self, _button, action):
        if self.pending is not None:
            return
        self.notice.set_text(self.default_notice)
        if action == "Lock":
            self.finish(action)
            return
        self.selected = action
        self.question.set_text(f"{action}?")
        self.confirm_button.set_label(action)
        self.pages.set_visible_child_name("confirmation")
        self.cancel_button.grab_focus()

    def cancel(self, *_):
        if self.selected is not None:
            self.show_menu(self.selected)

    def confirm(self, *_):
        if self.selected is not None:
            self.finish(self.selected)

    def finish(self, action):
        self.show_menu(action)
        try:
            child = request_action(action, os.environ, self.spawn_action)
        except GLib.Error:
            self.notice.set_text(f"Could not start {action.lower()}.")
            return
        if child is None:
            self.notice.set_text(f"Preview only: {action} was not run.")
            return
        self.pending = child
        for button in self.actions.values():
            button.set_sensitive(False)
        self.notice.set_text(f"{action} requested.")
        child.wait_check_async(None, self.action_finished, action)

    @staticmethod
    def spawn_action(argv):
        return Gio.Subprocess.new(
            argv, Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE,
        )

    def action_finished(self, child, result, action):
        self.pending = None
        for button in self.actions.values():
            button.set_sensitive(True)
        try:
            child.wait_check_finish(result)
        except GLib.Error:
            self.notice.set_text(f"Could not {action.lower()}. Check permissions or blockers.")
            self.actions[action].grab_focus()
        else:
            if self.panel.get_visible():
                self.close_panel()

    def key_press(self, window, event):
        if event.keyval == Gdk.KEY_Escape and self.selected is not None:
            self.cancel()
            return True
        return super().key_press(window, event)


if __name__ == "__main__":
    raise SystemExit(PowerMenu().run(sys.argv))
