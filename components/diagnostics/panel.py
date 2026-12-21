"""Waybar custom-module service and single GTK Diagnostics dropdown."""

from concurrent.futures import ThreadPoolExecutor
import math
import sys
import time

import gi

gi.require_foreign("cairo")

from dropdown import DIAGNOSTICS_CENTER_FROM_RIGHT, Dropdown, GLib, Gtk
from metrics import History, INTERVAL, Sampler, WINDOW

METRICS = (("cpu", "CPU"), ("gpu", "GPU"), ("ram", "RAM"))


class Diagnostics(Dropdown):
    def __init__(self):
        super().__init__("diagnostics", "Diagnostics", DIAGNOSTICS_CENTER_FROM_RIGHT)
        self.history = History()
        self.sampler = Sampler()
        self.worker = None
        self.pending = None
        self.values = {}
        self.graphs = {}
        self.timer = 0

    def start(self):
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.tick()
        self.timer = GLib.timeout_add_seconds(INTERVAL, self.tick)

    def do_shutdown(self):
        if self.timer:
            GLib.source_remove(self.timer)
        if self.worker is not None:
            self.worker.shutdown()
        super().do_shutdown()

    def tick(self):
        now = time.monotonic()
        self.history.expire(now)
        self.refresh()
        if self.pending is None:
            self.pending = self.worker.submit(self.sampler.sample, now)
            self.pending.add_done_callback(lambda result: GLib.idle_add(self.receive, result))
        return GLib.SOURCE_CONTINUE

    def receive(self, result):
        self.pending = None
        self.history.append(result.result())
        self.refresh()
        return GLib.SOURCE_REMOVE

    def on_open(self):
        self.refresh()

    def build_content(self):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        content.set_size_request(346, -1)
        for metric, title in METRICS:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row.pack_start(Gtk.Label(label=title), False, False, 0)
            value = Gtk.Label(label="Unavailable")
            value.get_accessible().set_name(f"{title} utilization")
            row.pack_end(value, False, False, 0)
            content.pack_start(row, False, False, 0)
            self.values[metric] = value
            graph = Gtk.DrawingArea()
            graph.set_name("diagnostics-graph")
            graph.set_size_request(-1, 42)
            graph.get_accessible().set_name(f"{title} utilization over the last 20 minutes")
            graph.connect("draw", self.draw_graph, metric)
            content.pack_start(graph, False, False, 0)
            self.graphs[metric] = graph
        axis = Gtk.Box(homogeneous=True)
        for text, align in (("−20 min", 0), ("−10 min", 0.5), ("Now", 1)):
            axis.pack_start(Gtk.Label(label=text, xalign=align), True, True, 0)
        content.pack_start(axis, False, False, 0)
        return content

    def refresh(self):
        if not self.values:
            return
        current = self.history.samples[-1] if self.history.samples else None
        if current and time.monotonic() - current.timestamp > 1.5 * INTERVAL:
            current = None
        for metric, _ in METRICS:
            value = getattr(current, metric) if current else None
            self.values[metric].set_text("Unavailable" if value is None else f"{value:.0f}%")
            self.graphs[metric].queue_draw()

    def draw_graph(self, widget, context, metric):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        style = widget.get_style_context()
        Gtk.render_background(style, context, 0, 0, width, height)
        color = style.get_color(widget.get_state_flags())
        context.set_source_rgba(color.red, color.green, color.blue, 0.25)
        context.set_line_width(1)
        for x in (0.5, width / 2, width - 0.5):
            context.move_to(x, 0)
            context.line_to(x, height)
        context.stroke()

        now = time.monotonic()
        context.set_source_rgba(color.red, color.green, color.blue, color.alpha)
        context.set_line_width(1.5)
        for segment in self.history.segments(metric, now):
            for index, (timestamp, value) in enumerate(segment):
                x = 1 + (width - 2) * (timestamp - now + WINDOW) / WINDOW
                y = 1 + (height - 2) * (1 - value / 100)
                if len(segment) == 1:
                    context.arc(x, y, 1.25, 0, 2 * math.pi)
                    context.fill()
                elif index == 0:
                    context.move_to(x, y)
                else:
                    context.line_to(x, y)
            context.stroke()
        return False


if __name__ == "__main__":
    raise SystemExit(Diagnostics().run(sys.argv))
