import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO

HARNESS = REPO / "tests/c/rewrite_words.c"
REWRITE = REPO / "src/runtime/rewrite.c"


def host_cc() -> str | None:
    for name in ("cc", "clang", "gcc"):
        found = shutil.which(name)
        if found:
            return found
    return None


class RewriteWordsTest(unittest.TestCase):
    def test_scan_counts_the_patch_words_the_rewrite_uses(self):
        cc = host_cc()
        if cc is None:
            self.skipTest("no host C compiler")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "rewrite_words"
            build = subprocess.run(
                [
                    cc,
                    "-std=c11",
                    "-O1",
                    "-Wall",
                    "-Werror",
                    "-I",
                    str(REPO / "include"),
                    str(HARNESS),
                    str(REWRITE),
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
