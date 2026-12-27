import struct
import unittest

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shpack


def handle(o0: int, o1: int, kind: int) -> int:
    return o0 | o1 << 14 | kind << 28


def banks(tex_bank: int, samp_bank: int) -> int:
    return tex_bank | (samp_bank + 1) << 16


def texture(binding: int, cbuf_slot: int, h: int, array: int = 1) -> dict:
    return {
        "binding": binding,
        "type": "Texture2D",
        "cbuf_slot": cbuf_slot,
        "handle": h,
        "array": array,
    }


def image(binding: int, cbuf_slot: int, h: int) -> dict:
    return {"binding": binding, "type": "Image2D", "cbuf_slot": cbuf_slot, "handle": h}


def records(textures: list, images: list = ()) -> tuple:
    meta = {"stage": "ps", "textures": textures, "images": list(images)}
    body, skipped, dropped = o2n_shpack.entry(meta, b"")
    _, ncb, ntx, nim, nsb, _, nc2 = struct.unpack_from("<7Bx", body)
    at = 8 + 2 * (ncb + ntx + nim + nsb)
    recs = [struct.unpack_from("<2B2H", body, at + 6 * i) for i in range(nc2)]
    return recs, skipped, dropped


class UniformBufferTextureHandleTest(unittest.TestCase):
    def test_bank_3_texture_and_sampler_handles_become_a_uniform_slot_0_record(self):
        recs, skipped, _ = records([texture(0, banks(3, 3), handle(0, 2, 1))])
        self.assertEqual(recs, [(0, 0x81, 0, 8)])
        self.assertEqual(skipped, 0)

    def test_a_texture_word_alone_in_bank_4_names_uniform_slot_1(self):
        recs, skipped, _ = records([texture(3, banks(4, 4), handle(6, 0, 0))])
        self.assertEqual(recs, [(3, 0x84, 24, 0)])
        self.assertEqual(skipped, 0)

    def test_a_sampler_id_and_a_constant_sampler_keep_their_kind(self):
        recs, _, _ = records(
            [
                texture(1, banks(3, 3), handle(4, 10, 2)),
                texture(2, banks(3, 3), handle(8, 0x101, 3)),
            ]
        )
        self.assertEqual(recs, [(1, 0x82, 16, 40), (2, 0x83, 32, 0x101)])

    def test_a_bank_3_image_handle_becomes_an_image_record(self):
        recs, skipped, _ = records([], [image(1, 3, handle(4, 0, 0))])
        self.assertEqual(recs, [(1, 0xC0, 16, 0)])
        self.assertEqual(skipped, 0)

    def test_handles_the_runtime_cannot_bind_stay_unbound(self):
        refused = [
            texture(0, banks(3, 4), handle(0, 2, 1)),
            texture(1, banks(3, 3), handle(0, 2, 1), array=32),
            texture(2, banks(0, 0), handle(0, 0, 4)),
            texture(32, banks(3, 3), handle(0, 2, 1)),
            texture(3, banks(19, 19), handle(0, 0, 0)),
            texture(4, banks(3, 3), handle(0, 0, 4)),
        ]
        recs, skipped, _ = records(
            refused, [image(8, 3, handle(0, 0, 0)), image(0, 3, handle(0, 2, 1))]
        )
        self.assertEqual(recs, [])
        self.assertEqual(skipped, 8)

    def test_records_past_the_runtimes_32_are_dropped(self):
        many = [texture(b, banks(3, 3), handle(2 * b, 0, 0)) for b in range(32)]
        recs, _, dropped = records(many, [image(0, 3, handle(70, 0, 0))])
        self.assertEqual(len(recs), 32)
        self.assertEqual(recs[-1], (31, 0x80, 248, 0))
        self.assertEqual(dropped, 1)

    def test_bank_2_records_keep_their_old_kind(self):
        recs, _, _ = records([texture(0, -1, handle(0x168 // 4, 0x568 // 4, 1))])
        self.assertEqual(recs, [(0, 1, 0x168, 0x568)])


if __name__ == "__main__":
    unittest.main()
