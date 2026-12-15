import unittest

import state


def client(addr, x, ws=1, floating=False, title=""):
    return {"address": addr, "at": [x, 40], "workspace": {"id": ws}, "floating": floating, "title": title}


class StateTests(unittest.TestCase):
    clients = [client("a", 0), client("b", 960), client("c", 960), client("d", 1920),
               client("f", 300, floating=True), client("o", 0, ws=2)]

    def test_columns_are_distinct_x_positions(self):
        self.assertEqual(state.column_of(self.clients, 1, "b"), (2, 3))
        self.assertEqual(state.column_of(self.clients, 1, "c"), (2, 3))
        self.assertEqual(state.column_of(self.clients, 1, "d"), (3, 3))

    def test_floating_and_missing_have_no_column(self):
        self.assertEqual(state.column_of(self.clients, 1, "f"), (0, 3))
        self.assertEqual(state.column_of(self.clients, 1, "zz"), (0, 3))

    def test_zone_thirds(self):
        self.assertEqual([state.Ribbon(c, 3).zone for c in (1, 2, 3)], ["LEFT", "CENTER", "RIGHT"])
        self.assertEqual(state.Ribbon(1, 1).zone, "LEFT")
        self.assertEqual(state.Ribbon(0, 0).zone, "")

    def test_snapshot_plane(self):
        snap = state.snapshot_from({"id": 2}, {"address": "o", "title": "t"}, self.clients)
        self.assertEqual(snap.plane, ("02 LLMs", "MAIZE (GROWTH)"))
        self.assertEqual((snap.ribbon.column, snap.ribbon.columns, snap.ribbon.title), (1, 1, "t"))

    def test_snapshot_without_window(self):
        snap = state.snapshot_from({"id": 3}, {}, self.clients)
        self.assertEqual(snap.ribbon.zone, "")

    def test_status_pills_from_platform_env(self):
        pills = state.status_pills({"CHAACUX_DISTRO": "void", "CHAACUX_SEAT": "seatd",
                                    "CHAACUX_SERVICES": "", "CHAACUX_SERVICE_CHECK": ""})
        self.assertTrue(pills[0].startswith("void "))
        self.assertTrue(pills[0].endswith("· seatd"))


if __name__ == "__main__":
    unittest.main()
