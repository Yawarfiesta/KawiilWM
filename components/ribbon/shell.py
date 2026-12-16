"""Native Hyprland layer surfaces for the KawiilWM dock and Ribbon."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer
from council import Council, choice

ROOT = Path(__file__).resolve().parents[2]
CONFIG_HOME = Path(GLib.get_user_config_dir())
PREFS = CONFIG_HOME / "kawiilwm" / "ribbon.json"
LEGACY_PREFS = CONFIG_HOME / "chaacux" / "ribbon.json"
DEFAULT = ["Terminal", "Files", "Popol Nah", "Audio", "Diagnostics"]
MARKS = dict(zip(DEFAULT, ["›_", "▱", "♜", "♫", "⌁"]))
MARKS.update({"Launcher": "⠿", "Bluetooth": "ᛒ", "Calendar": "◈"})
ANGLES = (157, 124, 90, 56, 23)
ARC_RADIUS = 156
AVATAR_SIZE = 120
AVATAR_RADIUS = AVATAR_SIZE // 2
MEDALLION_SCALE = AVATAR_SIZE / 72
PORTRAIT_SIZE = 44
AVATAR_TOP = 7
ARC_DEPTH = 126
OPEN_DURATION = 300_000  # microseconds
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
        try:
            contents = PREFS.read_text()
        except FileNotFoundError:
            contents = LEGACY_PREFS.read_text()
        data = json.loads(contents)
        avatar, raw_slots = data["avatar"], data["slots"]
        if isinstance(raw_slots, list):
            slots = ["Popol Nah" if x == "The Council" else x for x in raw_slots]
        else:
            slots = raw_slots
        if avatar in AVATARS and isinstance(slots, list) and len(slots) == 5 and all(x in ["", *MARKS] for x in slots):
            return avatar, slots
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return ("av5" if "av5" in AVATARS else AVATARS[0]), DEFAULT.copy()


AVATARS = sorted(
    (path.stem for path in (ROOT / "assets").glob("av*.svg") if re.fullmatch(r"av[0-9]+", path.stem)),
    key=lambda name: int(name[2:]),
)
TINTED_AVATARS = {"av5", "av6", "av7", "av8", "av9", "av10", "av11"}


def button(label, action, tip=None):
    widget = Gtk.Button(label=label)
    widget.connect("clicked", lambda *_: action())
    if tip:
        widget.set_tooltip_text(tip)
    return widget


def dispatch(expression):
    subprocess.Popen(["hyprctl", "dispatch", expression])


def arc_geometry(scale):
    # Scale both axes around the avatar's center in dock coordinates.
    center_y = AVATAR_TOP + AVATAR_RADIUS
    return center_y * (1 - scale), ARC_RADIUS * scale, ARC_DEPTH * scale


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
        with (ROOT / "themes" / "palette.toml").open("rb") as palette:
            self.colors = {
                name: tuple(channel / 255 for channel in bytes.fromhex(value.removeprefix("#")))
                for name, value in tomllib.load(palette)["colors"].items()
            }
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
        width, height = (382, ARC_DEPTH + 64) if self.opened else (AVATAR_SIZE + 8, AVATAR_SIZE + 13)
        center = width // 2
        self.canvas.set_size_request(width, height)
        self.dock.resize(width, height)
        Layer.set_keyboard_mode(self.dock, Layer.KeyboardMode.ON_DEMAND if self.opened else Layer.KeyboardMode.NONE)
        bg = shortcuts = None
        self.open_progress = float(self.opened)
        self.frame = None
        started = GLib.get_monotonic_time()
        settings = Gtk.Settings.get_default()
        if self.opened:
            if settings.get_property("gtk-enable-animations"):
                self.open_progress = 0.0
            bg = Gtk.DrawingArea()
            bg.set_size_request(width, height)
            bg.connect("draw", self.draw_arc)
            self.canvas.put(bg, 0, 0)
            shortcuts = Gtk.Fixed()
            shortcuts.set_size_request(width, height)
            shortcuts.set_opacity(self.open_progress)
            self.canvas.put(shortcuts, 0, 0)
            shortcuts.put(button("Customize", self.customize), center + AVATAR_RADIUS + 4, 11)
            for angle, name in zip(ANGLES, self.slots):
                if not name:
                    continue
                rad = math.radians(angle)
                action = button(MARKS[name], lambda n=name: self.launch(n), name)
                action.set_name("satellite")
                action.get_accessible().set_name(name)
                action.set_size_request(38, 38)
                x = center + round(ARC_RADIUS * math.cos(rad))
                y = 24 + round(ARC_DEPTH * math.sin(rad))
                shortcuts.put(action, x - 19, y - 19)
                caption = Gtk.Label(label=name)
                caption.set_name("caption")
                shortcuts.put(caption, x - caption.get_layout().get_pixel_size()[0] // 2, y + 19)
        self.portrait_resolution = round(PORTRAIT_SIZE * MEDALLION_SCALE)
        self.pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(ROOT / "assets" / (self.avatar + ".svg")),
            self.portrait_resolution, self.portrait_resolution, True,
        )
        avatar = Gtk.Button()
        avatar.set_tooltip_text("Quick dock")
        avatar.connect("clicked", lambda *_: self.toggle())
        avatar.set_name("avatar")
        avatar.get_accessible().set_name("Quick dock")
        drawing = Gtk.DrawingArea()
        drawing.set_size_request(AVATAR_SIZE, AVATAR_SIZE)
        avatar.add(drawing)
        drawing.connect("draw", self.draw_medallion)
        self.canvas.put(avatar, center - AVATAR_RADIUS, AVATAR_TOP)
        self.canvas.show_all()

        def input_region(*_):
            if self.dock.get_window() and avatar.get_parent() is self.canvas:
                region = cairo.Region()
                for offset in range(AVATAR_SIZE):
                    dx = round(math.sqrt(AVATAR_RADIUS**2 - (offset - AVATAR_RADIUS)**2))
                    region.union(cairo.RectangleInt(center - dx, AVATAR_TOP + offset, 2 * dx, 1))
                if shortcuts is not None and self.open_progress > 0:
                    top, half_width, depth = arc_geometry(self.open_progress)
                    for y in range(math.ceil(top), math.ceil(top + depth)):
                        dx = round(half_width * math.sqrt(1 - ((y - top) / depth)**2))
                        region.union(cairo.RectangleInt(center - dx, y, 2 * dx, 1))
                    if shortcuts.get_opacity() > 0:
                        for child in shortcuts.get_children():
                            box = child.get_allocation()
                            region.union(cairo.RectangleInt(box.x, box.y, box.width, box.height))
                self.dock.input_shape_combine_region(region)
            return False

        def tick(widget, clock):
            now = clock.get_frame_time()
            animate = settings.get_property("gtk-enable-animations")
            if bg is not None and self.open_progress < 1:
                elapsed = min(1, max(0, (now - started) / OPEN_DURATION)) if animate else 1
                self.open_progress = elapsed**2 * (3 - 2 * elapsed)
                shortcuts.set_opacity(max(0, (self.open_progress - .45) / .55))
                bg.queue_draw()
                input_region()
                widget.queue_draw()
            frame = now // 60000 if animate else None
            if frame != self.frame:
                self.frame = frame
                widget.queue_draw()
            return True

        drawing.add_tick_callback(tick)
        GLib.idle_add(input_region)

    def draw_arc(self, widget, cr):
        progress = self.open_progress
        if progress == 0:
            return
        cr.translate(widget.get_allocated_width() / 2, 0)
        for scale, color, opacity, line_width in (
            (1, "copper", 1, 2),
            (.88, "jade", .55, 1),
            (.75, "gold", .45, 1),
        ):
            top, half_width, depth = arc_geometry(progress * scale)
            cr.save()
            cr.translate(0, top)
            cr.scale(half_width, depth)
            cr.arc(0, 0, 1, 0, math.pi)
            cr.restore()
            if scale == 1:
                cr.set_source_rgba(*self.colors["slate"], .96 * progress)
                cr.fill_preserve()
            cr.set_source_rgba(*self.colors[color], opacity * progress)
            cr.set_line_width(line_width)
            cr.stroke()

    def draw_medallion(self, _, cr):
        progress = self.open_progress
        cr.translate(AVATAR_RADIUS, AVATAR_RADIUS)
        cr.scale(MEDALLION_SCALE, MEDALLION_SCALE)
        rim_width = .75 / MEDALLION_SCALE
        cr.arc(0, 0, (AVATAR_RADIUS - .75 / 2) / MEDALLION_SCALE, 0, math.tau)
        cr.set_source_rgb(*self.colors["obsidian"])
        cr.fill_preserve()
        cr.set_source_rgb(*self.colors["copper"])
        cr.set_line_width(rim_width)
        cr.stroke()

        cr.arc(0, 0, 27.5 + 1.15 * progress, 0, math.tau)
        cr.set_source_rgba(*self.colors["jade"], .65 * progress)
        cr.set_line_width(.8)
        cr.stroke()

        swing = math.sin(GLib.get_monotonic_time() * math.tau / 7000000) if self.frame is not None else 0
        cr.set_source_rgb(*self.colors["gold"])
        cr.arc(0, 0, 30 + progress, 0, math.tau)
        cr.stroke()
        cr.arc(0, 0, 25 + 1.2 * progress, 0, math.tau)
        cr.stroke()

        cr.save()
        cr.rotate(swing * .26)
        for _ in range(24):
            cr.move_to(-1.8, -31.8)
            cr.line_to(0, -34.8)
            cr.line_to(1.8, -31.8)
            cr.close_path()
            cr.rotate(math.tau / 24)
        cr.stroke()
        cr.restore()

        cr.save()
        cr.rotate(-swing * .21)
        for i in range(36):
            cr.new_sub_path()
            cr.arc(0, -23 - progress, 1.1 if i % 9 == 0 else .65, 0, math.tau)
            cr.rotate(math.tau / 36)
        cr.fill()
        cr.restore()

        cr.arc(0, 0, 21, 0, math.tau)
        cr.clip()
        cr.push_group()
        cr.save()
        portrait_scale = PORTRAIT_SIZE / self.portrait_resolution
        cr.scale(portrait_scale, portrait_scale)
        Gdk.cairo_set_source_pixbuf(cr, self.pix, -self.pix.get_width() / 2, -self.pix.get_height() / 2)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_ATOP)
        cr.set_source_rgba(*self.colors["jade"], 1 if self.avatar in TINTED_AVATARS else .24)
        cr.paint()
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.paint()

    def launch(self, name):
        if self.opened:
            self.toggle()
        if name in ("Popol Nah", "The Council"):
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
    style = Path(__file__).with_name("ribbon.css").resolve()
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if runtime_dir:
        display = Path(os.environ.get("WAYLAND_DISPLAY", "wayland-0")).name
        palette = Path(runtime_dir) / f"kawiilwm-wallpaper-{display}.css"
        style_import = f'@import url("{style.as_uri()}");\n'.encode()

        def apply_wallpaper_palette(*_):
            try:
                colors = palette.read_bytes()
                css.load_from_data(style_import + colors)
            except (OSError, GLib.Error):
                css.load_from_path(str(style))

        try:
            app.palette_monitor = Gio.File.new_for_path(str(palette)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES)
            app.palette_monitor.connect("changed", apply_wallpaper_palette)
        except GLib.Error as exc:
            print(f"Ribbon palette monitor: {exc}", flush=True)
        apply_wallpaper_palette()
    else:
        css.load_from_path(str(style))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    app.desktop = Desktop(app)


if __name__ == "__main__":
    app = Gtk.Application(application_id="org.chaacux.Ribbon", flags=Gio.ApplicationFlags.FLAGS_NONE)
    app.connect("activate", activate)
    raise SystemExit(app.run())
