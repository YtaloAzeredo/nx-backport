import struct
import unittest

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shpack

ATTR_REMAP = 0x02
DKSH = b"DKSH-module"


def entry_parts(meta: dict) -> tuple:
    body, _, _ = o2n_shpack.entry(meta, DKSH)
    _, ncb, ntx, nim, nsb, flags, nc2, count = struct.unpack_from("<8B", body)
    at = 8 + 2 * (ncb + ntx + nim + nsb) + 6 * nc2
    pairs = [tuple(body[at + 2 * i : at + 2 * i + 2]) for i in range(count)]
    return body, flags, count, pairs


class AttributeRemapEntryTest(unittest.TestCase):
    def test_a_remapped_vertex_shader_carries_its_pairs_after_the_bank_2_records(self):
        body, flags, count, pairs = entry_parts({"stage": "vs", "attr_remap": [[16, 1], [20, 7]]})
        self.assertEqual(flags & ATTR_REMAP, ATTR_REMAP)
        self.assertEqual(count, 2)
        self.assertEqual(pairs, [(16, 1), (20, 7)])
        self.assertEqual(o2n_shpack.entry_dksh(body), DKSH)

    def test_a_shader_without_a_remap_keeps_the_old_layout(self):
        body, flags, count, _ = entry_parts({"stage": "vs"})
        self.assertEqual(flags & ATTR_REMAP, 0)
        self.assertEqual(count, 0)
        self.assertEqual(body, b"\0" * 8 + DKSH)

    def test_a_remap_the_runtime_cannot_apply_is_refused(self):
        for bad in ([[15, 1]], [[16, 16]], [[32, 1]], [[16, 1], [16, 2]], [[16, 1], [17, 1]]):
            with self.subTest(remap=bad), self.assertRaises(ValueError):
                o2n_shpack.entry({"stage": "vs", "attr_remap": bad}, DKSH)


if __name__ == "__main__":
    unittest.main()
