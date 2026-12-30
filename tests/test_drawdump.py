import io
import struct
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_drawdump

MAGIC = b"O2NDRAW1"
TAG_REC = 1
TAG_PRESENT = 3
TAG_TEX = 4
RGBA8 = 0x25
BGRA8 = 0x9A
RGBA16F = 0x29
BC7_SRGB = 0x4E
DRAWN = 16
LEFT_OUT = 8


def entry(tag: int, body: bytes) -> bytes:
    pad = (-len(body)) % 4
    return struct.pack("<II", tag, len(body) + pad) + body + bytes(pad)


def record(queue: int, op: int, present: int, rec: int, text: str) -> bytes:
    return entry(TAG_REC, struct.pack("<IIQQ", queue, op, present, rec) + text.encode() + b"\0")


def present(n: int) -> bytes:
    return entry(TAG_PRESENT, struct.pack("<Q", n))


def texture(slot, w, h, fmt, rows, data, block=(1, 1, 4), flags=0, gpu=0x500000000) -> bytes:
    bw, bh, bpb = block
    head = struct.pack("<12IQ", slot, w, rows, h, fmt, bw, bh, bpb, 0, 0, flags, 0, gpu)
    return entry(TAG_TEX, head + data)


def dump(*entries: bytes) -> bytes:
    return MAGIC + b"".join(entries)


def read_png(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at = 8
    width = height = 0
    idat = b""
    while at < len(data):
        n, kind = struct.unpack_from(">I4s", data, at)
        body = data[at + 8 : at + 8 + n]
        if kind == b"IHDR":
            width, height = struct.unpack_from(">II", body)
            assert body[8:10] == bytes([8, 2])
        elif kind == b"IDAT":
            idat += body
        at += 12 + n
    raw = zlib.decompress(idat)
    rows = []
    for y in range(height):
        line = raw[y * (width * 3 + 1) : (y + 1) * (width * 3 + 1)]
        assert line[0] == 0
        rows.append(line[1:])
    return width, height, b"".join(rows)


class DrawDumpTest(unittest.TestCase):
    def run_tool(self, data: bytes, *args: str) -> tuple[Path, str]:
        tmp = Path(tempfile.mkdtemp())
        path = tmp / "draw-dump.bin"
        path.write_bytes(data)
        out = io.StringIO()
        with redirect_stdout(out):
            rc = o2n_drawdump.main([args[0], str(path), *[str(tmp / a) for a in args[1:]]])
        self.assertEqual(rc, 0)
        return tmp, out.getvalue()

    def test_records_print_text_and_presents_in_order(self):
        data = dump(
            present(1615),
            record(1, 7, 1615, 2801290, "render targets: 1 colour: tex 493"),
            record(2, 9, 1615, 31398, "barrier: 1 0 0 0"),
        )
        _, out = self.run_tool(data, "records")
        self.assertEqual(
            out.splitlines(),
            [
                "present 1615",
                "1 1615 2801290 render targets: 1 colour: tex 493",
                "2 1615 31398 barrier: 1 0 0 0",
            ],
        )

    def test_rgba8_texture_becomes_png_of_its_rows(self):
        pixels = bytes([10, 20, 30, 255, 40, 50, 60, 255, 70, 80, 90, 0, 1, 2, 3, 4])
        data = dump(texture(461, 2, 2, RGBA8, 2, pixels, flags=DRAWN))
        tmp, out = self.run_tool(data, "textures", "png")
        files = sorted((tmp / "png").iterdir())
        self.assertEqual([f.name for f in files], ["001-slot461-2x2-fmt25-drawn.png"])
        w, h, rgb = read_png(files[0])
        self.assertEqual((w, h), (2, 2))
        self.assertEqual(rgb, bytes([10, 20, 30, 40, 50, 60, 70, 80, 90, 1, 2, 3]))
        self.assertIn("slot 461 2x2 fmt 0x25 rows 2 drawn", out)

    def test_bgra8_channels_are_swapped(self):
        data = dump(texture(493, 1, 1, BGRA8, 1, bytes([1, 2, 3, 4])))
        tmp, _ = self.run_tool(data, "textures", "png")
        _, _, rgb = read_png(next((tmp / "png").iterdir()))
        self.assertEqual(rgb, bytes([3, 2, 1]))

    def test_rgba16f_is_tone_mapped(self):
        half = struct.pack("<4e", 0.0, 1.0, 1000.0, 1.0)
        data = dump(texture(497, 1, 1, RGBA16F, 1, half, block=(1, 1, 8)))
        tmp, _ = self.run_tool(data, "textures", "png")
        _, _, rgb = read_png(next((tmp / "png").iterdir()))
        self.assertEqual(rgb[0], 0)
        self.assertEqual(rgb[1], o2n_drawdump.tone(1.0))
        self.assertGreater(rgb[2], 250)

    def test_block_compressed_texture_becomes_dds_with_its_blocks(self):
        blocks = bytes(range(32))
        data = dump(texture(385, 8, 4, BC7_SRGB, 4, blocks, block=(4, 4, 16)))
        tmp, _ = self.run_tool(data, "textures", "png")
        f = next((tmp / "png").iterdir())
        self.assertEqual(f.name, "001-slot385-8x4-fmt4e.dds")
        dds = f.read_bytes()
        self.assertEqual(dds[:4], b"DDS ")
        self.assertEqual(struct.unpack_from("<II", dds, 12), (4, 8))
        self.assertEqual(dds[84:88], b"DX10")
        self.assertEqual(struct.unpack_from("<I", dds, 128)[0], 99)
        self.assertEqual(dds[148:], blocks)

    def test_textures_without_rows_are_listed_and_not_written(self):
        data = dump(texture(480, 960, 540, BGRA8, 0, b"", flags=LEFT_OUT))
        tmp, out = self.run_tool(data, "textures", "png")
        self.assertEqual(list((tmp / "png").iterdir()), [])
        self.assertIn("slot 480 960x540 fmt 0x9a rows 0 left out", out)

    def test_a_file_without_the_magic_is_refused(self):
        tmp = Path(tempfile.mkdtemp())
        path = tmp / "x.bin"
        path.write_bytes(b"NOTADUMP")
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            rc = o2n_drawdump.main(["records", str(path)])
        self.assertEqual(rc, 1)
        self.assertIn("not a draw dump", err.getvalue())


if __name__ == "__main__":
    unittest.main()
