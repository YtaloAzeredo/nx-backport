import argparse
import os
import struct
import sys
import zlib
from array import array

MAGIC = b"O2NDRAW1"
TAG_REC = 1
TAG_PRESENT = 3
TAG_TEX = 4
REC_HEAD = 24
TEX_HEAD = 56
FLAGS = ((1, "finalized"), (2, "gone"), (4, "read failed"), (8, "left out"), (16, "drawn"))
RGBA8 = (0x25, 0x26, 0x27, 0x28, 0x37, 0x38, 0x6D, 0x6E, 0x6F, 0x70)
BGRA8 = (0x99, 0x9A, 0x9B, 0x9C)
DXGI = {
    0x41: 71,
    0x42: 71,
    0x43: 74,
    0x44: 77,
    0x45: 72,
    0x46: 72,
    0x47: 75,
    0x48: 78,
    0x49: 80,
    0x4A: 81,
    0x4B: 83,
    0x4C: 84,
    0x4D: 98,
    0x4E: 99,
    0x4F: 96,
    0x50: 95,
}
DDS_HEAD = 128
DDS_FLAGS = 0x1007 | 0x80000
DDS_CAPS = 0x1000
DDS_PIXELFORMAT = 76
DDS_FOURCC = 4
DX10_2D = 3


class Error(Exception):
    pass


def entries(data: bytes):
    if data[: len(MAGIC)] != MAGIC:
        raise Error("not a draw dump (no %s at its start)" % MAGIC.decode())
    at = len(MAGIC)
    while at + 8 <= len(data):
        tag, n = struct.unpack_from("<II", data, at)
        at += 8
        yield tag, data[at : at + n]
        at += n


def records(data: bytes) -> list[str]:
    lines = []
    for tag, body in entries(data):
        if tag == TAG_PRESENT:
            lines.append("present %d" % struct.unpack_from("<Q", body)[0])
        elif tag == TAG_REC:
            queue, _op, present, rec = struct.unpack_from("<IIQQ", body)
            text = body[REC_HEAD:].split(b"\0", 1)[0].decode("latin-1")
            lines.append("%d %d %d %s" % (queue, present, rec, text))
    return lines


def tone(x: float) -> int:
    x = max(0.0, x)
    x = x / (1.0 + x)
    return min(255, round(x ** (1 / 2.2) * 255))


def small_float(v: int, mantissa: int) -> float:
    e = v >> mantissa
    m = v & ((1 << mantissa) - 1)
    if e == 0:
        return m / (1 << mantissa) * 2.0**-14
    if e == 31:
        return 65504.0
    return (1 + m / (1 << mantissa)) * 2.0 ** (e - 15)


def to_rgb(fmt: int, n: int, data: bytes) -> bytes | None:
    out = bytearray(n * 3)
    if fmt in RGBA8:
        for c in range(3):
            out[c::3] = data[c : 4 * n : 4]
    elif fmt in BGRA8:
        for c in range(3):
            out[c::3] = data[2 - c : 4 * n : 4]
    elif fmt == 0x01:
        for c in range(3):
            out[c::3] = data[:n]
    elif fmt == 0x0D:
        out[0::3] = data[0 : 2 * n : 2]
        out[1::3] = data[1 : 2 * n : 2]
    elif fmt in (0x05, 0x11, 0x29):
        k = {0x05: 1, 0x11: 2, 0x29: 4}[fmt]
        v = struct.unpack("<%de" % (n * k), data[: 2 * n * k])
        for i in range(n):
            for c in range(min(k, 3)):
                out[3 * i + c] = tone(v[k * i + c])
            if k == 1:
                out[3 * i + 1] = out[3 * i + 2] = out[3 * i]
    elif fmt == 0x0A:
        v = array("f", data[: 4 * n])
        for i in range(n):
            out[3 * i] = out[3 * i + 1] = out[3 * i + 2] = tone(v[i])
    elif fmt == 0x3F:
        v = array("I", data[: 4 * n])
        for i in range(n):
            out[3 * i] = tone(small_float(v[i] & 0x7FF, 6))
            out[3 * i + 1] = tone(small_float((v[i] >> 11) & 0x7FF, 6))
            out[3 * i + 2] = tone(small_float(v[i] >> 22, 5))
    elif fmt == 0x3D:
        v = array("I", data[: 4 * n])
        for i in range(n):
            out[3 * i] = (v[i] & 0x3FF) >> 2
            out[3 * i + 1] = ((v[i] >> 10) & 0x3FF) >> 2
            out[3 * i + 2] = ((v[i] >> 20) & 0x3FF) >> 2
    else:
        return None
    return bytes(out)


def png(width: int, height: int, rgb: bytes) -> bytes:
    row = width * 3
    raw = b"".join(b"\0" + rgb[y * row : (y + 1) * row] for y in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    head = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", head)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


def dds(width: int, height: int, dxgi: int, blocks: bytes) -> bytes:
    head = bytearray(DDS_HEAD)
    struct.pack_into("<4sIIIIII", head, 0, b"DDS ", 124, DDS_FLAGS, height, width, len(blocks), 0)
    struct.pack_into("<I", head, 28, 1)
    struct.pack_into("<II4s", head, DDS_PIXELFORMAT, 32, DDS_FOURCC, b"DX10")
    struct.pack_into("<I", head, 108, DDS_CAPS)
    return bytes(head) + struct.pack("<IIIII", dxgi, DX10_2D, 0, 1, 0) + blocks


def flag_names(flags: int) -> str:
    return " ".join(name for bit, name in FLAGS if flags & bit)


def textures(data: bytes, dest: str, slots: set[int]) -> list[str]:
    os.makedirs(dest, exist_ok=True)
    lines = []
    k = 0
    for tag, body in entries(data):
        if tag != TAG_TEX:
            continue
        k += 1
        slot, w, rows, h, fmt, bw, bh, bpb, _fw, _fh, flags, _z, gpu = struct.unpack_from(
            "<12IQ", body
        )
        texels = body[TEX_HEAD:]
        words = ["%03d slot %d %dx%d fmt 0x%02x rows %d" % (k, slot, w, h, fmt, rows)]
        if flags:
            words.append(flag_names(flags))
        words.append("gpu 0x%x" % gpu)
        lines.append(" ".join(words))
        if not rows or (slots and slot not in slots):
            continue
        name = "%03d-slot%d-%dx%d-fmt%02x" % (k, slot, w, rows, fmt)
        if flags & 16:
            name += "-drawn"
        if fmt in DXGI:
            out, path = dds(w, rows, DXGI[fmt], texels), name + ".dds"
        elif bw == 1 and bh == 1 and (rgb := to_rgb(fmt, w * rows, texels)) is not None:
            out, path = png(w, rows, rgb), name + ".png"
        else:
            out, path = texels, name + ".bin"
        with open(os.path.join(dest, path), "wb") as f:
            f.write(out)
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Reads a runtime draw dump (logs/draw-dump.bin): its records as text, or "
        "the textures it read back as PNG (colour formats), DDS (block-compressed) or raw "
        "bytes."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("records", help="print the records and presents in order")
    r.add_argument("dump")
    t = sub.add_parser("textures", help="write the textures read back into a folder")
    t.add_argument("dump")
    t.add_argument("dest")
    t.add_argument("--slot", type=int, action="append", default=[], help="only this slot")
    a = ap.parse_args(argv)
    try:
        with open(a.dump, "rb") as f:
            data = f.read()
        lines = records(data) if a.cmd == "records" else textures(data, a.dest, set(a.slot))
    except (Error, OSError) as e:
        print("o2n_drawdump: %s" % e, file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
