import curses
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from project_tree import Tree, open_shell, row_text


class ProjectTreeTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Projects"
        self.root.mkdir()
        for folder in ("zeta", "config", "config/Wayland Project", "config/.hidden", ".git"):
            (self.root / folder).mkdir()
        for filename in ("Read Me", "config/設定", ".gitignore"):
            (self.root / filename).touch()
        (self.root / "config/loop").symlink_to(self.root, target_is_directory=True)
        self.tree = Tree(self.root)

    def key(self, key):
        return self.tree.handle(key, capacity=2)

    def names(self):
        return [row.path.name for row in self.tree.rows]

    def test_expansion_parent_and_collapse(self):
        self.assertEqual(self.names(), ["Projects", "config", "zeta"])
        self.key(curses.KEY_DOWN)
        self.key(curses.KEY_RIGHT)
        self.assertEqual(self.names(), ["Projects", "config", "loop", "Wayland Project", "zeta"])
        self.key(curses.KEY_RIGHT)
        self.assertEqual(self.tree.selected.path.name, "loop")
        self.key(curses.KEY_LEFT)
        self.assertEqual(self.tree.selected.path.name, "config")
        self.key(curses.KEY_LEFT)
        self.assertEqual(self.names(), ["Projects", "config", "zeta"])

    def test_root_nested_and_link_selection(self):
        self.assertEqual(self.key("\n"), self.root)
        self.key(curses.KEY_RIGHT)
        self.key(curses.KEY_RIGHT)
        self.key(curses.KEY_DOWN)
        self.assertEqual(self.key("\n"), self.root / "config/loop")
        self.key(curses.KEY_RIGHT)
        self.assertNotIn(self.root / "config/loop", self.tree.expanded)
        self.key(curses.KEY_DOWN)
        self.assertEqual(self.key("\n"), self.root / "config/Wayland Project")
        self.key(curses.KEY_HOME)
        self.assertEqual(self.key("\n"), self.root)

    def test_refresh_and_hidden_preserve_selection(self):
        self.key(curses.KEY_DOWN)
        self.key(curses.KEY_RIGHT)
        self.key(curses.KEY_NPAGE)
        selected = self.tree.selected.path
        self.key(".")
        self.assertEqual(self.tree.selected.path, selected)
        self.assertIn(".hidden", self.names())
        self.assertNotIn(".gitignore", self.names())
        self.assertNotIn(".git", self.names())
        (self.root / "config/new").mkdir()
        self.key("r")
        self.assertIn("new", self.names())
        selected.rmdir()
        self.key("r")
        self.assertEqual(self.tree.selected.path, self.root / "config")

    def test_unicode_and_control_characters(self):
        (self.root / "config/界e\u0301\nfolder").mkdir()
        self.key(curses.KEY_DOWN)
        self.key(curses.KEY_RIGHT)
        row = next(row for row in self.tree.rows if row.path.name.startswith("界"))
        self.assertEqual(row_text(row, self.tree.expanded, self.tree.unreadable), "│  └─ ▸ 界e\u0301?folder/")

    def test_empty_root(self):
        tree = Tree(self.root / "zeta")
        self.assertEqual(tree.handle("\n", 2), self.root / "zeta")
        tree.handle(curses.KEY_DOWN, 2)
        self.assertEqual(tree.selected.path, self.root / "zeta")

    def test_launch_passes_the_directory_as_one_argument(self):
        path = self.root / "config/Wayland Project"
        with patch("project_tree.shutil.which", return_value="/usr/bin/ghostty"), \
                patch("project_tree.subprocess.Popen") as spawn, \
                patch("project_tree.subprocess.run") as run, \
                patch.dict(os.environ, KAWIILWM_ROOT="/tmp/KawiilWM"):
            self.assertEqual(open_shell(path, scratchpad=True), "")
        self.assertEqual(run.call_args.args[0][:2], ["hyprctl", "eval"])
        self.assertEqual(spawn.call_args.args[0], [
            "/usr/bin/ghostty", "--gtk-single-instance=false",
            f"--working-directory={path}", "--theme=/tmp/KawiilWM/config/ghostty/Xibalba",
        ])
        self.assertEqual(spawn.call_args.kwargs["cwd"], path)

    def test_missing_folder_does_not_launch(self):
        with patch("project_tree.subprocess.Popen") as spawn:
            self.assertIn("unavailable", open_shell(self.root / "not-there", scratchpad=True))
        spawn.assert_not_called()

    def test_plain_projects_listing(self):
        entry = Path(__file__).with_name("project_tree.py")
        output = subprocess.check_output(
            [sys.executable, "-B", str(entry), "--plain"],
            env=dict(os.environ, KAWIILWM_PROJECTS_ROOT=str(self.root)), text=True,
        )
        self.assertEqual(output.splitlines(), [str(self.root), "config/", "zeta/"])


if __name__ == "__main__":
    unittest.main()
