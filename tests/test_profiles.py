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
SWITCH1_ALIAS_REGION = 0x1000000000
LAZY_HEAP_MIB_DEFAULT = 9728
LAZY_HEAP_ALIGN = 2 << 20
LAZY_SIDE_RANGE = 256 << 20
ZRAM_STORE_MAX = 2048 << 20
VAMM_GUARD = 0x2000
VAMM_ALIGN = 2 << 20
ADDRESS_REGION_SITE = "main+0x144e0"
DEFAULT_REGION_WORD = 0xB26113E8
POOL_FREE_SITES = {
    "main+0x1528bd0": 0x37000180,
    "main+0x1538630": 0x370005A0,
    "main+0x1539088": 0x37000340,
    "main+0x15393b4": 0x37000080,
    "main+0x1546fe8": 0x37000080,
}
TBNZ_W0_BIT0_MASK = 0xFFF8001F
TBNZ_W0_BIT0 = 0x37000000
NOP = 0xD503201F


def profile_keys(folder: Path) -> dict[str, str]:
    keys = {}
    for _, line in o2n_profile.lines(str(folder)):
        key, value = line.split("=", 1)
        keys[key.strip()] = value.split(" #", 1)[0].strip()
    return keys


def profile_patches(folder: Path) -> list[list[str]]:
    return [
        line.split("=", 1)[1].split(" #", 1)[0].split()
        for _, line in o2n_profile.lines(str(folder))
        if line.split("=", 1)[0].strip() == "patch"
    ]


def told_alias_region(keys: dict[str, str]) -> int:
    heap = int(keys.get("lazy_heap_mib", str(LAZY_HEAP_MIB_DEFAULT)), 0) << 20
    heap = -(-heap // LAZY_HEAP_ALIGN) * LAZY_HEAP_ALIGN
    return SWITCH1_ALIAS_REGION - heap - LAZY_SIDE_RANGE - ZRAM_STORE_MAX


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

    def test_orbitals_asks_for_an_address_region_the_switch_1_has(self):
        patches = profile_patches(GAMES / "orbitals")
        found = [patch for patch in patches if patch[0] == ADDRESS_REGION_SITE]
        self.assertEqual(len(found), 1, patches)
        old, new = int(found[0][1], 16), int(found[0][2], 16)
        self.assertEqual(old, DEFAULT_REGION_WORD)
        self.assertEqual(new & 0xFFE0001F, 0xD2C00008, "0x%08x" % new)
        size = ((new >> 5) & 0xFFFF) << 32
        self.assertEqual(size, 48 << 30)
        region = told_alias_region(profile_keys(GAMES / "orbitals"))
        self.assertLessEqual(size + VAMM_GUARD + VAMM_ALIGN, region, "0x%x" % region)

    def test_orbitals_frees_cpu_less_pools_by_their_cpu_address(self):
        patches = profile_patches(GAMES / "orbitals")
        for site, word in POOL_FREE_SITES.items():
            with self.subTest(site=site):
                found = [patch for patch in patches if patch[0] == site]
                self.assertEqual(len(found), 1, patches)
                old, new = int(found[0][1], 16), int(found[0][2], 16)
                self.assertEqual(old, word, "0x%08x" % old)
                self.assertEqual(old & TBNZ_W0_BIT0_MASK, TBNZ_W0_BIT0, "0x%08x" % old)
                self.assertEqual(new, NOP, "0x%08x" % new)

    def orbitals_game_ini(self) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "orbitals"
            shutil.copytree(GAMES / "orbitals", copy, ignore=shutil.ignore_patterns("local.ini"))
            game_ini = Path(tmp) / "game.ini"
            result = subprocess.run(
                [sys.executable, "-I", "scripts/sdftp.py", "write-ini", str(copy), str(game_ini)],
                cwd=REPO,
                capture_output=True,
                encoding="utf-8",
                timeout=120,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return game_ini.read_text().splitlines()

    def test_orbitals_reads_never_wait_for_memory(self):
        lines = self.orbitals_game_ini()
        self.assertFalse([ln for ln in lines if ln.startswith("read_low_memory_mib")], lines)

    def test_orbitals_draws_textures_at_full_size(self):
        self.assertIn("texture_size = full", self.orbitals_game_ini())

    def test_orbitals_keeps_unmipped_textures_at_full_size(self):
        self.assertIn("texture_half_unmipped = off", self.orbitals_game_ini())

    def test_orbitals_asks_for_a_smaller_system_resource(self):
        keys = profile_keys(GAMES / "orbitals")
        self.assertEqual(int(keys["system_resource_mib"], 0), 24)
        lines = self.orbitals_game_ini()
        self.assertFalse([ln for ln in lines if ln.startswith("system_resource_mib")], lines)


if __name__ == "__main__":
    unittest.main()
