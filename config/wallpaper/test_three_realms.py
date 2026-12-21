"""Unit and config validation tests for ChaacUX Three Realms wallpaper watcher."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import shutil
import socket
import subprocess as sp
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import preview_realms
import three_realms
import live_realms
from animated_preview import PAN_DURATION_US, Pan, scene_viewport

HERE = Path(__file__).resolve().parent


def _write_test_pack(pack_dir: Path) -> None:
    colors = {
        "celestial": (60, 120, 180),
        "terrestrial": (79, 174, 145),
        "xibalba": (140, 60, 40),
    }
    for realm, color in colors.items():
        realm_dir = pack_dir / realm
        realm_dir.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (300, 100), color).save(realm_dir / "composite.png")


class ConfigAndFramingTests(unittest.TestCase):
    def test_load_config_resolves_default_realms_with_pack_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "pack"
            _write_test_pack(pack)
            cfg = three_realms.load_config(
                config_path=three_realms.DEFAULT_CONFIG,
                pack_override=pack,
            )
            self.assertEqual(cfg.framing, "fit")
            self.assertEqual(cfg.canvas_size, (1920, 1080))
            self.assertEqual(cfg.canvas_color, "#111619")
            self.assertEqual(cfg.workspace_realms, {1: "celestial", 2: "terrestrial", 3: "xibalba"})
            for realm in ("celestial", "terrestrial", "xibalba"):
                self.assertEqual(cfg.realm_sources[realm], (pack / realm / "composite.png").resolve())

    def test_load_config_raises_on_missing_artwork(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "empty-pack"
            pack.mkdir()
            with self.assertRaises(FileNotFoundError):
                three_realms.load_config(
                    config_path=three_realms.DEFAULT_CONFIG,
                    pack_override=pack,
                )

    def test_load_config_rejects_invalid_workspace_and_framing(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "pack"
            _write_test_pack(pack)
            bad_cfg = Path(tmp) / "bad.toml"
            bad_cfg.write_text(
                f'[general]\npack_dir = "{pack}"\n'
                '[workspaces]\n0 = "celestial"\n'
                '[realms.celestial]\nimage = "celestial/composite.png"\n',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                three_realms.load_config(config_path=bad_cfg)
            with self.assertRaises(ValueError):
                three_realms.load_config(
                    config_path=three_realms.DEFAULT_CONFIG,
                    pack_override=pack,
                    framing_override="stretch",
                )

    def test_prepare_image_fit_centers_on_obsidian_and_reuses_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "pack"
            cache = Path(tmp) / "cache"
            _write_test_pack(pack)
            source = pack / "terrestrial" / "composite.png"

            first = three_realms.prepare_image(
                "terrestrial", source, "fit", (192, 108), "#111619", cache
            )
            self.assertTrue(first.is_file())
            first_mtime = first.stat().st_mtime_ns
            with Image.open(first) as im:
                self.assertEqual(im.size, (192, 108))
                self.assertEqual(im.mode, "RGB")
                # Top bar should be obsidian (#111619 = 17, 22, 25); center should be jade.
                self.assertEqual(im.getpixel((96, 5)), (17, 22, 25))
                self.assertEqual(im.getpixel((96, 54)), (79, 174, 145))

            second = three_realms.prepare_image(
                "terrestrial", source, "fit", (192, 108), "#111619", cache
            )
            self.assertEqual(first, second)
            self.assertEqual(second.stat().st_mtime_ns, first_mtime)

    def test_prepare_image_native_returns_source_directly(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "pack"
            cache = Path(tmp) / "cache"
            _write_test_pack(pack)
            source = pack / "xibalba" / "composite.png"
            out = three_realms.prepare_image(
                "xibalba", source, "native", (1920, 1080), "#111619", cache
            )
            self.assertEqual(out, source)
            self.assertFalse(cache.exists())


class LayeredPreviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        pack = root / "pack"
        _write_test_pack(pack)
        self.scene = pack / "terrestrial"
        self.private = root / "private"
        self.private.mkdir()
        self.config = three_realms.load_config(
            pack_override=pack, cache_dir_override=self.private / "prepared"
        )
        size = (60, 20)
        Image.new("RGB", size, "red").save(self.scene / "background.png")
        architecture = Image.new("RGBA", size, (0, 255, 0, 255))
        architecture.paste((0, 0, 0, 0), (0, 0, 20, 20))
        architecture.save(self.scene / "architecture.png")
        foreground = Image.new("RGBA", size)
        foreground.paste((0, 0, 255, 255), (40, 0, 60, 20))
        foreground.save(self.scene / "foreground.png")

    def write_scene(self, *files, shift=0, folder=None):
        content = f"[scene]\nwidth = 60\nheight = 20\nmax_shift_px = {shift}\n"
        for file in files:
            content += f'\n[[layers]]\nfile = "{file}"\ndepth = 0.5\nopacity = 1.0\n'
        ((folder or self.scene) / "scene.toml").write_text(content)

    def test_scene_replaces_only_workspace_two_with_fitted_layers_in_order(self):
        self.write_scene("background.png", "architecture.png", "foreground.png")
        original, original_frames = preview_realms.prepare_preview_images(self.config, None, self.private)
        images, frames = preview_realms.prepare_preview_images(self.config, self.scene, self.private)
        self.assertEqual(original_frames, {})
        self.assertEqual(images[2], frames[2][1])
        self.assertEqual(images.keys(), original.keys())
        self.assertEqual(images[1], original[1])
        self.assertEqual(images[3], original[3])
        with Image.open(images[2]) as frame:
            self.assertEqual(frame.size, (1920, 1080))
            self.assertEqual(frame.getpixel((960, 0)), (17, 22, 25))
            self.assertEqual(frame.getpixel((320, 540)), (255, 0, 0))
            self.assertEqual(frame.getpixel((960, 540)), (0, 255, 0))
            self.assertEqual(frame.getpixel((1600, 540)), (0, 0, 255))

    def test_scene_prepares_three_distinct_positions(self):
        self.write_scene("background.png", "architecture.png", "foreground.png", shift=4)
        images, frames = preview_realms.prepare_preview_images(self.config, self.scene, self.private)
        self.assertEqual(images[2], frames[2][1])
        self.assertEqual(len({path.read_bytes() for path in frames[2]}), 3)

    def test_all_realms_start_at_center_with_distinct_positions(self):
        files = ("background.png", "architecture.png", "foreground.png")
        for realm in ("celestial", "terrestrial", "xibalba"):
            folder = self.scene.parent / realm
            for file in files:
                if folder != self.scene:
                    shutil.copyfile(self.scene / file, folder / file)
            self.write_scene(*files, shift=4, folder=folder)
        images, frames = preview_realms.prepare_preview_images(
            self.config, None, self.private, layered_realms=True
        )
        self.assertEqual(images, {idx: frames[idx][1] for idx in (1, 2, 3)})
        for idx, realm in self.config.workspace_realms.items():
            self.assertTrue(all(path.name.startswith(realm) for path in frames[idx]))
            self.assertEqual(len({path.read_bytes() for path in frames[idx]}), 3)

    @patch("three_realms.niri_workspaces")
    def test_horizontal_commands_follow_active_realm_and_preserve_each_position(self, query):
        frames = {
            idx: tuple(Path(f"{idx}-{name}") for name in ("left", "center", "right"))
            for idx in (1, 2, 3)
        }
        images = {idx: positions[1] for idx, positions in frames.items()}

        read_fd, write_fd = os.pipe()
        with os.fdopen(read_fd, "rb") as events, os.fdopen(write_fd, "wb", buffering=0) as niri:
            def activate(idx, *, emit_event=False):
                def snapshot():
                    if emit_event:
                        niri.write(b'{"WorkspaceActivated": {"id": 12}}\n')
                    return [{"output": "winit", "idx": idx, "is_active": True}]

                query.side_effect = snapshot

            control, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
            with control, sender:
                updates = preview_realms.horizontal_updates(events, control, images, frames)
                self.addCleanup(updates.close)
                activate(2)
                sender.send(b"left")
                next(updates)
                self.assertEqual(images[2], frames[2][0])
                activate(2, emit_event=True)
                sender.send(b"left")
                next(updates)
                self.assertEqual(images[2], frames[2][0])
                activate(3)
                sender.send(b"right")
                next(updates)
                self.assertEqual(images[3], frames[3][2])
                activate(4, emit_event=True)
                sender.send(b"right")
                next(updates)
                self.assertEqual(images, {1: frames[1][1], 2: frames[2][0], 3: frames[3][2]})
                activate(2)
                sender.send(b"right")
                next(updates)
                self.assertEqual(images, {1: frames[1][1], 2: frames[2][1], 3: frames[3][2]})

    def test_scene_requires_three_distinct_png_layers(self):
        Image.new("RGB", (60, 20)).save(self.scene / "foreground.jpg")
        cases = (
            ("exactly 3 layers", ("background.png", "architecture.png")),
            ("distinct files", ("background.png", "architecture.png", "./architecture.png")),
            ("must be a PNG", ("background.png", "architecture.png", "foreground.jpg")),
        )
        for message, files in cases:
            with self.subTest(files=files):
                self.write_scene(*files)
                with self.assertRaisesRegex(ValueError, message):
                    preview_realms.prepare_preview_images(self.config, self.scene, self.private)

    def test_scene_rejects_wrong_dimensions_and_transparent_base(self):
        self.write_scene("foreground.png", "architecture.png", "background.png")
        with self.assertRaisesRegex(ValueError, "first layer must be opaque"):
            preview_realms.prepare_preview_images(self.config, self.scene, self.private)
        Image.new("RGB", (20, 20)).save(self.scene / "foreground.png")
        with self.assertRaisesRegex(ValueError, "expected"):
            preview_realms.prepare_preview_images(self.config, self.scene, self.private)


class AnimatedPreviewTests(unittest.TestCase):
    @patch("live_realms.load_scene")
    @patch("live_realms.scene_folders")
    @patch("live_realms.load_config")
    def test_live_check_decodes_the_optional_overview_fallback(self, _config, folders, load_scene):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        folders.return_value = {1: root / "celestial", 2: root / "terrestrial", 3: root / "xibalba"}
        fallback = root / "fallback.jpg"
        with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(live_realms.main(["--check"]), 0)
            self.assertEqual(load_scene.call_count, 3)
            self.assertEqual(live_realms.main(["--check", "--overview-fallback", str(fallback)]), 1)
            fallback.write_bytes(b"not an image")
            self.assertEqual(live_realms.main(["--check", "--overview-fallback", str(fallback)]), 1)
            Image.new("RGB", (32, 16), "blue").save(fallback)
            self.assertEqual(live_realms.main(["--check", "--overview-fallback", str(fallback)]), 0)
        self.assertIn("Validated Overview fallback", output.getvalue())
        self.assertIn("cannot identify image file", errors.getvalue())

    def test_live_output_geometry_uses_logical_size_and_rejects_disabled_output(self):
        outputs = {"HDMI-A-1": {"logical": {"x": 0, "y": 100, "width": 1536, "height": 864}},
                   "DP-1": {"logical": None}}
        self.assertEqual(live_realms.output_geometry(outputs, "HDMI-A-1"), (0, 100, 1536, 864))
        for output in ("DP-1", "DP-2"):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "not active"):
                live_realms.output_geometry(outputs, output)

    def test_reduced_motion_step_sets_the_position_immediately(self):
        pan = Pan()
        pan.step(-1, 100, animate=False)
        self.assertEqual(pan.position(100), -1)
        self.assertFalse(pan.moving(100))

    def test_pan_reverses_from_the_current_interpolated_position(self):
        pan = Pan()
        self.assertTrue(pan.step(1, 0))
        halfway = PAN_DURATION_US // 2
        self.assertAlmostEqual(pan.position(halfway), 0.5)
        self.assertFalse(pan.step(1, halfway))
        self.assertTrue(pan.step(-1, halfway))
        self.assertAlmostEqual(pan.position(halfway), 0.5)
        self.assertEqual(pan.position(halfway + PAN_DURATION_US), 0)
        self.assertFalse(pan.moving(halfway + PAN_DURATION_US))

    def test_fit_centers_the_panorama_in_the_configured_canvas(self):
        self.assertEqual(
            scene_viewport((300, 100), (1920, 1080), (960, 540), "fit"),
            (0, 110, 3.2),
        )
        self.assertEqual(
            scene_viewport((300, 100), (1920, 1080), (960, 540), "native"),
            (-330, 0, 5.4),
        )

    def test_animated_preview_requires_layered_realms_and_excludes_reduced_motion(self):
        self.assertTrue(preview_realms.parse_args(["--layered-realms", "--animate-pan"]).animate_pan)
        cases = (
            (["--animate-pan"], "--animate-pan requires --layered-realms"),
            (["--layered-realms", "--animate-pan", "--reduced-motion"], "not allowed with argument --animate-pan"),
        )
        for args, expected_error in cases:
            with self.subTest(args=args):
                with redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit) as raised:
                    preview_realms.parse_args(args)
                self.assertEqual(raised.exception.code, 2)
                self.assertIn(expected_error, errors.getvalue())


class TransitionPlannerTests(unittest.TestCase):
    def test_workspace_transitions_and_restore_on_unmapped_workspace(self):
        ws_images = {
            1: Path("/img/celestial.png"),
            2: Path("/img/terrestrial.png"),
            3: Path("/img/xibalba.png"),
        }
        active: dict[str, Path] = {}

        # Workspace 1 -> set Celestial
        restore, to_set = three_realms.plan_transitions(
            active,
            [{"output": "HDMI-A-1", "idx": 1, "is_active": True}],
            ws_images,
        )
        self.assertEqual(restore, [])
        self.assertEqual(to_set, [("HDMI-A-1", ws_images[1])])
        active["HDMI-A-1"] = ws_images[1]

        # Same workspace again -> no-op
        restore, to_set = three_realms.plan_transitions(
            active,
            [{"output": "HDMI-A-1", "idx": 1, "is_active": True}],
            ws_images,
        )
        self.assertEqual(restore, [])
        self.assertEqual(to_set, [])

        # Switch to workspace 3 -> set Xibalba
        restore, to_set = three_realms.plan_transitions(
            active,
            [
                {"output": "HDMI-A-1", "idx": 1, "is_active": False},
                {"output": "HDMI-A-1", "idx": 3, "is_active": True},
            ],
            ws_images,
        )
        self.assertEqual(restore, [])
        self.assertEqual(to_set, [("HDMI-A-1", ws_images[3])])
        active["HDMI-A-1"] = ws_images[3]

        # Switch to workspace 4 -> restore saved wallpaper
        restore, to_set = three_realms.plan_transitions(
            active,
            [{"output": "HDMI-A-1", "idx": 4, "is_active": True}],
            ws_images,
        )
        self.assertEqual(restore, ["HDMI-A-1"])
        self.assertEqual(to_set, [])

    def test_multi_output_and_output_filter(self):
        ws_images = {1: Path("/img/celestial.png"), 2: Path("/img/terrestrial.png")}
        active = {"DP-1": ws_images[2]}
        workspaces = [
            {"output": "HDMI-A-1", "idx": 1, "is_active": True},
            {"output": "DP-1", "idx": 4, "is_active": True},
        ]
        restore, to_set = three_realms.plan_transitions(active, workspaces, ws_images)
        self.assertEqual(restore, ["DP-1"])
        self.assertEqual(to_set, [("HDMI-A-1", ws_images[1])])

        # Filtered to HDMI-A-1 only ignores DP-1
        restore_f, to_set_f = three_realms.plan_transitions(
            active, workspaces, ws_images, outputs_filter={"HDMI-A-1"}
        )
        self.assertEqual(restore_f, [])
        self.assertEqual(to_set_f, [("HDMI-A-1", ws_images[1])])


class ParraLifecycleTests(unittest.TestCase):
    @patch("three_realms.sp.Popen")
    @patch("three_realms.sp.run")
    def test_readiness_timeout_reaps_started_daemon(self, run, popen):
        daemon = popen.return_value
        daemon.poll.return_value = None
        run.side_effect = [sp.CompletedProcess([], 1), sp.TimeoutExpired("ping", 3)]
        with self.assertRaises(sp.TimeoutExpired):
            three_realms.ensure_parra_daemon("parra", ())
        daemon.terminate.assert_called_once_with()
        daemon.wait.assert_called_once_with(timeout=3)

    @patch("three_realms.sp.Popen")
    @patch("three_realms.sp.run")
    def test_existing_daemon_is_not_owned(self, run, popen):
        run.return_value = sp.CompletedProcess([], 0)
        self.assertIsNone(three_realms.ensure_parra_daemon("parra", ()))
        popen.assert_not_called()

    def test_shutdown_escalates_when_daemon_ignores_term(self):
        daemon = Mock()
        daemon.poll.return_value = None
        daemon.wait.side_effect = [sp.TimeoutExpired("parra", 3), 0]
        three_realms.stop_process(daemon)
        daemon.terminate.assert_called_once_with()
        daemon.kill.assert_called_once_with()
        self.assertEqual(daemon.wait.call_count, 2)


class ValidationTests(unittest.TestCase):
    def test_preview_kdl_validates(self):
        if shutil.which("niri") is None:
            self.skipTest("niri not installed")
        result = sp.run(
            ["niri", "validate", "-c", str(preview_realms.PREVIEW_KDL)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_reduced_motion_parra_toml_validates(self):
        parra = three_realms.find_parra()
        if not Path(parra).is_file():
            self.skipTest("parra not installed")
        result = sp.run(
            [
                parra,
                "daemon",
                "--backend",
                "niri",
                "--config",
                str(preview_realms.REDUCED_MOTION_TOML),
                "--check",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_resolve_parra_config_defaults_to_reduced_motion(self):
        self.assertEqual(
            preview_realms.resolve_parra_config(),
            preview_realms.REDUCED_MOTION_TOML,
        )
        self.assertEqual(
            preview_realms.resolve_parra_config(reduced_motion=True),
            preview_realms.REDUCED_MOTION_TOML,
        )
        live = preview_realms.resolve_parra_config(reduced_motion=False)
        self.assertNotEqual(live, preview_realms.REDUCED_MOTION_TOML)


if __name__ == "__main__":
    unittest.main()
