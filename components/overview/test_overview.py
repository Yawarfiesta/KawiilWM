"""Unit tests for the KawiilWM Overview mode and Background Transformer."""

from __future__ import annotations

from contextlib import ExitStack, redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest

from PIL import Image

import catalog
import overview
import transformer


class CatalogTests(unittest.TestCase):
    def test_vertical_category_lanes_for_compartments_and_creative(self):
        comp_cards = catalog.base_cards("compartments")
        comp_lanes = catalog.build_lanes(comp_cards, "compartments")
        self.assertEqual([lane.spec.key for lane in comp_lanes], ["media", "dev", "system", "private"])
        self.assertEqual([c.id for c in comp_lanes[0].cards], [1])
        self.assertEqual([c.id for c in comp_lanes[1].cards], [2, 5, 6, 7, 8])
        self.assertFalse(comp_lanes[1].cards[0].is_subworkspace)
        self.assertTrue(all(c.is_subworkspace for c in comp_lanes[1].cards[1:]))
        self.assertEqual([c.id for c in comp_lanes[2].cards], [3])
        self.assertEqual([c.id for c in comp_lanes[3].cards], [4])
        self.assertTrue(comp_lanes[3].cards[0].private)
        for card in comp_cards:
            self.assertIsNotNone(card.wallpaper)
            assert card.wallpaper is not None
            self.assertTrue(card.wallpaper.is_file(), f"Missing wallpaper {card.wallpaper}")

        creative_cards = catalog.base_cards("creative")
        creative_lanes = catalog.build_lanes(creative_cards, "creative")
        self.assertEqual([lane.spec.key for lane in creative_lanes], ["arc", "practice", "companion"])
        self.assertEqual([c.id for c in creative_lanes[0].cards], [1, 2, 3, 4, 5])
        self.assertEqual([c.id for c in creative_lanes[1].cards], [6, 7, 8])
        self.assertEqual([c.id for c in creative_lanes[2].cards], [9, 10, 11, 12])
        for card in creative_cards:
            self.assertIsNotNone(card.wallpaper)
            assert card.wallpaper is not None
            self.assertTrue(card.wallpaper.is_file(), f"Missing wallpaper {card.wallpaper}")

    def test_private_and_keepassxc_titles_are_redacted(self):
        snap = catalog.build_snapshot(
            "compartments",
            workspaces=[{"id": 1, "name": "Media"}, {"id": 4, "name": "Private"}],
            clients=[
                {
                    "address": "0x1",
                    "class": "org.mozilla.firefox",
                    "title": "Public Page",
                    "workspace": {"id": 1, "name": "Media"},
                    "monitor": "HDMI-A-2",
                    "at": [0, 0],
                    "size": [960, 1080],
                    "mapped": True,
                },
                {
                    "address": "0x2",
                    "class": "Tor Browser",
                    "title": "Secret Onion URL",
                    "workspace": {"id": 4, "name": "Private"},
                    "monitor": "HDMI-A-2",
                    "at": [0, 0],
                    "size": [960, 1080],
                    "mapped": True,
                },
                {
                    "address": "0x3",
                    "class": "org.keepassxc.KeePassXC",
                    "title": "vault.kdbx - KeePassXC",
                    "workspace": {"id": 1, "name": "Media"},
                    "monitor": "HDMI-A-2",
                    "at": [960, 0],
                    "size": [960, 1080],
                    "mapped": True,
                },
            ],
            monitors=[{"id": 0, "name": "HDMI-A-2", "x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 0, "focused": True}],
            active_workspace={"id": 1},
        )
        media = next(c for c in snap.cards if c.id == 1)
        private = next(c for c in snap.cards if c.id == 4)

        firefox = next(t for t in media.clients if "firefox" in t.app_class)
        keepass = next(t for t in media.clients if "keepassxc" in t.app_class.casefold())
        tor = private.clients[0]

        self.assertEqual(firefox.title, "Public Page")
        self.assertEqual(keepass.title, "")
        self.assertTrue(keepass.private)
        self.assertEqual(tor.title, "")
        self.assertTrue(tor.private)
        self.assertFalse(private.matches_filter("Secret Onion"))
        self.assertTrue(private.matches_filter("Tor"))

    def test_lane_navigation_moves_vertically_by_category_and_horizontally_across_subspaces(self):
        # Compartments lanes: [0:Media], [1:DEV, 2:ChatGPT, 3:Claude, 4:Gemini, 5:Factory], [6:System], [7:Private]
        lanes = catalog.build_lanes(catalog.base_cards("compartments"), "compartments")
        # Vertical category movement from Media -> DEV -> System -> Private -> Media
        self.assertEqual(catalog.move_lane_index(lanes, 0, "down"), 1)
        self.assertEqual(catalog.move_lane_index(lanes, 1, "down"), 6)
        self.assertEqual(catalog.move_lane_index(lanes, 6, "down"), 7)
        self.assertEqual(catalog.move_lane_index(lanes, 7, "down"), 0)
        self.assertEqual(catalog.move_lane_index(lanes, 0, "up"), 7)

        # Horizontal sub-workspace movement inside DEV wraps within DEV lane
        self.assertEqual(catalog.move_lane_index(lanes, 1, "right"), 2)
        self.assertEqual(catalog.move_lane_index(lanes, 5, "right"), 1)
        self.assertEqual(catalog.move_lane_index(lanes, 1, "left"), 5)

        # Vertical jump from a DEV sub-workspace (Claude=3) clamps into System (6)
        self.assertEqual(catalog.move_lane_index(lanes, 3, "down"), 6)
        self.assertEqual(catalog.move_lane_index(lanes, 3, "up"), 0)

    def test_hyprland_socket2_event_detection(self):
        self.assertTrue(catalog.is_hyprland_refresh_event(b"workspacev2>>3,System"))
        self.assertTrue(catalog.is_hyprland_refresh_event("openwindow>>0x1,2,ghostty,nvim"))
        self.assertFalse(catalog.is_hyprland_refresh_event("screencast>>1,0"))
        self.assertFalse(catalog.is_hyprland_refresh_event("malformed"))


class BackgroundTransformerTests(unittest.TestCase):
    def test_tween_smoothstep_and_mid_flight_reversal(self):
        tween = transformer.Tween(0.0, 0.0, 0, duration_us=100_000)
        self.assertTrue(tween.set(1.0, 0, animate=True))
        self.assertAlmostEqual(tween.value(50_000), 0.5)
        self.assertTrue(tween.moving(50_000))
        self.assertTrue(tween.set(0.0, 50_000, animate=True))
        self.assertAlmostEqual(tween.value(50_000), 0.5)
        self.assertAlmostEqual(tween.value(150_000), 0.0)
        self.assertFalse(tween.moving(150_000))

    def test_reduced_motion_snaps_vertical_category_and_horizontal_subspace_pan(self):
        snap = catalog.demo_snapshot("compartments")
        lanes = catalog.build_lanes(snap.cards, "compartments")
        xf = transformer.BackgroundTransformer(animate=False)
        xf.set_reveal(1.0, 0)
        # Index 5 is Factory/Droid (rightmost sub-workspace in DEV lane index 1 of 4)
        xf.focus_card(snap.cards[5], lanes=lanes, index=5, now_us=10)
        self.assertFalse(xf.moving(10))
        state = xf.state_at(10)
        self.assertEqual(state["reveal"], 1.0)
        self.assertEqual(state["crossfade"], 1.0)
        self.assertAlmostEqual(state["pan_x"], 1.0)
        self.assertAlmostEqual(state["pan_y"], -1.0 / 3.0)

    def test_animated_focus_crossfades_between_distinct_category_wallpapers(self):
        snap = catalog.demo_snapshot("compartments")
        lanes = catalog.build_lanes(snap.cards, "compartments")
        xf = transformer.BackgroundTransformer(animate=True)
        xf.set_reveal(1.0, 0)
        xf.focus_card(snap.cards[0], lanes=lanes, index=0, now_us=0, instant=True)
        self.assertIsNotNone(xf.current_backdrop)
        # Move vertically from Media (0) -> DEV (1)
        xf.focus_card(snap.cards[1], lanes=lanes, index=1, now_us=100_000)
        self.assertIsNotNone(xf.previous_backdrop)
        mid = 100_000 + transformer.CROSSFADE_DURATION_US // 2
        self.assertAlmostEqual(xf.state_at(mid)["crossfade"], 0.5)
        self.assertTrue(xf.moving(mid))
        end = 100_000 + max(transformer.CROSSFADE_DURATION_US, transformer.PAN_DURATION_US) + 1
        self.assertFalse(xf.moving(end))
        self.assertEqual(xf.state_at(end)["crossfade"], 1.0)

    def test_lane_layout_aligns_primary_column_and_recesses_dev_subspaces(self):
        snap = catalog.demo_snapshot("compartments")
        lanes = catalog.build_lanes(snap.cards, "compartments")
        cards, headers = transformer.compute_lane_layout(lanes, 1920, 1080, reveal=1.0)
        self.assertEqual(len(headers), 4)
        col0 = [r for r in cards if r.col_index == 0]
        self.assertEqual(len(col0), 4)
        # All primary workspaces share the exact same left axis and increase vertically.
        self.assertEqual(len({round(r.x, 2) for r in col0}), 1)
        self.assertEqual([r.y for r in col0], sorted(r.y for r in col0))
        # DEV sub-workspaces are recessed and sit to the right of DEV.
        dev_subs = [r for r in cards if r.lane_index == 1 and r.col_index > 0]
        self.assertEqual(len(dev_subs), 4)
        self.assertTrue(all(r.recessed for r in dev_subs))
        self.assertTrue(all(r.height < col0[1].height for r in dev_subs))

    def test_three_layer_scene_toml_loads_as_parallax_backdrop(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene_dir = Path(tmp)
            Image.new("RGBA", (60, 30), (17, 22, 25, 255)).save(scene_dir / "00-bg.png")
            Image.new("RGBA", (60, 30), (79, 174, 145, 180)).save(scene_dir / "10-mid.png")
            Image.new("RGBA", (60, 30), (196, 139, 89, 200)).save(scene_dir / "20-fg.png")
            (scene_dir / "scene.toml").write_text(
                "[scene]\n"
                'name = "test-realm"\n'
                "width = 60\n"
                "height = 30\n"
                "max_shift_px = 4\n\n"
                '[[layers]]\nfile = "00-bg.png"\ndepth = 0.2\nopacity = 1.0\n\n'
                '[[layers]]\nfile = "10-mid.png"\ndepth = 0.6\nopacity = 0.9\n\n'
                '[[layers]]\nfile = "20-fg.png"\ndepth = 1.0\nopacity = 0.85\n',
                encoding="utf-8",
            )
            cache = transformer.BackdropCache()
            media = cache.get_backdrop(scene_dir / "00-bg.png", scene_dir)
            self.assertIsNotNone(media)
            assert media is not None
            self.assertIsNotNone(media.layers)
            assert media.layers is not None
            self.assertEqual(len(media.layers), 3)

    def test_headless_png_render_succeeds_for_both_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            for profile in ("compartments", "creative"):
                out = Path(tmp) / f"overview-{profile}.png"
                rc = overview.main(["--demo", "--profile", profile, "--width", "960", "--height", "540", "--render-png", str(out)])
                self.assertEqual(rc, 0)
                self.assertTrue(out.is_file())
                with Image.open(out) as img:
                    self.assertEqual(img.size, (960, 540))


class ControlSocketAndCliTests(unittest.TestCase):
    def test_control_socket_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            sock_path = Path(tmp) / "overview.sock"
            server = overview.open_control_socket(stack, sock_path)
            self.assertTrue(overview.send_control_command("toggle", sock_path))
            self.assertEqual(server.recv(32), b"toggle")

    def test_mutually_exclusive_modes_rejected(self):
        with redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit) as raised:
            overview.parse_args(["--toggle", "--daemon"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("not allowed with argument --toggle", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
