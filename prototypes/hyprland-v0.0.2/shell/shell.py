"""ChaacUX shell for Hyprland: voxel wallpaper, top bar, medallion, ribbon footer.

One GTK 3 process draws four layer-shell surfaces on the focused monitor and
follows Hyprland through shell/state.py. Distro details (kernel pill, seat,
services) come from the platform layer that run-nested.sh sources.
"""

from __future__ import annotations

import getpass
import math
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import state  # noqa: E402

HERE = Path(__file__).parent
ROOT = HERE.parent
WALLPAPERS = {1: "01-software-serpent.jpg", 2: "02-llms-jade-skull.jpg", 3: "03-research-flint.jpg"}
OBSIDIAN = (0x11 / 255, 0x16 / 255, 0x19 / 255)
KEYS = (("Alt+H/L", "Pan"), ("Alt+J/K", "Plane"), ("Alt+R", "Width"), ("Alt+D", "Fuzzel"), ("Alt+A", "Council"))

CSS = b"""
.chaacux-bar { background-color: rgba(17,22,25,0.92); color: #E5DDC9; border: 1px solid #243238;
               border-radius: 6px; padding: 6px 10px; }
.brand { font-weight: bold; color: #E5DDC9; margin-right: 10px; }
.tab { background: none; border: 1px solid transparent; color: #E5DDC9; padding: 2px 10px; box-shadow: none; }
.tab-active { background-color: #4FAE91; color: #111619; border-color: #4FAE91; }
.pill { border: 1px solid #243238; border-radius: 4px; padding: 2px 8px; margin-left: 6px; }
.medallion-user { color: #E5DDC9; font-weight: bold; }
.medallion-plane { color: #4FAE91; letter-spacing: 2px; }
.zone { border: 1px solid #243238; padding: 1px 8px; margin-left: 4px; }
.zone-active { background-color: #4FAE91; color: #111619; }
.hint-key { font-weight: bold; margin-left: 14px; }
.dim { color: #C48B59; }
"""


def layer(window, layer_kind, anchors, margins=None, exclusive=False, namespace="chaacux"):
    GtkLayerShell.init_for_window(window)
    GtkLayerShell.set_namespace(window, namespace)
    GtkLayerShell.set_layer(window, layer_kind)
    for edge in anchors:
        GtkLayerShell.set_anchor(window, edge, True)
    for edge, px in (margins or {}).items():
        GtkLayerShell.set_margin(window, edge, px)
    if exclusive:
        GtkLayerShell.auto_exclusive_zone_enable(window)


