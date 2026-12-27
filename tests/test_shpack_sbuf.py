import unittest

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shpack


def entry(cb_slot: int, cb_offset: int) -> dict:
    return {"binding": 0, "slot": 0, "cb_slot": cb_slot, "cb_offset": cb_offset}


class StorageDescriptorInUniformSlot0Test(unittest.TestCase):
    def test_descriptors_in_bank_3_map_to_their_word_pair(self):
        cases = {("cs", 0): 0xC0, ("cs", 4): 0xC2, ("cs", 8): 0xC4, ("ps", 2): 0xC1}
        cases.update({("vs", 100): 0xF2, ("ps", 124): 0xFE})
        for (stage, offset), slot in cases.items():
            with self.subTest(stage=stage, offset=offset):
                self.assertEqual(o2n_shpack.sbuf_slot(stage, entry(3, offset)), slot)

    def test_bank_3_offsets_the_slot_byte_cannot_hold_stay_unbound(self):
        for offset in (126, 3, -2):
            with self.subTest(offset=offset):
                self.assertIsNone(o2n_shpack.sbuf_slot("cs", entry(3, offset)))

    def test_other_uniform_banks_stay_unbound(self):
        for bank in (4, 24):
            with self.subTest(bank=bank):
                self.assertIsNone(o2n_shpack.sbuf_slot("cs", entry(bank, 0)))

    def test_driver_table_raw_and_compute_uniform_table_keep_their_slots(self):
        self.assertEqual(o2n_shpack.sbuf_slot("cs", entry(0, 196)), 0)
        self.assertEqual(o2n_shpack.sbuf_slot("ps", entry(0, 324 + 8)), 2)
        self.assertEqual(o2n_shpack.sbuf_slot("cs", entry(255, 2)), 0x82)
        self.assertEqual(o2n_shpack.sbuf_slot("cs", entry(0, 136)), 0x41)


if __name__ == "__main__":
    unittest.main()
