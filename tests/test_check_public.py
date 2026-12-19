import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO

SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


class CheckPublicTreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "public tree"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy(REPO / "scripts" / "check-public-tree.sh", self.root / "scripts")
        profile = self.root / "games" / "demo" / "profile.ini"
        profile.parent.mkdir(parents=True)
        profile.write_text("title_id = 0x0100ABCDEF012000\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self):
        return subprocess.run(
            ["bash", "scripts/check-public-tree.sh"],
            cwd=self.root,
            env={"PATH": SYSTEM_PATH, "HOME": self.tmp.name},
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )

    def test_clean_tree_passes(self):
        out = self.run_check()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("public-tree: clean", out.stdout)

    def test_flags_file_over_4_mib(self):
        (self.root / "big.bin").write_bytes(b"\0" * 4194305)
        out = self.run_check()
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn("file larger than 4 MiB: big.bin", out.stderr)

    def test_flags_title_id_outside_games(self):
        for text in ("0100abcdef012000", "0100ABCDEF012000"):
            with self.subTest(text=text):
                (self.root / "notes.txt").write_text("id %s\n" % text)
                out = self.run_check()
                self.assertEqual(out.returncode, 1, out.stdout)
                self.assertIn("title ID outside games/:", out.stderr)
                self.assertIn("notes.txt", out.stderr)

    def test_flags_local_path_in_file_with_space(self):
        (self.root / "my notes.txt").write_text("see " + "/Us" + "ers/someone/x\n")
        out = self.run_check()
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn("my notes.txt", out.stderr)

    def test_flags_local_path_in_accented_file_in_git_tree(self):
        subprocess.run(
            ["git", "init", "-q", str(self.root)],
            env={"PATH": SYSTEM_PATH, "HOME": self.tmp.name},
            check=True,
            timeout=60,
        )
        (self.root / "notas-instalação.md").write_text("see " + "/Us" + "ers/someone/x\n")
        out = self.run_check()
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn("notas-instalação.md", out.stderr)


if __name__ == "__main__":
    unittest.main()
