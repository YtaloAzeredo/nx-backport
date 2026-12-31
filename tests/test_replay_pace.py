import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO
from tests.test_rewrite_words import host_cc

HARNESS = REPO / "tests/c/replay_pace.c"
REPLAY_PACE = REPO / "src/common/replay_pace.c"


class ReplayPaceTest(unittest.TestCase):
    def test_sync_park_list_split_and_bind_cache_control_frames(self):
        cc = host_cc()
        if cc is None:
            self.skipTest("no host C compiler")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "replay_pace"
            build = subprocess.run(
                [
                    cc,
                    "-std=c11",
                    "-O1",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-fsanitize=undefined",
                    "-fno-sanitize-recover=undefined",
                    "-I",
                    str(REPO / "include"),
                    str(HARNESS),
                    str(REPLAY_PACE),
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
