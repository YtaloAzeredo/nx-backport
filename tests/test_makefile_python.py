import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO, make_tool_dir


class MakefilePythonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.repo = base / "repo copy"
        self.repo.mkdir()
        shutil.copy(REPO / "Makefile", self.repo / "Makefile")
        self.fake = base / "fake bin"
        self.fake.mkdir()
        self.tools = make_tool_dir(base / "tools", ["make", "bash"])
        self.env = {"PATH": "%s:%s" % (self.fake, self.tools), "HOME": str(base)}
        self.stub(self.repo / "external" / "bin" / "ooz", "ooz")

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, path, word):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/bash\necho %s\n" % word)
        path.chmod(0o755)

    def test_make_test_uses_picked_python(self):
        self.stub(self.fake / "python3", "old-python")
        self.stub(self.repo / "external" / "pybin" / "python3", "picked-python")
        out = subprocess.run(
            [str(self.tools / "make"), "test"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertIn("picked-python", out.stdout, out.stdout + out.stderr)
        self.assertNotIn("old-python", out.stdout)


if __name__ == "__main__":
    unittest.main()
