import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_profile

GAMES = REPO / "games"
APP_MIN = 0x0100000000010000
APP_MAX = 0x01FFFFFFFFFFFFFF
SWITCH2_PROGRAM_ID = 0x040032B023CA4000


def profile_keys(folder: Path) -> dict[str, str]:
    keys = {}
    for _, line in o2n_profile.lines(str(folder)):
        key, value = line.split("=", 1)
        keys[key.strip()] = value.split(" #", 1)[0].strip()
    return keys


class ProfilesTest(unittest.TestCase):
    def test_every_profile_writes_its_game_ini(self):
        profiles = sorted(path.parent for path in GAMES.glob("*/profile.ini"))
        self.assertTrue(profiles, "no profile in games/")
        for folder in profiles:
            with self.subTest(profile=folder.name), tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "profile copy" / folder.name
                shutil.copytree(folder, copy, ignore=shutil.ignore_patterns("local.ini"))
                game_ini = Path(tmp) / "game.ini"
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "scripts/sdftp.py",
                        "write-ini",
                        str(copy),
                        str(game_ini),
                    ],
                    cwd=REPO,
                    capture_output=True,
                    encoding="utf-8",
                    timeout=120,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                title_id = int(profile_keys(copy)["title_id"], 0)
                self.assertIn("title_id = 0x%016x" % title_id, game_ini.read_text().splitlines())

    def test_orbitals_profile_targets_update_1_0_5(self):
        folder = GAMES / "orbitals"
        keys = profile_keys(folder)
        self.assertEqual(keys["folder"], "orbitals")
        self.assertEqual(int(keys["version"], 0), 327680)
        self.assertEqual(keys["game_version"], "1.0.5")
        modules = o2n_profile.module_ids(str(folder))
        self.assertEqual([module for module, _ in modules], ["main"])
        self.assertRegex(modules[0][1], r"\A[0-9a-f]{32}\Z")
        title_id = int(keys["title_id"], 0)
        self.assertTrue(APP_MIN <= title_id <= APP_MAX, "0x%016x" % title_id)
        self.assertEqual(title_id & 0xFFF, 0, "0x%016x" % title_id)
        self.assertNotEqual(title_id, SWITCH2_PROGRAM_ID)


if __name__ == "__main__":
    unittest.main()
