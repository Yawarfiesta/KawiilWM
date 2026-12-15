"""Native Hyprland layer surfaces for the ChaacUX dock and Ribbon."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer
from council import Council, choice

ROOT = Path(__file__).resolve().parents[2]
PREFS = Path(GLib.get_user_config_dir()) / "chaacux" / "ribbon.json"
DEFAULT = ["Terminal", "Files", "The Council", "Audio", "Diagnostics"]
MARKS = dict(zip(DEFAULT, ["›_", "▱", "♜", "♫", "⌁"]))
MARKS.update({"Launcher": "⠿", "Bluetooth": "ᛒ", "Calendar": "◈"})
ANGLES = (157, 124, 90, 56, 23)
EDGE = Layer.Edge


def layer(name, edge):
    win = Gtk.Window()
    win.set_name(name)
    Layer.init_for_window(win)
    Layer.set_namespace(win, name)
    Layer.set_layer(win, Layer.Layer.OVERLAY)
    Layer.set_anchor(win, edge, True)
    Layer.set_exclusive_zone(win, -1)
    win.set_visual(win.get_screen().get_rgba_visual())
    return win


def load_prefs():
    try:
        data = json.loads(PREFS.read_text())
        avatar, slots = data["avatar"], data["slots"]
        if avatar in AVATARS and isinstance(slots, list) and len(slots) == 5 and all(x in ["", *MARKS] for x in slots):
            return avatar, slots
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return ("av5" if "av5" in AVATARS else AVATARS[0]), DEFAULT.copy()


AVATARS = sorted(p.stem for p in (ROOT / "assets").glob("av[0-9].svg"))


def button(label, action, tip=None):
    widget = Gtk.Button(label=label)
    widget.connect("clicked", lambda *_: action())
    if tip:
        widget.set_tooltip_text(tip)
    return widget


def dispatch(expression):
    subprocess.Popen(["hyprctl", "dispatch", expression])


def focus_zone(zone):
    def query(name):
        return json.loads(subprocess.check_output(["hyprctl", "-j", name], timeout=2))
    try:
        workspace = query("activeworkspace")["id"]
        clients = sorted((c for c in query("clients") if c["workspace"]["id"] == workspace
                          and c["mapped"] and not c["floating"]), key=lambda c: c["at"][0])
        columns = list(dict.fromkeys(c["at"][0] for c in clients))
        if columns:
            x = columns[[0, len(columns) // 2, -1][zone]]
            address = next(c["address"] for c in clients if c["at"][0] == x)
            if re.fullmatch(r"0x[0-9a-fA-F]+", address):
                dispatch(f'hl.dsp.focus({{ window = "address:{address}" }})')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Ribbon focus: {exc}", flush=True)


class Desktop:
    def __init__(self, app):
        self.app = app
        self.avatar, self.slots = load_prefs()
        self.council = self.settings = None
        self.opened = False
        self.dock = layer("chaacux-medallion", EDGE.TOP)
        if os.getenv("KAWIILWM_PROFILE") == "creative":
            # On narrow outputs, give the bar's workspace and status buttons
            # the full top edge. Zone zero places the dock below Waybar.
            monitor = Gdk.Display.get_default().get_monitor(0)
            if monitor and monitor.get_geometry().width < 960:
                Layer.set_exclusive_zone(self.dock, 0)
        app.add_window(self.dock)
        self.dock.connect("key-press-event", self.on_key)
        self.canvas = Gtk.Fixed()
        self.dock.add(self.canvas)
        self.redraw_dock()
        self.dock.show_all()
        self.ribbon = layer("chaacux-ribbon", EDGE.BOTTOM)
        app.add_window(self.ribbon)
        for side in (EDGE.LEFT, EDGE.RIGHT):
            Layer.set_anchor(self.ribbon, side, True)
            Layer.set_margin(self.ribbon, side, 42)
        Layer.set_margin(self.ribbon, EDGE.BOTTOM, 8)
        Layer.auto_exclusive_zone_enable(self.ribbon)
        row = Gtk.Box(spacing=5)
        self.ribbon.add(row)
        row.pack_start(Gtk.Label(label=" RIBBON "), False, False, 0)
        for i, name in enumerate(("Left", "Center", "Right")):
            row.pack_start(button(name, lambda zone=i: focus_zone(zone)), False, False, 0)
        shortcuts = [
            ("Super+H  ◂", 'hl.dsp.focus({ direction = "left" })'),
            ("Super+L  ▸", 'hl.dsp.focus({ direction = "right" })'),
            ("Super+U  Plane", 'hl.dsp.focus({ workspace = "e+1" })'),
            ("Super+R  Width", 'hl.dsp.layout("colresize +conf")'),
        ]
        row.pack_end(button("Super+D  Fuzzel", lambda: self.launch("Launcher")), False, False, 0)
        for label, expression in reversed(shortcuts):
            row.pack_end(button(label, lambda expr=expression: dispatch(expr)), False, False, 0)
        self.ribbon.show_all()

    def on_key(self, _, event):
        if event.keyval == Gdk.KEY_Escape and self.opened:
            self.toggle()
            return True
        return False

    def toggle(self):
        self.opened = not self.opened
        self.redraw_dock()

    def redraw_dock(self):
        for widget in self.canvas.get_children():
            widget.destroy()
        width, height = (382, 202) if self.opened else (80, 85)
        center = width // 2
        self.canvas.set_size_request(width, height)
        self.dock.resize(width, height)
        Layer.set_keyboard_mode(self.dock, Layer.KeyboardMode.ON_DEMAND if self.opened else Layer.KeyboardMode.NONE)
        if self.opened:
            bg = Gtk.DrawingArea()
            bg.set_size_request(width, height)
            bg.connect("draw", self.draw_arc)
            self.canvas.put(bg, 0, 0)
        self.pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ROOT / "assets" / (self.avatar + ".svg")), 44, 44, True)
        avatar = Gtk.Button()
        avatar.set_tooltip_text("Quick dock")
        avatar.connect("clicked", lambda *_: self.toggle())
        avatar.set_name("avatar")
        avatar.get_accessible().set_name("Quick dock")
        drawing = Gtk.DrawingArea()
        drawing.set_size_request(72, 72)
        avatar.add(drawing)
        drawing.connect("draw", self.draw_medallion)
        drawing.add_tick_callback(self.tick)
        self.canvas.put(avatar, center - 36, 7)
        if self.opened:
            self.canvas.put(button("Customize", self.customize), center - 47, 83)
            for angle, name in zip(ANGLES, self.slots):
                if not name:
                    continue
                rad = math.radians(angle)
                action = button(MARKS[name], lambda n=name: self.launch(n), name)
                action.set_name("satellite")
                action.get_accessible().set_name(name)
                action.set_size_request(38, 38)
                x, y = round(center + 156 * math.cos(rad)), round(156 * math.sin(rad))
                self.canvas.put(action, x - 19, y - 19)
                caption = Gtk.Label(label=name)
                caption.set_name("caption")
                self.canvas.put(caption, x - caption.get_layout().get_pixel_size()[0] // 2, y + 19)
        self.canvas.show_all()
        def input_region(*_):
            if self.dock.get_window():
                region = cairo.Region()
                for y in range(height):
                    if self.opened:
                        dx = int(math.sqrt(max(0, 156**2 - y**2)))
                        if dx:
                            region.union(cairo.RectangleInt(center-dx, y, 2*dx, 1))
                    elif 7 <= y < 79:
                        dx = int(math.sqrt(max(0, 36**2 - (y-43)**2)))
                        if dx:
                            region.union(cairo.RectangleInt(center-dx, y, 2*dx, 1))
                if self.opened:
                    for child in self.canvas.get_children():
                        if isinstance(child, (Gtk.Button, Gtk.Label)):
                            box = child.get_allocation()
                            region.union(cairo.RectangleInt(box.x, box.y, box.width, box.height))
                self.dock.input_shape_combine_region(region)
            return False
        GLib.idle_add(input_region)

    @staticmethod
    def draw_arc(widget, cr):
        cr.arc(widget.get_allocated_width()/2, 0, 156, 0, math.pi)
        cr.close_path()
        cr.set_source_rgba(.14, .11, .08, .96)
        cr.fill_preserve()
        cr.set_source_rgb(.68, .5, .30)
        cr.stroke()

    def tick(self, drawing, clock):
        frame = clock.get_frame_time() // 60000
        if Gtk.Settings.get_default().get_property("gtk-enable-animations") and frame != getattr(self, "frame", None):
            self.frame = frame
            drawing.queue_draw()
        return True

    def draw_medallion(self, _, cr):
        cr.translate(36, 36)
        cr.arc(0, 0, 35, 0, math.tau)
        cr.set_source_rgb(.13, .105, .08)
        cr.fill()
        swing = math.sin(GLib.get_monotonic_time() * math.tau / 7000000) if Gtk.Settings.get_default().get_property("gtk-enable-animations") else 0
        for radius, count, motion in [(32, 24, .26), (25, 36, -.21)]:
            cr.save()
            cr.rotate(swing * motion)
            cr.set_source_rgb(.83, .66, .42)
            cr.set_line_width(.8)
            cr.arc(0, 0, radius + 2.5, 0, math.tau)
            cr.stroke()
            for i in range(count):
                if radius == 32:
                    cr.move_to(-1.8, -radius + 1.4)
                    cr.line_to(0, -radius - 1.6)
                    cr.line_to(1.8, -radius + 1.4)
                    cr.close_path()
                    cr.stroke()
                else:
                    cr.arc(0, -radius, 1.1 if i % 9 == 0 else .65, 0, math.tau)
                    cr.fill()
                cr.rotate(math.tau / count)
            cr.restore()
        if self.avatar not in ("av5", "av6"):
            Gdk.cairo_set_source_pixbuf(cr, self.pix, -self.pix.get_width()/2, -self.pix.get_height()/2)
            cr.paint()
            return
        cr.push_group()
        Gdk.cairo_set_source_pixbuf(cr, self.pix, -self.pix.get_width()/2, -self.pix.get_height()/2)
        cr.paint()
        mask = cr.pop_group()
        cr.set_source_rgb(.96, .84, .60)
        cr.mask(mask)

    def launch(self, name):
        if self.opened:
            self.toggle()
        if name == "The Council":
            if self.council is None:
                self.council = Council()
                self.app.add_window(self.council)
                self.council.connect("destroy", lambda *_: setattr(self, "council", None))
            self.council.present()
            return
        diagnostics = ROOT / "components/diagnostics"
        commands = {"Terminal": ["ghostty", f"--theme={ROOT / 'config/ghostty/Xibalba'}"],
                    "Files": ["xdg-open", str(Path.home())],
                    "Audio": ["pavucontrol"],
                    "Launcher": ["fuzzel", "--config", str(ROOT / "config/fuzzel/fuzzel.ini")],
                    "Diagnostics": ["/usr/bin/python3", str(diagnostics/"panel.py"), "--toggle"],
                    "Bluetooth": ["/usr/bin/python3", str(diagnostics/"bluetooth_panel.py"), "--toggle"],
                    "Calendar": ["/usr/bin/python3", str(ROOT/"components/tzolkin/popup.py")]}
        subprocess.Popen(commands[name])

    def customize(self):
        if self.opened:
            self.toggle()
        if self.settings:
            self.settings.present()
            return
        win = Gtk.Window(title="Customize quick dock")
        self.settings = win
        self.app.add_window(win)
        win.connect("destroy", lambda *_: setattr(self, "settings", None))
        grid = Gtk.Grid(margin=16, column_spacing=12, row_spacing=8)
        win.add(grid)
        portraits = choice(AVATARS, AVATARS.index(self.avatar))
        grid.attach(Gtk.Label(label="Avatar"), 0, 0, 1, 1)
        grid.attach(portraits, 1, 0, 1, 1)
        options = ["Empty", *MARKS]
        slots = []
        for i, current in enumerate(self.slots, 1):
            combo = choice(options, options.index(current or "Empty"))
            slots.append(combo)
            grid.attach(Gtk.Label(label=f"Slot {i}"), 0, i, 1, 1)
            grid.attach(combo, 1, i, 1, 1)

        def save():
            avatar = portraits.get_active_text()
            names = [w.get_active_text() for w in slots]
            names = [n if n != "Empty" else "" for n in names]
            PREFS.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", dir=PREFS.parent, delete=False) as stream:
                json.dump({"avatar": avatar, "slots": names}, stream)
            os.replace(stream.name, PREFS)
            self.avatar, self.slots = avatar, names
            self.redraw_dock()
            win.destroy()
        grid.attach(button("Save", save), 1, 6, 1, 1)
        win.show_all()


def activate(app):
    if hasattr(app, "desktop"):
        return
    css = Gtk.CssProvider()
    css.load_from_path(str(Path(__file__).with_name("ribbon.css")))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    app.desktop = Desktop(app)


if __name__ == "__main__":
    app = Gtk.Application(application_id="org.chaacux.Ribbon", flags=Gio.ApplicationFlags.FLAGS_NONE)
    app.connect("activate", activate)
    raise SystemExit(app.run())
