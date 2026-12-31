import unittest

from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_profile

FOLDER = REPO / "games/orbitals"
GROUP = "bink_at"
DEFAULT = GROUP + ":game"
FRAME_MS = 1000 / 24
START_SITES = {
    "main+0x68f9af0": 0x51000508,
    "main+0x68fa28c": 0x51000508,
}
WAIT_START = "main+0x68fb204"
WAIT_STORE = "main+0x68fb208"
WAIT_BASE = "main+0x68fb210"
WAIT_WORDS = {
    WAIT_START: 0x2A0003F4,
    WAIT_STORE: 0xB9064660,
    WAIT_BASE: 0x51000508,
}
ADD_W0_W0 = 0x11000000
ADD_W20_W0 = 0x11000014
STR_W20_START = 0xB9064674
SUB_W8_W8_0 = 0x51000108


def options() -> list[list[str]]:
    return [
        line.split("=", 1)[1].split(None, 2)
        for _, line in o2n_profile.lines(str(FOLDER))
        if line.split("=", 1)[0].strip() == "option"
    ]


def patches() -> list[list[str]]:
    return [
        line.split("=", 1)[1].split(" #", 1)[0].split()
        for _, line in o2n_profile.lines(str(FOLDER))
        if line.split("=", 1)[0].strip() == "patch"
    ]


def add_imm(word: int, base: int) -> int:
    assert word & ~(0xFFF << 10) == base, "0x%08x" % word
    return (word >> 10) & 0xFFF


class BinkTimingTest(unittest.TestCase):
    def test_the_movie_picture_row_keeps_the_game_timing_by_default(self):
        row = {o[0]: o for o in options() if o[0].startswith(GROUP + ":")}
        self.assertEqual(sorted(row), [DEFAULT, GROUP + ":later", GROUP + ":sooner"])
        self.assertEqual(row[DEFAULT][1], "on")
        self.assertEqual(row[GROUP + ":later"][1], "off")
        self.assertEqual(row[GROUP + ":sooner"][1], "off")
        for name, (_, _, label) in row.items():
            with self.subTest(name=name):
                self.assertTrue(label.startswith("Movie picture: "), label)
        self.assertFalse([p for p in patches() if p[0] == "@" + DEFAULT])

    def test_each_choice_moves_every_movie_clock_start_by_the_same_time(self):
        all_patches = patches()
        sync_sites = {p[1] for p in all_patches if p[0] == "@bink_sync"}
        shifts = {}
        for choice in ("sooner", "later"):
            with self.subTest(choice=choice):
                mine = [p for p in all_patches if p[0] == "@%s:%s" % (GROUP, choice)]
                sites = {p[1]: (int(p[2], 16), int(p[3], 16)) for p in mine}
                self.assertEqual(len(sites), len(mine), mine)
                self.assertEqual(set(sites), set(START_SITES) | set(WAIT_WORDS))
                self.assertFalse(set(sites) & sync_sites)
                delta = set()
                for site, word in START_SITES.items():
                    old, new = sites[site]
                    self.assertEqual(old, word, site)
                    delta.add(add_imm(new, ADD_W0_W0))
                for site, word in WAIT_WORDS.items():
                    self.assertEqual(sites[site][0], word, site)
                delta.add(add_imm(sites[WAIT_START][1], ADD_W20_W0))
                self.assertEqual(sites[WAIT_STORE][1], STR_W20_START)
                self.assertEqual(sites[WAIT_BASE][1], SUB_W8_W8_0)
                self.assertEqual(len(delta), 1, delta)
                shifts[choice] = delta.pop() - FRAME_MS
                label = [o[2] for o in options() if o[0] == "%s:%s" % (GROUP, choice)][0]
                self.assertIn("%d ms %s" % (round(abs(shifts[choice])), choice), label)
        self.assertTrue(25 <= -shifts["sooner"] <= 35, shifts)
        self.assertTrue(25 <= shifts["later"] <= 35, shifts)


if __name__ == "__main__":
    unittest.main()
