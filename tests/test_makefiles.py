import unittest

from tests.paths import REPO

MAKEFILES = ["Makefile", "app/Makefile"]


class MakefilesTest(unittest.TestCase):
    def test_makefiles_use_no_file_function(self):
        for name in MAKEFILES:
            with self.subTest(makefile=name):
                text = (REPO / name).read_text()
                self.assertFalse("$(file " in text, "GNU Make 3.81 has no $(file ...)")


if __name__ == "__main__":
    unittest.main()
