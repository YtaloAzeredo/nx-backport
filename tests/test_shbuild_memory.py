import subprocess
import sys
import unittest
from unittest import mock

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shbuild

SAMPLE = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               10000.
Pages active:                            200000.
Pages inactive:                           30000.
Pages speculative:                         5000.
Pages wired down:                         90000.
Pages purgeable:                           2000.
"""


class VmStatTest(unittest.TestCase):
    def test_vm_stat_available_counts_free_inactive_speculative(self):
        self.assertEqual(o2n_shbuild.vm_stat_available(SAMPLE), (10000 + 30000 + 5000) * 16384)

    def test_vm_stat_available_garbage(self):
        self.assertEqual(o2n_shbuild.vm_stat_available(""), 0)
        self.assertEqual(o2n_shbuild.vm_stat_available("nonsense"), 0)


class FreeMemoryDarwinTest(unittest.TestCase):
    def test_free_memory_on_darwin_uses_vm_stat(self):
        done = subprocess.CompletedProcess(["vm_stat"], 0, stdout=SAMPLE, stderr="")
        with mock.patch.object(sys, "platform", "darwin"):
            with mock.patch.object(subprocess, "run", return_value=done):
                self.assertEqual(o2n_shbuild.free_memory(), 737280000)

    def test_free_memory_without_vm_stat(self):
        with mock.patch.object(sys, "platform", "darwin"):
            with mock.patch.object(subprocess, "run", side_effect=FileNotFoundError("vm_stat")):
                self.assertEqual(o2n_shbuild.free_memory(), 0)


class CompileBudgetTest(unittest.TestCase):
    def test_compile_budget_leaves_2_gib(self):
        self.assertEqual(o2n_shbuild.compile_budget(6 << 30), 4 << 30)

    def test_compile_budget_low_memory_keeps_a_limit(self):
        self.assertEqual(o2n_shbuild.compile_budget(1 << 30), 1)
        self.assertEqual(o2n_shbuild.compile_budget(2 << 30), 1)

    def test_compile_budget_unknown_memory_has_no_limit(self):
        self.assertEqual(o2n_shbuild.compile_budget(0), 0)


if __name__ == "__main__":
    unittest.main()
