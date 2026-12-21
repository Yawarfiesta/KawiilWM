"""Turn BlueZ's read-only object properties into a paired-device list."""

from dataclasses import dataclass

ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
BATTERY = "org.bluez.Battery1"
PROPERTIES = {
    ADAPTER: ("Powered",),
    DEVICE: ("Paired", "Connected", "Alias", "Name"),
    BATTERY: ("Percentage",),
}


@dataclass(frozen=True)
class Device:
    name: str
    connected: bool
    battery: int | None

    @property
    def status(self) -> str:
        connection = "Connected" if self.connected else "Disconnected"
        if self.battery is None:
            return connection
        return f"{connection} · {self.battery}%"


def paired_devices(objects) -> tuple[str, list[Device]]:
    devices = []
    adapters = []
    for interfaces in objects:
        if ADAPTER in interfaces:
            adapters.append(interfaces[ADAPTER].get("Powered"))
        properties = interfaces.get(DEVICE, {})
        if properties.get("Paired") is not True:
            continue
        battery = interfaces.get(BATTERY, {}).get("Percentage")
        # Battery1 is optional and BlueZ reports a percentage from 0 to 100.
        if type(battery) is not int or not 0 <= battery <= 100:
            battery = None
        name = next(
            (value.strip() for key in ("Alias", "Name")
             if isinstance(value := properties.get(key), str) and value.strip()),
            "Unnamed device",
        )
        devices.append(Device(name, properties.get("Connected") is True, battery))
    devices.sort(key=lambda device: (not device.connected, device.name.casefold(), device.name))
    if not adapters:
        return "No Bluetooth adapter", devices
    if all(powered is False for powered in adapters):
        return "Bluetooth is off", devices
    return ("Paired devices" if devices else "No paired devices"), devices
