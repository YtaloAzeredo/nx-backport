import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO
from tests.test_rewrite_words import host_cc

HARNESS = REPO / "tests/c/ubo_words.c"
SOURCES = [REPO / "src/runtime/ubo_tex.c", REPO / "src/runtime/ubo_sbuf.c"]


class UboWordsTest(unittest.TestCase):
    def test_a_stage_copy_of_the_words_its_bindings_need_gives_the_same_handles(self):
        cc = host_cc()
        if cc is None:
            self.skipTest("no host C compiler")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "ubo_words"
            build = subprocess.run(
                [
                    cc,
                    "-std=c11",
                    "-O1",
                    "-Wall",
                    "-Werror",
                    "-fsanitize=undefined",
                    "-fno-sanitize-recover=undefined",
                    "-I",
                    str(REPO / "include"),
                    str(HARNESS),
                    *[str(s) for s in SOURCES],
                    "-o",
                    str(exe),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
