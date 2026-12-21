"""Open a single Tzolk’in day-sign inset from the Waybar indicator."""

from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_foreign("cairo")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Pango

from annotations import CONTEMPORARY_SOURCE, HISTORICAL_SOURCE, annotation_for
from tzolkin import GMT_CORRELATION, calculate, oslo_today
from waybar import GLYPHS, glyph_entry, glyph_preview

GLYPH_SIZE = 120
BAR_CLEARANCE = 6
EDGE_GAP = 12


def glyph_widget(entry, name):
    source = (GLYPHS / entry.get("svg", "")).resolve()
    fallback = glyph_preview(name, GLYPHS)
    area = Gtk.DrawingArea()
    area.set_name("tzolkin-glyph")
    area.set_size_request(GLYPH_SIZE, GLYPH_SIZE)
    area.set_halign(Gtk.Align.CENTER)
    area.get_accessible().set_name(f"{name} day sign")
    surfaces = {}

    def draw(widget, context):
        scale = widget.get_scale_factor()
        if scale not in surfaces:
            surfaces[scale] = load_glyph(source, fallback, scale)
        pixbuf, surface = surfaces[scale]
        if surface is None:
            return False
        x = (widget.get_allocated_width() - pixbuf.get_width() / scale) / 2
        y = (widget.get_allocated_height() - pixbuf.get_height() / scale) / 2
        color = widget.get_style_context().get_color(widget.get_state_flags())
        Gdk.cairo_set_source_rgba(context, color)
        context.mask_surface(surface, x, y)
        return False

    # Check at logical scale before adding the drawing area, so a missing or
    # unreadable asset gets an explicit text fallback.
    surfaces[1] = load_glyph(source, fallback, 1)
    if surfaces[1][1] is None:
        return Gtk.Label(label="Day-sign image unavailable")
    area.connect("draw", draw)
    return area


def load_glyph(source, fallback, scale):
    size = GLYPH_SIZE * scale
    for path in (source, fallback):
        if path is not None and path.is_relative_to(GLYPHS) and path.is_file():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, True)
                return pixbuf, Gdk.cairo_surface_create_from_pixbuf(pixbuf, scale, None)
            except GLib.Error:
                continue
    return None, None


def place_below_bar(window):
    if not GtkLayerShell.is_supported():
        return
    GtkLayerShell.init_for_window(window)
    GtkLayerShell.set_namespace(window, "chaacux-tzolkin")
    GtkLayerShell.set_layer(window, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_anchor(window, GtkLayerShell.Edge.TOP, True)
    GtkLayerShell.set_anchor(window, GtkLayerShell.Edge.RIGHT, True)
    GtkLayerShell.set_exclusive_zone(window, 0)
    GtkLayerShell.set_margin(window, GtkLayerShell.Edge.TOP, BAR_CLEARANCE)
    GtkLayerShell.set_margin(window, GtkLayerShell.Edge.RIGHT, EDGE_GAP)
    GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.ON_DEMAND)


def annotation_widget(annotation):
    notes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    notes.set_name("tzolkin-notes")
    for title, body, url in (
        ("Historical day sign · John Montgomery", annotation.historical, HISTORICAL_SOURCE),
        (f"K’iche’ Chol Q’ij · {annotation.kiche_name}", annotation.contemporary, CONTEMPORARY_SOURCE),
        ("Modern ChaacUX invitation", annotation.invitation, None),
    ):
        if url:
            heading = Gtk.LinkButton.new_with_label(url, title)
            heading.set_relief(Gtk.ReliefStyle.NONE)
        else:
            heading = Gtk.Label(label=title, xalign=0)
            heading.set_name("tzolkin-note-heading")
        heading.set_halign(Gtk.Align.START)
        notes.add(heading)
        label = Gtk.Label(label=body, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR)
        label.set_max_width_chars(42)
        notes.add(label)
    return notes


def activate(app):
    windows = app.get_windows()
    if windows:
        windows[0].present()
        return

    day = oslo_today()
    number, name = calculate(day)
    entry = glyph_entry(name, GLYPHS)

    window = Gtk.ApplicationWindow(application=app, title="Tzolk’in")
    window.set_name("tzolkin-popup")
    window.set_decorated(False)
    window.set_resizable(False)
    place_below_bar(window)
    window.connect("key-press-event", close_on_escape)
    css = Gtk.CssProvider()
    css.load_from_path(str(Path(__file__).with_name("popup.css")))
    Gtk.StyleContext.add_provider_for_screen(
        window.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    content.set_name("tzolkin-panel")
    window.add(content)
    content.pack_start(glyph_widget(entry, name), False, False, 0)

    heading = Gtk.Label(label=f"{number} {name}")
    heading.set_name("tzolkin-heading")
    content.pack_start(heading, False, False, 0)
    details = Gtk.Label(
        label=f"{day.isoformat()} · Europe/Oslo\nYucatec Mayan (Smithsonian NMAI)\n"
              f"GMT correlation {GMT_CORRELATION}",
        justify=Gtk.Justification.CENTER,
    )
    content.pack_start(details, False, False, 0)

    annotation = annotation_for(day)
    if annotation:
        content.pack_start(annotation_widget(annotation), False, False, 0)

    if entry:
        credit = Gtk.Label(label="Bluebalam, after CJLL Wright · copper recolor")
        content.pack_start(credit, False, False, 0)
        links = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        for uri, label in (
            (entry.get("commons_page"), "Glyph source"),
            (entry.get("svg_license_url"), entry.get("svg_license")),
        ):
            if uri and label:
                links.add(Gtk.LinkButton.new_with_label(uri, label))
        content.pack_start(links, False, False, 0)

    close = Gtk.Button(label="Close", halign=Gtk.Align.CENTER)
    close.connect("clicked", lambda button: window.close())
    content.pack_start(close, False, False, 0)
    window.show_all()
    close.grab_focus()
    window.present()


def close_on_escape(window, event):
    if event.keyval == Gdk.KEY_Escape:
        window.close()
        return True
    return False


if __name__ == "__main__":
    app = Gtk.Application(application_id="org.chaacux.Tzolkin")
    app.connect("activate", activate)
    raise SystemExit(app.run())
