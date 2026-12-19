import unittest

from tests.paths import add_tool_paths

add_tool_paths()

from o2n_nso import lz4_block


class Lz4BlockTest(unittest.TestCase):
    def test_lz4_literals_only(self):
        self.assertEqual(lz4_block(b"\x50hello", 5), b"hello")

    def test_lz4_with_match(self):
        self.assertEqual(lz4_block(b"\x32abc\x03\x00", 9), b"abcabcabc")


if __name__ == "__main__":
    unittest.main()
