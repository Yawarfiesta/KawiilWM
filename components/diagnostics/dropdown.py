"""Shared Waybar tab state and layer-shell placement for dropdowns."""

import json
import os
from pathlib import Path
import signal
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell

SIGNAL_PATH = "/org/chaacux/WaybarDropdown"
SIGNAL_INTERFACE = "org.chaacux.WaybarDropdown"
STATUS_TAB_WIDTH = 100
STATUS_LAYOUT = os.environ.get("KAWIILWM_WAYBAR_LAYOUT")
# Right inset (11 px), calendar and clock (206 px), and half a status tab.
# Hyprland profiles add a 32 px surface margin. See config/waybar/style.css.
DIAGNOSTICS_CENTER_FROM_RIGHT = 267 + (32 if STATUS_LAYOUT == "hyprland" else 0)
BLUETOOTH_CENTER_FROM_RIGHT = DIAGNOSTICS_CENTER_FROM_RIGHT + STATUS_TAB_WIDTH * (
    2 if STATUS_LAYOUT in {"hyprland", "preview"} else 1
)


class Dropdown(Gtk.Application):
    def __init__(self, slug, title, tab_center, *,
                 edge=GtkLayerShell.Edge.RIGHT, minimum_margin=0):
        app_name = "".join(word.capitalize() for word in slug.split("-"))
        super().__init__(application_id=f"org.chaacux.Waybar{app_name}",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.slug = slug
        self.title = title
        self.tab_text = title
        self.tab_center = tab_center
        self.edge = edge
        self.minimum_margin = minimum_margin
        self.panel = None
        self.pipe_watch = 0
        self.signal_watch = 0
        self.bus_watch = 0

    def do_command_line(self, command_line):
        args = command_line.get_arguments()[1:]
        remote = command_line.get_is_remote()
        if args == ["--serve"] and not remote:
            if not GtkLayerShell.is_supported():
                command_line.printerr_literal(f"{self.title} needs a layer-shell compositor.\n")
                return 1
            self.hold()
            self.pipe_watch = GLib.io_add_watch(
                sys.stdout.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_ERR | GLib.IO_HUP,
                self.pipe_closed,
            )
            self.signal_watch = GLib.unix_signal_add(
                GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.stop,
            )
            self.bus_watch = self.get_dbus_connection().signal_subscribe(
                None, SIGNAL_INTERFACE, "Opening", SIGNAL_PATH, None,
                Gio.DBusSignalFlags.NONE, self.peer_opening,
            )
            self.publish(False)
            self.start()
            return 0
        if args == ["--toggle"] and remote:
            self.toggle()
            return 0
        return 2

    def start(self):
        pass

    def do_shutdown(self):
        if self.bus_watch:
            self.get_dbus_connection().signal_unsubscribe(self.bus_watch)
        for source in (self.pipe_watch, self.signal_watch):
            if source:
                GLib.source_remove(source)
        Gtk.Application.do_shutdown(self)

    def pipe_closed(self, *_):
        self.pipe_watch = 0
        self.quit()
        return GLib.SOURCE_REMOVE

    def stop(self):
        self.signal_watch = 0
        self.quit()
        return GLib.SOURCE_REMOVE

    def publish(self, opened):
        try:
            print(json.dumps({"text": self.tab_text, "class": "open" if opened else "closed"}),
                  flush=True)
        except BrokenPipeError:
            self.quit()

    def peer_opening(self, _bus, _sender, _path, _interface, _signal, params):
        if params.unpack() != (self.slug,) and self.panel and self.panel.get_visible():
            self.close_panel()

    def toggle(self):
        if self.panel is None:
            self.panel = self.create_panel()
        if self.panel.get_visible():
            self.close_panel()
        else:
            self.get_dbus_connection().emit_signal(
                None, SIGNAL_PATH, SIGNAL_INTERFACE, "Opening", GLib.Variant("(s)", (self.slug,)),
            )
            self.panel.show_all()
            self.panel.present()
            self.on_open()
            self.publish(True)

    def on_open(self):
        pass

    def on_close(self):
        pass

    def close_panel(self, *_):
        self.on_close()
        self.panel.hide()
        self.publish(False)
        return True

    def key_press(self, _window, event):
        return self.close_panel() if event.keyval == Gdk.KEY_Escape else False

    def create_panel(self):
        window = Gtk.ApplicationWindow(application=self, title=self.title)
        window.set_name("preview-dropdown")
        window.set_decorated(False)
        window.set_resizable(False)
        GtkLayerShell.init_for_window(window)
        GtkLayerShell.set_namespace(window, f"chaacux-{self.slug}-panel")
        GtkLayerShell.set_layer(window, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(window, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(window, self.edge, True)
        # Zone zero starts below Waybar's reserved space.
        GtkLayerShell.set_exclusive_zone(window, 0)
        # Give Escape to the dropdown only while it is visible.
        GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        window.connect("key-press-event", self.key_press)
        window.connect("delete-event", self.close_panel)

        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).with_name("panel.css")))
        Gtk.StyleContext.add_provider_for_screen(
            window.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        content = self.build_content()
        content.set_name("dropdown-content")
        window.add(content)
        content.show_all()
        width = content.get_preferred_width()[1]
        GtkLayerShell.set_margin(window, self.edge,
                                 max(self.minimum_margin, self.tab_center - width // 2))
        return window
