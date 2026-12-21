"""Tests for Three Realms baking and nested adjacent-workspace preview."""

from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest

from PIL import Image

import adjacent
import bake

HERE = Path(__file__).resolve().parent


class AdjacentPreviewTests(unittest.TestCase):
    def test_frames_in_resolves_all_three_earth_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("left", "center", "right"):
                (folder / f"terrestrial-{name}.png").write_bytes(b"png")
            frames = adjacent.frames_in(folder)
            self.assertEqual(set(frames), {"Left", "Center", "Right"})
            self.assertEqual(frames["Left"], (folder / "terrestrial-left.png").resolve())
            self.assertEqual(frames["Center"], (folder / "terrestrial-center.png").resolve())
            self.assertEqual(frames["Right"], (folder / "terrestrial-right.png").resolve())

    def test_frames_in_raises_when_frame_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "terrestrial-left.png").write_bytes(b"png")
            with self.assertRaises(FileNotFoundError):
                adjacent.frames_in(folder)

    def test_adjacent_kdl_validates(self):
        if shutil.which("niri") is None:
            self.skipTest("niri not installed")
        result = sp.run(
            ["niri", "validate", "-c", str(HERE / "adjacent.kdl")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_adjacent_parra_toml_validates(self):
        parra = shutil.which("parra") or str(Path.home() / ".local/bin/parra")
        if not Path(parra).is_file():
            self.skipTest("parra not installed")
        result = sp.run(
            [parra, "daemon", "--backend", "niri", "--config", str(HERE / "adjacent.toml"), "--check"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class BakeTests(unittest.TestCase):
    def _make_scene(self, folder: Path, base_alpha: int = 255, shift: int = 4):
        size = (60, 20)
        Image.new("RGBA", size, (17, 22, 25, base_alpha)).save(folder / "00-bg.png")
        Image.new("RGBA", size, (79, 174, 145, 128)).save(folder / "10-fg.png")
        (folder / "scene.toml").write_text(
            "[scene]\n"
            'name = "test"\n'
            f"width = {size[0]}\n"
            f"height = {size[1]}\n"
            f"max_shift_px = {shift}\n\n"
            "[[layers]]\n"
            'file = "00-bg.png"\n'
            "depth = 0.1\n"
            "opacity = 1.0\n\n"
            "[[layers]]\n"
            'file = "10-fg.png"\n'
            "depth = 1.0\n"
            "opacity = 0.8\n",
            encoding="utf-8",
        )

    def test_load_and_bake_produce_opaque_rgb_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self._make_scene(folder)
            size, shift, layers = bake.load_scene(folder)
            for _name, pos in bake.POSITIONS:
                frame = bake.bake(size, shift, layers, pos)
                self.assertEqual(frame.size, size)
                self.assertEqual(frame.mode, "RGB")

    def test_load_scene_rejects_transparent_base_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self._make_scene(folder, base_alpha=200)
            with self.assertRaises(ValueError):
                bake.load_scene(folder)

    def test_load_scene_rejects_excessive_shift(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self._make_scene(folder, shift=30)
            with self.assertRaises(ValueError):
                bake.load_scene(folder)


if __name__ == "__main__":
    unittest.main()
