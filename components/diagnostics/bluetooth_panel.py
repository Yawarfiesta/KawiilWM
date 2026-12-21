"""Preview Bluetooth state without sending any BlueZ control commands."""

import sys

from bluetooth import PROPERTIES, paired_devices
from dropdown import BLUETOOTH_CENTER_FROM_RIGHT, Dropdown, Gio, GLib, Gtk
from gi.repository import Pango


class Bluetooth(Dropdown):
    def __init__(self):
        super().__init__("bluetooth", "Bluetooth", BLUETOOTH_CENTER_FROM_RIGHT)
        self.request = None
        self.manager = None
        self.watches = []
        self.rendered = None

    def build_content(self):
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        content.set_size_request(330, -1)
        self.heading = Gtk.Label(xalign=0, label="Reading Bluetooth devices…")
        content.add(self.heading)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_propagate_natural_height(True)
        self.scroll.set_max_content_height(240)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.scroll.add(self.rows)
        content.add(self.scroll)
        return content

    def on_open(self):
        self.render("Reading Bluetooth devices…", [])
        self.request = Gio.Cancellable()
        Gio.DBusObjectManagerClient.new_for_bus(
            Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START,
            "org.bluez", "/", None, None, self.request, self.manager_ready, self.request,
        )

    def on_close(self):
        if self.request is not None:
            self.request.cancel()
            self.request = None
        if self.manager is not None:
            for watch in self.watches:
                self.manager.disconnect(watch)
            self.watches.clear()
            self.manager = None

    def do_shutdown(self):
        self.on_close()
        super().do_shutdown()

    def manager_ready(self, _source, result, request):
        try:
            manager = Gio.DBusObjectManagerClient.new_for_bus_finish(result)
        except GLib.Error:
            if request == self.request:
                self.render("Bluetooth unavailable", [])
            return
        if request != self.request:
            return
        self.manager = manager
        self.watches = [
            manager.connect(name, self.refresh) for name in (
                "notify::name-owner", "object-added", "object-removed",
                "interface-added", "interface-removed", "interface-proxy-properties-changed",
            )
        ]
        self.refresh()

    def refresh(self, *_):
        if not self.manager.get_name_owner():
            self.render("Bluetooth unavailable", [])
            return
        objects = []
        for obj in self.manager.get_objects():
            interfaces = {}
            for name, properties in PROPERTIES.items():
                proxy = obj.get_interface(name)
                if proxy is not None:
                    interfaces[name] = {
                        key: value.unpack() for key in properties
                        if (value := proxy.get_cached_property(key)) is not None
                    }
            objects.append(interfaces)
        self.render(*paired_devices(objects))

    def render(self, heading, devices):
        state = heading, devices
        if state == self.rendered:
            self.scroll.set_visible(bool(devices))
            return
        self.rendered = state
        self.heading.set_text(heading)
        for child in self.rows.get_children():
            child.destroy()
        for device in devices:
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            row.get_style_context().add_class("bluetooth-device")
            name = Gtk.Label(label=device.name, xalign=0, max_width_chars=26,
                             ellipsize=Pango.EllipsizeMode.END, single_line_mode=True)
            row.add(name)
            status = Gtk.Label(label=device.status, xalign=0)
            if device.connected:
                status.get_style_context().add_class("bluetooth-connected")
            row.add(status)
            self.rows.add(row)
        self.scroll.set_visible(bool(devices))
        self.rows.show_all()


if __name__ == "__main__":
    raise SystemExit(Bluetooth().run(sys.argv))
