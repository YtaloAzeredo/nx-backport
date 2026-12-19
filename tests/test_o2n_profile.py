import tempfile
import unittest
from pathlib import Path

from tests.paths import add_tool_paths

add_tool_paths()

from o2n_profile import ProfileError, lines, perf_profile_value, title_name


class TitleNameTest(unittest.TestCase):
    def test_title_name_strips_symbols(self):
        self.assertEqual(title_name("Orbitals: Deluxe!", "orbitals"), "Orbitals Deluxe")

    def test_title_name_falls_back_to_folder(self):
        self.assertEqual(title_name("???", "orbitals"), "orbitals")


class PerfProfileTest(unittest.TestCase):
    def test_perf_profile_value_known_and_unknown(self):
        self.assertEqual(perf_profile_value("0x92220007"), "0x92220007")
        self.assertEqual(perf_profile_value("0X92220007"), "0x92220007")
        self.assertIsNone(perf_profile_value("0x12345678"))


class ProfileLinesTest(unittest.TestCase):
    def test_local_key_in_profile_ini_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "games" / "demo"
            folder.mkdir(parents=True)
            (folder / "profile.ini").write_text("name = Demo\nexefs = x\n")
            with self.assertRaises(ProfileError) as caught:
                lines(str(folder))
            self.assertIn("local.ini", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