def dispatch_workspace(ws: int):
    # Hyprland's Lua-era dispatch syntax, as in the upstream example config.
    subprocess.Popen(["hyprctl", "dispatch", f"hl.dsp.focus({{ workspace = {ws} }})"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Wallpaper(Gtk.Window):
    def __init__(self):
        super().__init__()
        E = GtkLayerShell.Edge
        layer(self, GtkLayerShell.Layer.BACKGROUND, (E.TOP, E.BOTTOM, E.LEFT, E.RIGHT),
              namespace="chaacux-wallpaper")
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.source = None
        self.scaled = None
        area = Gtk.DrawingArea()
        area.connect("draw", self.draw)
        self.add(area)
        self.area = area

    def show_plane(self, ws: int):
        name = WALLPAPERS.get(ws)
        path = ROOT / "wallpapers" / name if name else None
        self.source = GdkPixbuf.Pixbuf.new_from_file(str(path)) if path and path.exists() else None
        self.scaled = None
        self.area.queue_draw()

    def draw(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        cr.set_source_rgb(*OBSIDIAN)
        cr.paint()
        if self.source is None:
            return False
        if self.scaled is None or self.scaled[0] != (w, h):
            sw, sh = self.source.get_width(), self.source.get_height()
            scale = max(w / sw, h / sh)  # cover the output, crop the overflow
            pix = self.source.scale_simple(max(1, int(sw * scale)), max(1, int(sh * scale)),
                                           GdkPixbuf.InterpType.BILINEAR)
            self.scaled = ((w, h), pix)
        pix = self.scaled[1]
        Gdk.cairo_set_source_pixbuf(cr, pix, (w - pix.get_width()) / 2, (h - pix.get_height()) / 2)
        cr.paint()
        return False


class TopBar(Gtk.Window):
    def __init__(self):
        super().__init__()
        E = GtkLayerShell.Edge
        layer(self, GtkLayerShell.Layer.TOP, (E.TOP, E.LEFT, E.RIGHT),
              {E.TOP: 10, E.LEFT: 12, E.RIGHT: 12}, exclusive=True, namespace="chaacux-topbar")
        row = Gtk.Box(spacing=4)
        row.get_style_context().add_class("chaacux-bar")
        brand = Gtk.Label(label="ChaacUX")
        brand.get_style_context().add_class("brand")
        row.pack_start(brand, False, False, 0)
        self.tabs = {}
        for ws, (name, _realm) in state.PLANES.items():
            tab = Gtk.Button(label=name)
            tab.get_style_context().add_class("tab")
            tab.connect("clicked", lambda _b, ws=ws: dispatch_workspace(ws))
            row.pack_start(tab, False, False, 0)
            self.tabs[ws] = tab
        self.pills = Gtk.Box()
        row.pack_end(self.pills, False, False, 0)
        self.add(row)
        self.refresh_pills()
        GLib.timeout_add_seconds(30, self.refresh_pills)

    def show_plane(self, ws: int):
        for n, tab in self.tabs.items():
            ctx = tab.get_style_context()
            (ctx.add_class if n == ws else ctx.remove_class)("tab-active")

    def refresh_pills(self):
        for child in self.pills.get_children():
            self.pills.remove(child)
        for text in state.status_pills():
            pill = Gtk.Label(label=text)
            pill.get_style_context().add_class("pill")
            self.pills.pack_start(pill, False, False, 0)
        self.pills.show_all()
        return GLib.SOURCE_CONTINUE


class Medallion(Gtk.Window):
    SIZE = 104

    def __init__(self):
        super().__init__()
        E = GtkLayerShell.Edge
        layer(self, GtkLayerShell.Layer.TOP, (E.TOP,), {E.TOP: 0}, namespace="chaacux-medallion")
        GtkLayerShell.set_exclusive_zone(self, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        path = HERE / "medallion-chaac.jpg"
        self.pix = (GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), self.SIZE, self.SIZE, True)
                    if path.exists() else None)
        disc = Gtk.DrawingArea()
        disc.set_size_request(self.SIZE + 8, self.SIZE + 8)
        disc.connect("draw", self.draw_disc)
        box.pack_start(disc, False, False, 0)
        user = Gtk.Label(label=f"{getpass.getuser()}@{socket.gethostname().split('.')[0]}")
        user.get_style_context().add_class("medallion-user")
        box.pack_start(user, False, False, 0)
        self.plane = Gtk.Label()
        self.plane.get_style_context().add_class("medallion-plane")
        box.pack_start(self.plane, False, False, 0)
        self.add(box)

    def draw_disc(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        cx, cy, r = w / 2, h / 2, self.SIZE / 2
        cr.arc(cx, cy, r + 3, 0, 2 * math.pi)
        cr.set_source_rgb(*OBSIDIAN)
        cr.fill_preserve()
        cr.set_source_rgb(0x4F / 255, 0xAE / 255, 0x91 / 255)
        cr.set_line_width(2)
        cr.stroke()
        if self.pix is not None:
            cr.save()
            cr.arc(cx, cy, r, 0, 2 * math.pi)
            cr.clip()
            Gdk.cairo_set_source_pixbuf(cr, self.pix, cx - self.pix.get_width() / 2,
                                        cy - self.pix.get_height() / 2)
            cr.paint()
            cr.restore()
        return False

    def show_plane(self, ws: int):
        name, realm = state.PLANES.get(ws, (f"{ws:02d}", ""))
        self.plane.set_text(f"PLANE {name.split()[0]} · {realm}".rstrip(" ·"))


class Footer(Gtk.Window):
    def __init__(self):
        super().__init__()
        E = GtkLayerShell.Edge
        layer(self, GtkLayerShell.Layer.TOP, (E.BOTTOM, E.LEFT, E.RIGHT),
              {E.BOTTOM: 10, E.LEFT: 12, E.RIGHT: 12}, exclusive=True, namespace="chaacux-footer")
        row = Gtk.Box()
        row.get_style_context().add_class("chaacux-bar")
        label = Gtk.Label(label="RIBBON:")
        label.get_style_context().add_class("dim")
        row.pack_start(label, False, False, 0)
        self.zones = {}
        for zone in ("LEFT", "CENTER", "RIGHT"):
            chip = Gtk.Label(label=zone)
            chip.get_style_context().add_class("zone")
            row.pack_start(chip, False, False, 0)
            self.zones[zone] = chip
        self.col = Gtk.Label()
        self.col.get_style_context().add_class("dim")
        self.col.set_margin_start(12)
        row.pack_start(self.col, False, False, 0)
        hints = Gtk.Box()
        for key, what in KEYS:
            k = Gtk.Label(label=key)
            k.get_style_context().add_class("hint-key")
            hints.pack_start(k, False, False, 0)
            hints.pack_start(Gtk.Label(label=" " + what), False, False, 0)
        row.pack_end(hints, False, False, 0)
        self.add(row)

    def show_ribbon(self, ribbon: state.Ribbon):
        for zone, chip in self.zones.items():
            ctx = chip.get_style_context()
            (ctx.add_class if zone == ribbon.zone else ctx.remove_class)("zone-active")
        self.col.set_text(f"COL {ribbon.column} of {ribbon.columns}" if ribbon.column else "")


class Shell(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="land.chaacux.Shell")
        self.surfaces = None
        self.last_ws = None

    def do_activate(self):
        if self.surfaces is not None:
            return
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.wallpaper, self.top, self.medallion, self.footer = Wallpaper(), TopBar(), Medallion(), Footer()
        self.surfaces = (self.wallpaper, self.top, self.medallion, self.footer)
        for window in self.surfaces:
            self.add_window(window)
            window.show_all()
        threading.Thread(target=state.watch, args=(lambda s: GLib.idle_add(self.apply, s),),
                         daemon=True).start()

    def apply(self, snap: state.Snapshot):
        if snap.workspace != self.last_ws:
            self.last_ws = snap.workspace
            self.wallpaper.show_plane(snap.workspace)
            self.top.show_plane(snap.workspace)
            self.medallion.show_plane(snap.workspace)
        self.footer.show_ribbon(snap.ribbon)
        return GLib.SOURCE_REMOVE


if __name__ == "__main__":
    os.environ.setdefault("GDK_BACKEND", "wayland")
    raise SystemExit(Shell().run(sys.argv))
