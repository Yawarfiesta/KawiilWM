import unittest

from bluetooth import ADAPTER, BATTERY, DEVICE, Device, paired_devices


class BluetoothTests(unittest.TestCase):
    def test_only_paired_devices_with_connected_first_and_optional_battery(self):
        objects = [
            {ADAPTER: {"Powered": True}},
            {DEVICE: {"Alias": "A speaker", "Paired": True, "Connected": False}},
            {DEVICE: {"Alias": "Unpaired", "Paired": False, "Connected": True}},
            {DEVICE: {"Alias": "z Headset", "Paired": True, "Connected": True},
             BATTERY: {"Percentage": 67}},
            {DEVICE: {"Alias": "B Mouse", "Paired": True, "Connected": True},
             BATTERY: {"Percentage": 0}},
        ]
        state, devices = paired_devices(objects)
        self.assertEqual(state, "Paired devices")
        self.assertEqual(devices, [
            Device("B Mouse", True, 0), Device("z Headset", True, 67),
            Device("A speaker", False, None),
        ])
        self.assertEqual([device.status for device in devices],
                         ["Connected · 0%", "Connected · 67%", "Disconnected"])

    def test_alias_falls_back_and_invalid_battery_is_omitted(self):
        objects = [{ADAPTER: {"Powered": True}}]
        for value in (-1, 101, "40", True, None):
            objects.append({
                DEVICE: {"Alias": " ", "Name": " Keyboard ", "Paired": True},
                BATTERY: {"Percentage": value},
            })
        self.assertEqual(paired_devices(objects)[1], [Device("Keyboard", False, None)] * 5)

    def test_missing_alias_does_not_expose_device_address(self):
        properties = {"Paired": True, "Address": "00:11:22:33:44:55"}
        self.assertEqual(paired_devices([{DEVICE: properties}])[1],
                         [Device("Unnamed device", False, None)])

    def test_adapter_and_empty_states(self):
        self.assertEqual(paired_devices([]), ("No Bluetooth adapter", []))
        self.assertEqual(paired_devices([{ADAPTER: {"Powered": False}}]),
                         ("Bluetooth is off", []))
        self.assertEqual(paired_devices([{ADAPTER: {"Powered": False}},
                                         {ADAPTER: {"Powered": True}}]),
                         ("No paired devices", []))

    def test_powered_off_still_lists_saved_devices(self):
        self.assertEqual(paired_devices([
            {ADAPTER: {"Powered": False}},
            {DEVICE: {"Alias": "Speaker", "Paired": True, "Connected": False}},
        ]), ("Bluetooth is off", [Device("Speaker", False, None)]))
