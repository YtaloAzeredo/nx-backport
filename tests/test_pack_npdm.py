import importlib.util
import json
import unittest

from tests.paths import REPO, add_tool_paths

add_tool_paths()

DEFAULT_SYSTEM_RESOURCE = 0x3000000
TITLE = 0x0100000000ABC000


def load_pack_game():
    spec = importlib.util.spec_from_file_location("pack_game", REPO / "scripts" / "pack-game.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PackNpdmTest(unittest.TestCase):
    def setUp(self):
        self.pack = load_pack_game()

    def npdm(self, **prof):
        base = {"folder": "somegame", "title_id": TITLE}
        base.update(prof)
        return self.pack.npdm_json(base)

    def test_npdm_keeps_the_default_system_resource(self):
        self.assertEqual(int(self.npdm()["system_resource_size"], 0), DEFAULT_SYSTEM_RESOURCE)

    def test_npdm_takes_the_profile_system_resource(self):
        npdm = self.npdm(system_resource_mib=24)
        self.assertEqual(int(npdm["system_resource_size"], 0), 24 << 20)
        self.assertEqual(int(npdm["program_id"], 0), TITLE)
        self.assertEqual(npdm["name"], "somegame")

    def test_system_resource_must_be_even_mib_in_range(self):
        for value in ("abc", "0", "3", "130", "-2"):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                self.pack.system_resource_mib(value)
        self.assertEqual(self.pack.system_resource_mib("24"), 24)

    def test_config_default_matches(self):
        with open(REPO / "config" / "game.npdm.json") as f:
            config = json.load(f)
        self.assertEqual(int(config["system_resource_size"], 0), DEFAULT_SYSTEM_RESOURCE)


if __name__ == "__main__":
    unittest.main()
