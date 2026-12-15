"""ChaacUX council widget: a layer-shell panel for asking the council.

Run it once to show the panel; run it again (Alt+A in the prototype) to hide
or show it. Needs GTK 3, PyGObject and gtk-layer-shell, the same runtime as
the ChaacUX Waybar panels.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import council  # noqa: E402

CSS = b"""
#council { background-color: #111619; color: #E5DDC9; border: 1px solid #C48B59; }
#council-title { color: #D7AF59; font-weight: bold; letter-spacing: 2px; }
.council-card { background-color: #243238; padding: 8px 10px; }
.council-name { color: #C48B59; font-weight: bold; }
.council-verdict .council-name { color: #4FAE91; }
.council-error .council-name { color: #9B0000; }
.council-status { color: #4FAE91; }
"""

MODE_LABELS = {"pitch": "Pitch: compete, judge picks",
               "team": "Team: teams build, judge picks",
               "all": "All: everyone, one merged answer"}


class CouncilWidget(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="land.chaacux.Council")
        self.window = None
        self.running = False

    def do_activate(self):
        if self.window is not None:  # second launch toggles the panel
            self.window.set_visible(not self.window.get_visible())
            if self.window.get_visible():
                self.prompt.grab_focus()
            return
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.window = self.build()
        self.window.show_all()
        self.prompt.grab_focus()

    def build(self):
        window = Gtk.ApplicationWindow(application=self, title="Council")
        window.set_name("council")
        window.set_default_size(460, 640)
        GtkLayerShell.init_for_window(window)
        GtkLayerShell.set_namespace(window, "chaacux-council")
        GtkLayerShell.set_layer(window, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.ON_DEMAND)
        for edge, margin in ((GtkLayerShell.Edge.RIGHT, 24), (GtkLayerShell.Edge.TOP, 72),
                             (GtkLayerShell.Edge.BOTTOM, 72)):
            GtkLayerShell.set_anchor(window, edge, True)
            GtkLayerShell.set_margin(window, edge, margin)
        window.connect("key-press-event", self.on_key)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        title = Gtk.Label(label="COUNCIL", xalign=0)
        title.set_name("council-title")
        box.pack_start(title, False, False, 0)

        self.prompt = Gtk.Entry(placeholder_text="Ask the council…")
        self.prompt.get_accessible().set_name("Council prompt")
        self.prompt.connect("activate", lambda *_: self.start())
        box.pack_start(self.prompt, False, False, 0)

        row = Gtk.Box(spacing=8)
        self.mode = Gtk.ComboBoxText()
        for mode in council.MODES:
            self.mode.append(mode, MODE_LABELS[mode])
        self.mode.set_active_id("pitch")
        self.mode.get_accessible().set_name("Council mode")
        row.pack_start(self.mode, True, True, 0)
        self.button = Gtk.Button(label="Convene")
        self.button.connect("clicked", lambda *_: self.start())
        row.pack_start(self.button, False, False, 0)
        box.pack_start(row, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class("council-status")
        box.pack_start(self.status, False, False, 0)

        self.cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.cards)
        box.pack_start(scroll, True, True, 0)
        window.add(box)
        return window

    def on_key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.window.hide()
            return True
        return False

    def start(self):
        prompt = self.prompt.get_text().strip()
        if not prompt or self.running:
            return
        try:
            cfg = council.load_config()
        except (OSError, ValueError) as error:
            self.status.set_text(f"Config problem: {error}")
            return
        for child in self.cards.get_children():
            self.cards.remove(child)
        self.running = True
        self.button.set_sensitive(False)
        mode = self.mode.get_active_id()
        emit = lambda event: GLib.idle_add(self.on_event, event)
        threading.Thread(target=self.work, args=(mode, prompt, cfg, emit), daemon=True).start()

    def work(self, mode, prompt, cfg, emit):
        try:
            council.run(mode, prompt, cfg, emit=emit)
        except Exception:
            pass  # run() already emitted an error event
        finally:
            GLib.idle_add(self.finish)

    def finish(self):
        self.running = False
        self.button.set_sensitive(True)
        return GLib.SOURCE_REMOVE

    def card(self, heading, text, kind=""):
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        frame.get_style_context().add_class("council-card")
        if kind:
            frame.get_style_context().add_class(kind)
        name = Gtk.Label(label=heading, xalign=0)
        name.get_style_context().add_class("council-name")
        body = Gtk.Label(label=text, xalign=0, wrap=True, selectable=True)
        body.set_line_wrap_mode(2)  # Pango WORD_CHAR
        frame.pack_start(name, False, False, 0)
        frame.pack_start(body, False, False, 0)
        self.cards.pack_start(frame, False, False, 0)
        frame.show_all()

    def on_event(self, event):
        kind = event["type"]
        if kind == "start":
            self.status.set_text("Convened: " + ", ".join(event["agents"]))
        elif kind == "thinking":
            self.status.set_text(f"{event['agent']} is thinking…")
        elif kind == "answer":
            team = f" · TEAM {event['team'].upper()}" if event.get("team") else ""
            self.card(event["agent"].upper() + team, event["text"])
        elif kind == "agent_error":
            self.card(event["agent"].upper() + " · DROPPED", event["text"], "council-error")
        elif kind == "verdict":
            winner = event["winner"] or "unclear"
            self.card(f"VERDICT · {winner.upper()}", event["text"], "council-verdict")
        elif kind == "synthesis":
            self.card("COUNCIL ANSWER", event["text"], "council-verdict")
        elif kind == "error":
            self.status.set_text(f"Stopped: {event['text']}")
        elif kind == "done":
            self.status.set_text("Done.")
        return GLib.SOURCE_REMOVE


if __name__ == "__main__":
    raise SystemExit(CouncilWidget().run(sys.argv))
