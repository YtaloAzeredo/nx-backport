import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.iostore_build import (
    chunk_id,
    nvn2_shader,
    shader_library,
    shader_record,
    write_container,
)
from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_oodle
import o2n_shextract

LABEL = "/Game/Content/Paks/game.utoc"


def groups(extra=()):
    return [
        [
            (3, shader_record(*nvn2_shader("ps", 1))),
            (5, shader_record(*nvn2_shader("cs", 2))),
            (3, shader_record(*nvn2_shader("ps", 1), head=b"OTHER-HEAD")),
        ],
        [(0, shader_record(*nvn2_shader("vs", 3)))] + list(extra),
    ]


class ShextractIoStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "a dump"
        self.exefs = self.root / "exefs"
        self.romfs = self.root / "romfs"
        self.paks = self.romfs / "Game" / "Content" / "Paks"
        self.out = Path(self.tmp.name) / "out dir"
        self.paks.mkdir(parents=True)
        self.exefs.mkdir()
        (self.exefs / "main").write_bytes(b"NSO0" + bytes(0xFC))
        (self.romfs / "loose.ucas").write_bytes(bytes(256))
        self.utoc = self.container(groups())

    def tearDown(self):
        self.tmp.cleanup()

    def container(self, library_groups, **kw):
        library, chunks = shader_library(library_groups, compressed=True)
        return write_container(
            str(self.paks / "game"), [(chunk_id(1, 8), library)] + chunks, method="Oodle", **kw
        )

    def found(self):
        found = o2n_shextract.Found(os.path.join(self.tmp.name, "part.bin"))
        o2n_shextract.iostore_shaders(self.utoc, LABEL, found)
        found.close()
        return found

    def test_iostore_shaders_finds_each_key(self):
        found = self.found()
        self.assertEqual(sorted(v[0] for v in found.index.values()), ["cs", "ps", "vs"])
        for v in found.index.values():
            self.assertTrue(v[4].startswith(LABEL + "#"))
        self.assertEqual(dict(found.skipped), {})

    def test_record_without_nvn2_is_counted(self):
        self.utoc = self.container(groups([(0, b"UE" * 40)]))
        found = self.found()
        self.assertEqual(found.skipped["invalid LSLGS shader bounds"], 1)
        self.assertEqual(len(found.index), 3)

    def test_record_with_glslc_bytes_keeps_its_shader(self):
        ctl, code = nvn2_shader("ps", 9)
        code = code[:20] + o2n_shextract.GLSLC_MAGIC + code[24:]
        self.utoc = self.container(groups([(3, shader_record(ctl, code))]))
        found = self.found()
        self.assertIn(o2n_shextract.shader_key(ctl, code), found.index)
        self.assertEqual(len(found.index), 4)

    def test_unreadable_container_is_a_skip_reason(self):
        self.utoc = self.container(groups(), version=9)
        found = self.found()
        self.assertEqual(found.index, {})
        self.assertEqual(
            dict(found.skipped), {"IoStore container version 9 (only 3 to 8 are read)": 1}
        )

    def test_iostore_partner(self):
        (self.paks / "game_s1.ucas").write_bytes(b"")
        self.assertEqual(o2n_shextract.iostore_partner(str(self.paks / "game.ucas")), self.utoc)
        self.assertEqual(o2n_shextract.iostore_partner(str(self.paks / "game_s1.ucas")), self.utoc)
        self.assertIsNone(o2n_shextract.iostore_partner(str(self.romfs / "loose.ucas")))

    def test_main_reads_utoc_and_skips_its_ucas(self):
        run = subprocess.run(
            [
                sys.executable,
                "-I",
                "tools/shaders/o2n_shextract.py",
                "-j",
                "2",
                str(self.exefs),
                str(self.romfs),
                str(self.out),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=300,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = (self.out / "shaders.tsv").read_text().splitlines()
        self.assertEqual(len(rows), 4)
        self.assertIn(LABEL + ": 3 shader(s)", run.stdout)
        self.assertIn("/loose.ucas: 0 shader(s)", run.stdout)
        self.assertNotIn("game.ucas", run.stdout)

    def test_main_needs_ooz_for_iostore(self):
        missing = os.path.join(self.tmp.name, "no ooz")
        argv = ["o2n_shextract.py", str(self.exefs), str(self.romfs), str(self.out)]
        with (
            mock.patch.object(o2n_oodle, "OOZ", missing),
            mock.patch.object(sys, "argv", argv),
            self.assertRaises(SystemExit) as cm,
        ):
            o2n_shextract.main()
        self.assertIn("make ooz", str(cm.exception.code))
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
