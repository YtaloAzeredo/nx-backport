import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_shbuild

UAM = REPO / "external/bin/o2n-uam"
GAMES = REPO / "games"
FILM_PROFILE = GAMES / "orbitals"
FILM_FROM = "f5fb2ea217468f2e"
FILM_TO = "f5fb2ea2f11a0028"
FILM_MAX_GPRS = 32


def profile_folders() -> list[Path]:
    return sorted(p.parent for p in GAMES.glob("*/profile.ini"))


def stage_of(src: str) -> str:
    if "local_size_x" in src:
        return "comp"
    if "gl_Position" in src:
        return "vert"
    return "frag"


def program_header(dksh: bytes) -> tuple[int, int, int]:
    po = struct.unpack_from("<I", dksh, 16)[0]
    _kind, _entry, gprs, _c1_off, c1_size, scratch = struct.unpack_from("<6I", dksh, po)
    return gprs, c1_size, scratch


def compile_glsl(src: Path, out: Path) -> subprocess.CompletedProcess:
    stage = stage_of(src.read_text())
    return subprocess.run(
        [str(UAM), "-s", stage, "-o", str(out), str(src)],
        capture_output=True,
        text=True,
        env={**os.environ, "UAM_RA_RETRIES": "16"},
        timeout=600,
    )


class CustomShaderSourcesTest(unittest.TestCase):
    def test_every_swap_has_its_source(self):
        for folder in profile_folders():
            with self.subTest(profile=folder.name):
                for to, (frms, src) in o2n_shbuild.profile_swaps(str(folder)).items():
                    self.assertTrue(Path(src).is_file(), src)
                    self.assertNotIn(to, frms)

    def test_every_custom_shader_is_swapped_in(self):
        for folder in profile_folders():
            named = {
                Path(src).resolve() for _, src in o2n_shbuild.profile_swaps(str(folder)).values()
            }
            for src in sorted(folder.glob("custom_shaders/*.glsl")):
                with self.subTest(source=str(src.relative_to(REPO))):
                    self.assertIn(src.resolve(), named)

    def test_film_effect_swap(self):
        swaps = o2n_shbuild.profile_swaps(str(FILM_PROFILE))
        self.assertIn(FILM_TO, swaps)
        self.assertEqual(swaps[FILM_TO][0], [FILM_FROM])


@unittest.skipUnless(UAM.is_file(), "uam not built (make shader-tools)")
class CustomShaderCompileTest(unittest.TestCase):
    def test_custom_shaders_compile_without_local_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in profile_folders():
                for src in sorted(folder.glob("custom_shaders/*.glsl")):
                    with self.subTest(source=str(src.relative_to(REPO))):
                        out = Path(tmp) / (src.stem + ".dksh")
                        r = compile_glsl(src, out)
                        self.assertEqual(r.returncode, 0, r.stderr)
                        _gprs, c1_size, scratch = program_header(out.read_bytes())
                        self.assertEqual(scratch, 0)
                        self.assertEqual(c1_size, 0)

    def test_film_replacement_keeps_full_occupancy(self):
        src = FILM_PROFILE / "custom_shaders" / (FILM_TO + ".glsl")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "film.dksh"
            r = compile_glsl(src, out)
            self.assertEqual(r.returncode, 0, r.stderr)
            gprs, _c1_size, _scratch = program_header(out.read_bytes())
            self.assertLessEqual(gprs, FILM_MAX_GPRS)


if __name__ == "__main__":
    unittest.main()
