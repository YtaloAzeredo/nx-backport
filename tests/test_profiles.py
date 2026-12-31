import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_cvarpack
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
BINK_SYNC_OPTION = "bink_sync"
BINK_SKIP_SITE = "main+0x68fa230"
BINK_SKIP_OLD = 0x34FFFFA8
BINK_SKIP_NEW = 0x34000068
BINK_LATE_SITE = "main+0x68fa2fc"
BINK_LATE_OLD = 0x3400014A
BINK_WAIT_SITE = "main+0x68fb2c0"
BINK_WAIT_OLD = 0xB906467F
CBZ_W8_MASK = 0xFF00001F
CBZ_W8 = 0x34000008
SHADER_PERMUTATION_CVARS = (
    "r.AllowStaticLighting",
    "r.BasePassOutputsVelocity",
    "r.ForwardShading",
    "r.GBufferFormat",
    "r.OptimizedWPO",
    "r.SelectiveBasePassOutputs",
    "r.Substrate",
    "r.Velocity",
)
SKELETAL_LOD_BIAS = "r.SkeletalMeshLODBias"
SKELETAL_LOD_RADIUS_SCALE = "r.SkeletalMeshLODRadiusScale"
SKELETAL_LOD_RADIUS_SCALE_MIN = 0.25
TRANSLUCENCY_VOLUME_DIM = "r.TranslucencyLightingVolumeDim"
TRANSLUCENCY_VOLUME_DIM_MIN = 4
TRANSLUCENCY_VOLUME_DIM_MAX = 16
DYNRES_SECTIONS = ("Switch2Console", "Switch2Handheld")
DYNRES_MIN = "r.DynamicRes.MinScreenPercentage"
DYNRES_MAX = "r.DynamicRes.MaxScreenPercentage"
DYNRES_MIN_PERCENT = 40
DYNRES_MAX_PERCENT = 50
CORE3_ORBITALS = "core3_threads = AK, Foreground Worker"
CORE3_NAMES_MAX = 8
CORE3_NAME_MAX_LEN = 31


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

    def test_orbitals_lets_movies_without_sound_skip_frames_to_keep_time(self):
        patches = profile_patches(GAMES / "orbitals")
        option = "@" + BINK_SYNC_OPTION
        sites = {
            BINK_SKIP_SITE: (BINK_SKIP_OLD, BINK_SKIP_NEW),
            BINK_LATE_SITE: (BINK_LATE_OLD, NOP),
            BINK_WAIT_SITE: (BINK_WAIT_OLD, NOP),
        }
        for site, (old_word, new_word) in sites.items():
            with self.subTest(site=site):
                found = [patch for patch in patches if patch[:2] == [option, site]]
                self.assertEqual(len(found), 1, patches)
                self.assertEqual(int(found[0][2], 16), old_word)
                self.assertEqual(int(found[0][3], 16), new_word)
        for word in (BINK_SKIP_OLD, BINK_SKIP_NEW):
            self.assertEqual(word & CBZ_W8_MASK, CBZ_W8, "0x%08x" % word)
        self.assertEqual(((BINK_SKIP_NEW >> 5) & 0x7FFFF) * 4, 0xC)
        options = [
            line.split("=", 1)[1].split()
            for _, line in o2n_profile.lines(str(GAMES / "orbitals"))
            if line.split("=", 1)[0].strip() == "option"
        ]
        found = [words for words in options if words[0] == BINK_SYNC_OPTION]
        self.assertEqual(len(found), 1, options)
        self.assertEqual(found[0][1], "on")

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

    def orbitals_cvars(self) -> dict[str, dict[str, str]]:
        return o2n_cvarpack.read_cvars(str(GAMES / "orbitals" / "cvars.ini")).edits

    def test_orbitals_draws_each_opaque_mesh_once(self):
        edits = self.orbitals_cvars()["Switch2"]
        self.assertEqual(edits.get("r.DBuffer"), "0")
        self.assertEqual(edits.get("r.EarlyZPass"), "0")

    def test_orbitals_cvars_keep_the_cooked_shader_permutations(self):
        prefixes = tuple(name.lower() for name in SHADER_PERMUTATION_CVARS)
        found = [
            (section, key)
            for section, edits in self.orbitals_cvars().items()
            for key in edits
            if key.lower().startswith(prefixes)
        ]
        self.assertEqual(found, [])

    def test_orbitals_picks_skeletal_mesh_lods_by_screen_size(self):
        biased = [
            (section, key, value)
            for section, edits in self.orbitals_cvars().items()
            for key, value in edits.items()
            if key.lower() == SKELETAL_LOD_BIAS.lower() and value != "0"
        ]
        self.assertEqual(biased, [])
        scale = float(self.orbitals_cvars()["Switch2"][SKELETAL_LOD_RADIUS_SCALE])
        self.assertGreaterEqual(scale, SKELETAL_LOD_RADIUS_SCALE_MIN)
        self.assertLess(scale, 1.0)

    def test_orbitals_lights_translucency_in_a_coarser_volume(self):
        dim = int(self.orbitals_cvars()["Switch2"][TRANSLUCENCY_VOLUME_DIM])
        self.assertGreaterEqual(dim, TRANSLUCENCY_VOLUME_DIM_MIN)
        self.assertLessEqual(dim, TRANSLUCENCY_VOLUME_DIM_MAX)

    def test_orbitals_sizes_scene_targets_for_half_resolution(self):
        for section in DYNRES_SECTIONS:
            edits = self.orbitals_cvars()[section]
            self.assertEqual(float(edits[DYNRES_MAX]), DYNRES_MAX_PERCENT, section)

    def test_orbitals_drops_the_scene_to_40_percent_when_over_budget(self):
        for section in DYNRES_SECTIONS:
            edits = self.orbitals_cvars()[section]
            self.assertEqual(float(edits[DYNRES_MIN]), DYNRES_MIN_PERCENT, section)
            self.assertLessEqual(float(edits[DYNRES_MIN]), float(edits[DYNRES_MAX]), section)

    def test_orbitals_lets_its_audio_threads_use_core_3(self):
        lines = self.orbitals_game_ini()
        self.assertIn(CORE3_ORBITALS, lines)
        self.assertIn("fourth_core = service", lines)

    def test_core3_threads_takes_only_names_the_runtime_can_hold(self):
        bad = {
            "an empty name": "AK,,GameThread",
            "a name too long": "x" * CORE3_NAME_MAX_LEN + "x",
            "too many names": ", ".join("n%d" % i for i in range(CORE3_NAMES_MAX + 1)),
        }
        for what, value in bad.items():
            with self.subTest(what), tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "orbitals"
                shutil.copytree(
                    GAMES / "orbitals", copy, ignore=shutil.ignore_patterns("local.ini")
                )
                with open(copy / "profile.ini", "a", encoding="utf-8") as f:
                    f.write("core3_threads = %s\n" % value)
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "scripts/sdftp.py",
                        "write-ini",
                        str(copy),
                        str(Path(tmp) / "game.ini"),
                    ],
                    cwd=REPO,
                    capture_output=True,
                    encoding="utf-8",
                    timeout=120,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("core3_threads takes", result.stderr)


if __name__ == "__main__":
    unittest.main()
