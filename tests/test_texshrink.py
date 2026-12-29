import random
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import NamedTuple

from tests.paths import REPO, add_tool_paths
from tests.test_rewrite_words import host_cc

add_tool_paths()

import o2n_texshrink

TEXTURE_2D = 0x5B93BCA796D1FA6F
BGRA8 = "PF_B8G8R8A8"
NAMES = ["None", "T_Test", BGRA8, "PF_R8G8B8A8", "PF_DXT5"]
COOKED = bytes(4) + bytes.fromhex("050005000100000001000000")
PACKED = (1 << 30) | 1
FLAGS = 0x48
SUMMARY = 60
TILE = {8: 0, 12: 1, 16: 1, 24: 2, 32: 2, 64: 3, 128: 4}
HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "o2n/blocklinear.h"
#include "o2n/texhalf.h"

int main(int argc, char **argv)
{
    if (argc != 7) {
        return 2;
    }
    uint32_t w = (uint32_t)atoi(argv[3]), h = (uint32_t)atoi(argv[4]);
    uint32_t th = (uint32_t)atoi(argv[5]);
    O2nHalf p = {w, h, th, o2n_bl_level_tile_h(th, h / 2), atoi(argv[6]) != 0, true};
    size_t n = o2n_half_src_bytes(&p), m = o2n_half_dst_bytes(&p);
    uint8_t *src = malloc(n), *dst = calloc(1, m), *lin = malloc((size_t)w * h);
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(src, 1, n, f) != n) {
        return 3;
    }
    fclose(f);
    o2n_half_init();
    o2n_half_fill(src, dst, &p);
    o2n_bl_read(dst, w / 2 * 4, p.dst_tile_h, 0, 0, w / 2 * 4, h / 2, lin);
    f = fopen(argv[2], "wb");
    fwrite(lin, 1, (size_t)w * h, f);
    fclose(f);
    return 0;
}
"""


class Layout(NamedTuple):
    header_size: int
    export_entry: int
    bulk_entry: int
    skip_at: int
    ext_at: int
    payload_at: int
    mip_at: int


def noise(n: int, seed: int) -> bytes:
    return random.Random(seed).randbytes(n)


def gob_offset(x: int, y: int) -> int:
    o = (x & 0x20) << 3 | (y & 6) << 5 | (x & 0x10) << 1 | (y & 1) << 4 | (x & 0xF)
    return (o & ~0x60) | (o & 0x20) << 1 | (o & 0x40) >> 1


def tiled_offset(x: int, y: int, width_bytes: int, tile_h: int) -> int:
    rows = 8 << tile_h
    block = (y // rows) * -(-width_bytes // 64) + x // 64
    return (block << (9 + tile_h)) + (y % rows) // 8 * 512 + gob_offset(x % 64, y % 8)


def tiled_size(width_bytes: int, height: int, tile_h: int) -> int:
    rows = 8 << tile_h
    return -(-height // rows) * -(-width_bytes // 64) << (9 + tile_h)


def tile(pixels: bytes, width: int, height: int, tile_h: int) -> bytes:
    wb = 4 * width
    out = bytearray(tiled_size(wb, height, tile_h))
    for y in range(height):
        for x in range(0, wb, 16):
            n = min(16, wb - x)
            at = tiled_offset(x, y, wb, tile_h)
            out[at : at + n] = pixels[y * wb + x : y * wb + x + n]
    return bytes(out)


def name_batch(names: list[str]) -> bytes:
    raw = [name.encode() for name in names]
    out = struct.pack("<IIQ", len(raw), sum(len(r) for r in raw), 0xC1640000)
    out += bytes(8 * len(raw)) + b"".join(struct.pack(">H", len(r)) for r in raw)
    return out + b"".join(raw)


def unversioned(values: dict[int, bytes], zeroes: bool = False) -> bytes:
    runs: list[list[int]] = []
    for i in sorted(values):
        if runs and runs[-1][0] + runs[-1][1] == i:
            runs[-1][1] += 1
        else:
            runs.append([i, 1])
    head, at = [], 0
    for start, count in runs:
        head.append((start - at) | count << 9 | (0x80 if zeroes else 0))
        at = start + count
    head[-1] |= 0x100
    out = b"".join(struct.pack("<H", v) for v in head)
    return out + (b"\0" if zeroes else b"") + b"".join(values[i] for i in sorted(values))


def fstring(text: str) -> bytes:
    raw = text.encode() + b"\0"
    return struct.pack("<i", len(raw)) + raw


def texture_package(
    width: int,
    height: int,
    pixels: bytes | None = None,
    *,
    fmt: str = BGRA8,
    srgb: int | None = None,
    mips: int = 1,
    flags: int = FLAGS,
    packed: int = PACKED,
    ext: int | None = None,
    values: dict[int, bytes] | None = None,
    zeroes: bool = False,
    class_index: int = TEXTURE_2D,
    payload: bytes | None = None,
    mip_size: tuple[int, int] | None = None,
) -> tuple[bytes, Layout]:
    tile_h = TILE[height]
    if payload is None:
        if pixels is None:
            pixels = noise(4 * width * height, width * height)
        payload = tile(pixels, width, height, tile_h)
    if values is None:
        values = {4: struct.pack("<ii", width, height), 5: bytes(range(16)), 8: b"\7", 15: b"\x10"}
        if srgb is not None:
            values[19] = bytes([srgb])
    data = bytearray(unversioned(values, zeroes) + COOKED + struct.pack("<II", NAMES.index(fmt), 0))
    skip_at = len(data)
    data += bytes(8 + 16) + struct.pack("<iiI", width, height, packed) + fstring(fmt)
    ext_at = len(data)
    data += struct.pack("<IIiii", 0x10000 | tile_h if ext is None else ext, 0, 0, mips, 0)
    payload_at = len(data)
    data += payload
    mip_at = len(data)
    data += struct.pack("<iiiI", *(mip_size or (width, height)), 1, 0)
    struct.pack_into("<q", data, skip_at, len(data) - skip_at)
    data += struct.pack("<II", 0, 0)
    batch = name_batch(NAMES)
    bulk = struct.pack("<qqqI4x", payload_at, -1, len(payload), flags)
    hashes_at = SUMMARY + len(batch) + 16 + len(bulk)
    exports_at = hashes_at + 16
    end = exports_at + 72 + 8
    offsets = (hashes_at, hashes_at + 8, exports_at, exports_at + 72) + (end,) * 5
    summary = struct.pack("<6I", 0, end, 1, 0, 0x80000000, end) + struct.pack("<9i", *offsets)
    entry = struct.pack("<QQIIQQQQQIB3x", 0, len(data), 1, 0, 0, class_index, 0, 0, 0x1234, 7, 0)
    header = summary + batch + struct.pack("<qq", 0, len(bulk)) + bulk
    header += struct.pack("<QQ", 0xAB, 0xCD) + entry + struct.pack("<II", 0, 1)
    if len(header) != end:
        raise AssertionError("package header of %d bytes, not %d" % (len(header), end))
    layout = Layout(
        end,
        exports_at,
        SUMMARY + len(batch) + 16,
        end + skip_at,
        end + ext_at,
        end + payload_at,
        end + mip_at,
    )
    return header + bytes(data), layout


def pixel(b: int, g: int, r: int, a: int) -> bytes:
    return bytes((b, g, r, a))


class TileTest(unittest.TestCase):
    def test_tile_height_follows_the_rows(self):
        for rows, tile_h in TILE.items():
            with self.subTest(rows=rows):
                self.assertEqual(o2n_texshrink.pick_tile(rows), tile_h)
        self.assertEqual(o2n_texshrink.pick_tile(720), 4)
        self.assertEqual(o2n_texshrink.pick_tile(4096), 4)
        self.assertEqual(o2n_texshrink.tiled_size(160, 24, 2), 6144)

    def test_untile_reads_switch2_gobs(self):
        for width, height in ((64, 32), (128, 64), (40, 24), (20, 12)):
            with self.subTest(size=(width, height)):
                pixels = noise(4 * width * height, width)
                tile_h = TILE[height]
                tiled = tile(pixels, width, height, tile_h)
                self.assertEqual(o2n_texshrink.untile(tiled, width, height, tile_h), pixels)
                self.assertEqual(o2n_texshrink.retile(pixels, width, height, tile_h), tiled)

    def test_retile_leaves_the_padding_zero(self):
        pixels = b"\xff" * (4 * 40 * 24)
        tiled = o2n_texshrink.retile(pixels, 40, 24, 2)
        self.assertEqual(len(tiled), 6144)
        self.assertEqual(tiled.count(0xFF), len(pixels))

    def test_wrong_sizes_are_refused(self):
        with self.assertRaisesRegex(o2n_texshrink.Error, "8191 bytes"):
            o2n_texshrink.untile(bytes(8191), 64, 32, 2)
        with self.assertRaisesRegex(o2n_texshrink.Error, "8 bytes"):
            o2n_texshrink.retile(bytes(8), 64, 32, 2)


class HalfTest(unittest.TestCase):
    def test_srgb_box_is_in_linear_light(self):
        cases = [
            ((0, 0, 0, 0), (255, 255, 255, 255), (0, 0, 0, 0), (255, 255, 255, 255), (188,) * 3),
            ((10,) * 4, (20,) * 4, (30,) * 4, (40,) * 4, (27,) * 3),
            ((200,) * 4, (200,) * 4, (200,) * 4, (0,) * 4, (176,) * 3),
        ]
        for a, b, c, d, rgb in cases:
            with self.subTest(rgb=rgb):
                image = pixel(*a) + pixel(*b) + pixel(*c) + pixel(*d)
                alpha = (a[3] + b[3] + c[3] + d[3] + 2) >> 2
                self.assertEqual(o2n_texshrink.half(image, 2, 2, True), bytes(rgb) + bytes([alpha]))

    def test_linear_box_rounds_half_up(self):
        image = (
            pixel(0, 1, 10, 0)
            + pixel(0, 2, 20, 255)
            + pixel(255, 3, 30, 0)
            + pixel(255, 4, 41, 255)
        )
        self.assertEqual(o2n_texshrink.half(image, 2, 2, False), bytes((128, 3, 25, 128)))

    def test_uniform_texels_stay(self):
        image = pixel(1, 2, 3, 4) * 16
        self.assertEqual(o2n_texshrink.half(image, 4, 4, True), pixel(1, 2, 3, 4) * 4)

    def test_box_takes_each_two_by_two(self):
        rows = [pixel(v, v, v, v) for v in (0, 4, 8, 12)]
        image = rows[0] + rows[1] + rows[2] + rows[3] + rows[0] * 2 + rows[2] * 2
        self.assertEqual(
            o2n_texshrink.half(image, 4, 2, False), pixel(*(1,) * 4) + pixel(*(9,) * 4)
        )

    def test_odd_sizes_are_refused(self):
        with self.assertRaisesRegex(o2n_texshrink.Error, "3x2"):
            o2n_texshrink.half(bytes(24), 3, 2, True)

    def test_matches_the_runtime_fill(self):
        cc = host_cc()
        if cc is None:
            self.skipTest("no host C compiler")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "texhalf"
            source = Path(tmp) / "texhalf_fill.c"
            source.write_text(HARNESS)
            build = subprocess.run(
                [
                    cc,
                    "-std=c11",
                    "-O1",
                    "-Wall",
                    "-Werror",
                    "-I",
                    str(REPO / "include"),
                    str(source),
                    str(REPO / "src/runtime/texhalf.c"),
                    "-o",
                    str(exe),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            for width, height, srgb in ((64, 32, True), (128, 64, True), (64, 32, False)):
                with self.subTest(size=(width, height), srgb=srgb):
                    pixels = noise(4 * width * height, width + srgb)
                    src, dst = Path(tmp) / "src.bin", Path(tmp) / "dst.bin"
                    src.write_bytes(tile(pixels, width, height, TILE[height]))
                    args = [str(exe), str(src), str(dst), str(width), str(height)]
                    run = subprocess.run(
                        args + [str(TILE[height]), str(int(srgb))], capture_output=True, timeout=60
                    )
                    self.assertEqual(run.returncode, 0, run.stderr)
                    want = dst.read_bytes()[: width * height]
                    self.assertEqual(o2n_texshrink.half(pixels, width, height, srgb), want)


class PackageTest(unittest.TestCase):
    def test_parse_reads_the_texture(self):
        data, layout = texture_package(64, 32)
        tex = o2n_texshrink.parse(data)
        self.assertEqual((tex.width, tex.height), (64, 32))
        self.assertEqual((tex.mip_width, tex.mip_height), (64, 32))
        self.assertEqual((tex.format, tex.srgb, tex.tile_h), (BGRA8, True, 2))
        self.assertEqual((tex.payload_at, tex.payload_size), (layout.payload_at, 8192))
        self.assertEqual(
            (tex.skip_at, tex.ext_at, tex.mip_at), (layout.skip_at, layout.ext_at, layout.mip_at)
        )
        self.assertEqual(
            (tex.export_entry, tex.bulk_entry), (layout.export_entry, layout.bulk_entry)
        )
        self.assertEqual(tex.header_size, layout.header_size)
        self.assertFalse(o2n_texshrink.parse(texture_package(64, 32, srgb=0)[0]).srgb)
        self.assertTrue(o2n_texshrink.parse(texture_package(64, 32, srgb=1)[0]).srgb)
        self.assertEqual(
            o2n_texshrink.parse(texture_package(64, 32, fmt="PF_R8G8B8A8")[0]).format, "PF_R8G8B8A8"
        )

    def test_shrink_halves_the_mip_and_keeps_the_platform_size(self):
        pixels = noise(4 * 64 * 32, 7)
        data, layout = texture_package(64, 32, pixels)
        new, old = o2n_texshrink.shrink(data)
        self.assertEqual(old, o2n_texshrink.parse(data))
        tex = o2n_texshrink.parse(new)
        self.assertEqual((tex.width, tex.height), (64, 32))
        self.assertEqual((tex.mip_width, tex.mip_height, tex.tile_h), (32, 16, 1))
        self.assertEqual(tex.payload_size, 2048)
        payload = new[tex.payload_at : tex.payload_at + tex.payload_size]
        self.assertEqual(payload, tile(o2n_texshrink.half(pixels, 64, 32, True), 32, 16, 1))
        self.assertEqual(len(new), len(data) - 8192 + 2048)
        export_size = struct.unpack_from("<Q", new, layout.export_entry + 8)[0]
        self.assertEqual(export_size, len(new) - layout.header_size)
        self.assertEqual(struct.unpack_from("<q", new, layout.bulk_entry + 16)[0], 2048)
        self.assertEqual(struct.unpack_from("<I", new, layout.ext_at)[0], 0x10001)
        skip = struct.unpack_from("<q", new, layout.skip_at)[0]
        self.assertEqual(new[layout.skip_at + skip :], bytes(8))
        self.assertEqual(struct.unpack_from("<iiiI", new, layout.payload_at + 2048), (32, 16, 1, 0))

    def test_shrink_changes_only_its_fields(self):
        data, layout = texture_package(64, 32)
        new, _ = o2n_texshrink.shrink(data)
        changed = {layout.export_entry + 8 + i for i in range(8)}
        changed |= {layout.bulk_entry + 16 + i for i in range(8)}
        changed |= {layout.skip_at + i for i in range(8)} | {layout.ext_at + i for i in range(4)}
        diff = {i for i in range(layout.payload_at) if data[i] != new[i]}
        self.assertLessEqual(diff, changed)
        self.assertGreater(len(diff), 0)
        tail = len(data) - layout.mip_at
        self.assertEqual(new[-tail + 8 :], data[-tail + 8 :])

    def test_linear_texture_takes_a_linear_box(self):
        pixels = noise(4 * 64 * 32, 9)
        new, _ = o2n_texshrink.shrink(texture_package(64, 32, pixels, srgb=0)[0])
        tex = o2n_texshrink.parse(new)
        payload = new[tex.payload_at : tex.payload_at + tex.payload_size]
        self.assertEqual(payload, tile(o2n_texshrink.half(pixels, 64, 32, False), 32, 16, 1))

    def test_padded_texture_shrinks(self):
        pixels = noise(4 * 40 * 24, 3)
        new, _ = o2n_texshrink.shrink(texture_package(40, 24, pixels)[0])
        tex = o2n_texshrink.parse(new)
        self.assertEqual((tex.mip_width, tex.mip_height, tex.tile_h), (20, 12, 1))
        payload = new[tex.payload_at : tex.payload_at + tex.payload_size]
        self.assertEqual(payload, tile(o2n_texshrink.half(pixels, 40, 24, True), 20, 12, 1))

    def test_textures_it_cannot_shrink(self):
        padded = bytearray(tile(noise(4 * 40 * 24, 3), 40, 24, 2))
        padded[1600] = 1
        cases = {
            "class": (texture_package(64, 32, class_index=1)[0], "Texture2D"),
            "mips": (texture_package(64, 32, mips=2)[0], "2 mips"),
            "flags": (texture_package(64, 32, flags=0x01)[0], "bulk data flags 0x1"),
            "format": (texture_package(64, 32, fmt="PF_DXT5")[0], "PF_DXT5"),
            "packed": (texture_package(64, 32, packed=PACKED | 1 << 29)[0], "PackedData"),
            "ext": (texture_package(64, 32, ext=0x10003)[0], "ExtData 0x10003"),
            "unpackaged": (texture_package(64, 32, ext=2)[0], "ExtData 0x2"),
            "zeroes": (texture_package(64, 32, zeroes=True)[0], "properties"),
            "property": (texture_package(64, 32, values={6: b"\0"})[0], "property 6"),
            "odd": (texture_package(63, 32)[0], "63x32"),
            "small": (texture_package(64, 32, mip_size=(32, 16))[0], "32x16"),
            "padding": (texture_package(40, 24, payload=bytes(padded))[0], "padding"),
            "cut": (texture_package(64, 32)[0][:-1], "cut short"),
            "tail": (texture_package(64, 32)[0] + b"\0", "end"),
            "short": (b"\0" * 40, "cut short"),
        }
        for name, (data, message) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(o2n_texshrink.Error, message):
                    o2n_texshrink.shrink(data)

    def test_a_shrunk_texture_is_not_shrunk_again(self):
        new, _ = o2n_texshrink.shrink(texture_package(64, 32)[0])
        with self.assertRaisesRegex(o2n_texshrink.Error, "32x16.*64x32"):
            o2n_texshrink.shrink(new)


class BlocksTest(unittest.TestCase):
    def test_identical_original_blocks_are_reused(self):
        same, other, flat = noise(64, 1), noise(64, 2), bytes(64)
        originals = [(1, b"oodle-other", other), (0, flat, flat), (1, b"oodle-same", same)]
        blocks = o2n_texshrink.encode_blocks(
            same + flat + noise(64, 3) + flat[:40], 64, originals, 2
        )
        self.assertEqual(blocks[0], o2n_texshrink.Block(1, b"oodle-same", 64, True))
        self.assertEqual(blocks[1], o2n_texshrink.Block(2, zlib.compress(flat, 9), 64, False))
        self.assertEqual(blocks[2], o2n_texshrink.Block(0, noise(64, 3), 64, False))
        self.assertEqual(blocks[3], o2n_texshrink.Block(2, zlib.compress(flat[:40], 9), 40, False))
        self.assertEqual(len(blocks), 4)

    def test_without_zlib_new_blocks_are_stored(self):
        blocks = o2n_texshrink.encode_blocks(bytes(100), 64, [], None)
        self.assertEqual(
            blocks,
            [
                o2n_texshrink.Block(0, bytes(64), 64, False),
                o2n_texshrink.Block(0, bytes(36), 36, False),
            ],
        )

    def test_place_aligns_each_block_and_shares_copies(self):
        a = o2n_texshrink.Block(1, b"a" * 20, 64, True)
        b = o2n_texshrink.Block(2, b"b" * 5, 64, False)
        c = o2n_texshrink.Block(0, b"c" * 3, 3, False)
        entries, data = o2n_texshrink.place_blocks([a, b, a, c, b], 1024, 2048)
        self.assertEqual(
            entries,
            [
                (1024, 20, 64, 1),
                (1056, 5, 64, 2),
                (1024, 20, 64, 1),
                (1072, 3, 3, 0),
                (1056, 5, 64, 2),
            ],
        )
        self.assertEqual(data, b"a" * 20 + bytes(12) + b"b" * 5 + bytes(11) + b"c" * 3)

    def test_place_refuses_a_region_too_small(self):
        blocks = [
            o2n_texshrink.Block(0, b"x" * 40, 40, False),
            o2n_texshrink.Block(0, b"y" * 40, 40, False),
        ]
        with self.assertRaisesRegex(o2n_texshrink.Error, "needs 88 bytes.*87"):
            o2n_texshrink.place_blocks(blocks, 0, 87)


if __name__ == "__main__":
    unittest.main()
