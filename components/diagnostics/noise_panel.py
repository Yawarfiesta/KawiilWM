"""Waybar noise dropdown. Capture runs only while the panel is visible."""

import sys
import time

from dropdown import DIAGNOSTICS_CENTER_FROM_RIGHT, STATUS_TAB_WIDTH, Dropdown, Gio, GLib, Gtk
from noise import FLOOR, RATE, WINDOW_BYTES, Meter, dbfs, display_level, microphone_name

CAPTURE_TIMEOUT = 3
SUBPROCESS_FLAGS = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE


class Noise(Dropdown):
    def __init__(self):
        super().__init__("noise", "Noise", DIAGNOSTICS_CENTER_FROM_RIGHT + STATUS_TAB_WIDTH)
        self.capture = None
        self.request = None
        self.watchdog = 0
        self.meter = None

    def build_content(self):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.get_style_context().add_class("noise-panel")
        content.set_size_request(300, -1)
        header = Gtk.Box()
        title = Gtk.Label(label="Room noise")
        title.get_style_context().add_class("noise-title")
        header.pack_start(title, False, False, 0)
        self.current = Gtk.Label(label="—")
        self.current.set_width_chars(12)
        self.current.set_xalign(1)
        self.current.get_accessible().set_name("Current relative noise level")
        self.current.get_style_context().add_class("noise-reading")
        header.pack_end(self.current, False, False, 0)
        content.add(header)

        self.level = Gtk.LevelBar()
        self.level.get_accessible().set_name("Noise level from minus 90 to zero dBFS")
        content.add(self.level)
        scale = Gtk.Box()
        scale.get_style_context().add_class("noise-note")
        scale.pack_start(Gtk.Label(label=f"{FLOOR}"), False, False, 0)
        scale.pack_end(Gtk.Label(label="0 dBFS"), False, False, 0)
        content.add(scale)

        self.average = self.detail(content, "10 s average")
        self.maximum = self.detail(content, "Max since opening")
        self.status = Gtk.Label(xalign=0, wrap=True, width_chars=1, max_width_chars=26)
        content.add(self.status)
        note = Gtk.Label(label="Relative only · microphone on while open", xalign=0)
        note.get_style_context().add_class("noise-note")
        note.set_tooltip_text("dBFS is relative to digital full scale, not a calibrated sound pressure level.")
        content.add(note)
        return content

    @staticmethod
    def detail(content, title):
        row = Gtk.Box()
        row.pack_start(Gtk.Label(label=title), False, False, 0)
        value = Gtk.Label(label="—")
        value.get_accessible().set_name(title)
        row.pack_end(value, False, False, 0)
        content.add(row)
        return value

    def on_open(self):
        self.render_status("Finding the default microphone…")
        self.meter = Meter()
        self.request = Gio.Cancellable()
        self.last_reading = time.monotonic()
        try:
            self.capture = Gio.Subprocess.new(["pactl", "get-default-source"], SUBPROCESS_FLAGS)
        except GLib.Error:
            self.fail("Audio tools unavailable · install pactl and parec")
            return
        self.watchdog = GLib.timeout_add_seconds(1, self.check_capture)
        self.capture.communicate_utf8_async(None, self.request, self.source_ready, self.request)

    def source_ready(self, process, result, request):
        try:
            _, source, _ = process.communicate_utf8_finish(result)
        except GLib.Error:
            source = ""
        if request != self.request:
            return
        self.capture = None
        if not source or not process.get_successful():
            self.fail("Audio server unavailable")
            return
        name = microphone_name(source)
        if name is None:
            self.fail("No default microphone · check audio settings")
            return
        try:
            self.capture = Gio.Subprocess.new([
                "parec", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1",
                "--latency-msec=100", "--client-name=Waybar Noise",
                "--property=node.dont-reconnect=true", f"--device={name}",
            ], SUBPROCESS_FLAGS)
        except GLib.Error:
            self.fail("Microphone unavailable · check that parec is installed")
            return
        self.last_reading = time.monotonic()
        self.status.set_text("Waiting for microphone signal…")
        self.read(self.capture.get_stdout_pipe(), request)

    def read(self, stream, request):
        stream.read_bytes_async(WINDOW_BYTES, GLib.PRIORITY_DEFAULT, request,
                                self.samples_ready, request)

    def samples_ready(self, stream, result, request):
        try:
            data = stream.read_bytes_finish(result).get_data()
        except GLib.Error:
            data = b""
        if request != self.request:
            return
        if not data:
            self.fail("Microphone disconnected or could not be opened")
            return
        if self.meter.feed(data):
            self.last_reading = time.monotonic()
            self.refresh()
        self.read(stream, request)

    def check_capture(self):
        if time.monotonic() - self.last_reading >= CAPTURE_TIMEOUT:
            self.watchdog = 0
            self.fail("No audio received · check the microphone")
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def refresh(self):
        current = self.meter.current
        self.current.set_text(display_level(current))
        self.average.set_text(display_level(self.meter.average))
        self.maximum.set_text(display_level(self.meter.maximum))
        self.level.set_value(max(0, min(1, (dbfs(current) - FLOOR) / -FLOOR)))
        self.status.set_text("Live · default microphone" if current else "No signal · check mic mute")

    def render_status(self, message):
        self.current.set_text("—")
        self.average.set_text("—")
        self.maximum.set_text("—")
        self.level.set_value(0)
        self.status.set_text(message)

    def fail(self, message):
        self.on_close()
        self.render_status(message)

    def on_close(self):
        if self.watchdog:
            GLib.source_remove(self.watchdog)
            self.watchdog = 0
        if self.request is not None:
            self.request.cancel()
            self.request = None
        if self.capture is not None:
            self.capture.force_exit()
            self.capture = None
        self.meter = None

    def do_shutdown(self):
        self.on_close()
        super().do_shutdown()


if __name__ == "__main__":
    raise SystemExit(Noise().run(sys.argv))
