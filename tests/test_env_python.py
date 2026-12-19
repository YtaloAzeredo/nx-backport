import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO, make_tool_dir

TOOLS = ["bash", "dirname", "mkdir", "ln", "rm", "readlink", "uname", "cat"]


class EnvPythonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.repo = base / "repo copy"
        (self.repo / "scripts").mkdir(parents=True)
        for name in ("env.sh", "bootstrap.sh"):
            shutil.copy(REPO / "scripts" / name, self.repo / "scripts" / name)
        self.fake = base / "fake bin"
        self.fake.mkdir()
        self.tools = make_tool_dir(base / "tools", TOOLS)
        self.env = {"PATH": "%s:%s" % (self.fake, self.tools), "HOME": str(base)}

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, name, code):
        path = self.fake / name
        path.write_text("#!/bin/bash\nexit %d\n" % code)
        path.chmod(0o755)

    def run_bash(self, *args):
        return subprocess.run(
            [str(self.tools / "bash"), *args],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_picks_newest_python_when_default_is_old(self):
        self.stub("python3", 1)
        self.stub("python3.11", 0)
        self.stub("python3.12", 0)
        out = self.run_bash(
            "-c", "source scripts/env.sh; command -v python3; readlink external/pybin/python3"
        )
        lines = out.stdout.splitlines()
        self.assertEqual(len(lines), 2, out.stdout + out.stderr)
        self.assertTrue(lines[0].endswith("external/pybin/python3"), lines[0])
        self.assertEqual(lines[1], str(self.fake / "python3.12"))

    def test_keeps_default_python_when_new_enough(self):
        self.stub("python3", 0)
        self.stub("python3.12", 0)
        out = self.run_bash("-c", "source scripts/env.sh; command -v python3")
        self.assertEqual(out.stdout.strip(), str(self.fake / "python3"))
        self.assertFalse((self.repo / "external" / "pybin").exists())

    def test_sourcing_survives_without_new_python(self):
        self.stub("python3", 1)
        out = self.run_bash("-c", "source scripts/env.sh && echo sourced")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "sourced")
        self.assertFalse((self.repo / "external" / "pybin").exists())

    def test_bootstrap_refuses_old_python(self):
        self.stub("python3", 1)
        out = self.run_bash("scripts/bootstrap.sh")
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("Python 3.10 or newer is required", out.stderr)


if __name__ == "__main__":
    unittest.main()
