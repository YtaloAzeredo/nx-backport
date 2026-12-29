import struct
import sys
import zlib
from array import array
from typing import NamedTuple

TEXTURE_2D = 0x5B93BCA796D1FA6F
SUMMARY = 60
BULK_ENTRY = 32
EXPORT_ENTRY = 72
PLACEHOLDER = 16
FORMATS = ("PF_B8G8R8A8", "PF_R8G8B8A8")
INLINE = 0x40
SINGLE_USE = 0x08
FLAGS = (INLINE, INLINE | SINGLE_USE)
PACKED = (1 << 30) | 1
EXT_PACKAGED = 0x10000
TILE_MASK = 0xF
COOKED = bytes(4) + bytes.fromhex("050005000100000001000000")
ZERO_MASK = 0x80
LAST_FRAGMENT = 0x100
SRGB = 19
PROPERTY_SIZES = {2: 1, 3: 1, 4: 8, 5: 16, 7: 4, 8: 1, 15: 1, 16: 8, 17: 1, 19: 1, 31: 1}
GOB = 512
ALIGN = 16
ZLIB_LEVEL = 9
K_SRGB_LIN = (
    0,
    20,
    40,
    60,
    80,
    99,
    119,
    139,
    159,
    179,
    199,
    219,
    241,
    264,
    288,
    313,
    340,
    367,
    396,
    427,
    458,
    491,
    526,
    562,
    599,
    637,
    677,
    718,
    761,
    805,
    851,
    898,
    947,
    997,
    1048,
    1101,
    1156,
    1212,
    1270,
    1330,
    1391,
    1453,
    1517,
    1583,
    1651,
    1720,
    1790,
    1863,
    1937,
    2013,
    2090,
    2170,
    2250,
    2333,
    2418,
    2504,
    2592,
    2681,
    2773,
    2866,
    2961,
    3058,
    3157,
    3258,
    3360,
    3464,
    3570,
    3678,
    3788,
    3900,
    4014,
    4129,
    4247,
    4366,
    4488,
    4611,
    4736,
    4864,
    4993,
    5124,
    5257,
    5392,
    5530,
    5669,
    5810,
    5953,
    6099,
    6246,
    6395,
    6547,
    6700,
    6856,
    7014,
    7174,
    7335,
    7500,
    7666,
    7834,
    8004,
    8177,
    8352,
    8528,
    8708,
    8889,
    9072,
    9258,
    9445,
    9635,
    9828,
    10022,
    10219,
    10417,
    10619,
    10822,
    11028,
    11235,
    11446,
    11658,
    11873,
    12090,
    12309,
    12530,
    12754,
    12980,
    13209,
    13440,
    13673,
    13909,
    14146,
    14387,
    14629,
    14874,
    15122,
    15371,
    15623,
    15878,
    16135,
    16394,
    16656,
    16920,
    17187,
    17456,
    17727,
    18001,
    18277,
    18556,
    18837,
    19121,
    19407,
    19696,
    19987,
    20281,
    20577,
    20876,
    21177,
    21481,
    21787,
    22096,
    22407,
    22721,
    23038,
    23357,
    23678,
    24002,
    24329,
    24658,
    24990,
    25325,
    25662,
    26001,
    26344,
    26688,
    27036,
    27386,
    27739,
    28094,
    28452,
    28813,
    29176,
    29542,
    29911,
    30282,
    30656,
    31033,
    31412,
    31794,
    32179,
    32567,
    32957,
    33350,
    33745,
    34143,
    34544,
    34948,
    35355,
    35764,
    36176,
    36591,
    37008,
    37429,
    37852,
    38278,
    38706,
    39138,
    39572,
    40009,
    40449,
    40891,
    41337,
    41785,
    42236,
    42690,
    43147,
    43606,
    44069,
    44534,
    45002,
    45473,
    45947,
    46423,
    46903,
    47385,
    47871,
    48359,
    48850,
    49344,
    49841,
    50341,
    50844,
    51349,
    51858,
    52369,
    52884,
    53401,
    53921,
    54445,
    54971,
    55500,
    56032,
    56567,
    57105,
    57646,
    58190,
    58737,
    59287,
    59840,
    60396,
    60955,
    61517,
    62082,
    62650,
    63221,
    63795,
    64372,
    64952,
    65535,
)


class Error(Exception):
    pass


class Texture(NamedTuple):
    format: str
    srgb: bool
    width: int
    height: int
    mip_width: int
    mip_height: int
    tile_h: int
    ext: int
    header_size: int
    export_entry: int
    export_size: int
    bulk_entry: int
    skip_at: int
    skip: int
    ext_at: int
    payload_at: int
    payload_size: int
    mip_at: int


class Block(NamedTuple):
    method: int
    stored: bytes
    size: int
    reused: bool


def srgb_encoder() -> list[int]:
    k = K_SRGB_LIN

    def near(v: int) -> int:
        s = 0
        while s < 255 and 2 * v > k[s] + k[s + 1]:
            s += 1
        return s

    coarse = [near(i << 4) for i in range(4096)]
    out = []
    for v in range(1 << 16):
        s = coarse[v >> 4]
        up = k[s] + k[s + 1] if s < 255 else 0x20000
        out.append(s + (2 * v > up))
    return out


ENCODE = srgb_encoder()


def swap56(o: int) -> int:
    return (o & ~0x60) | (o & 0x20) << 1 | (o & 0x40) >> 1


def gob_runs() -> tuple[tuple[int, int, int], ...]:
    out = []
    for r in range(GOB // 16):
        o = swap56(r * 16)
        out.append(
            (r * 16, ((o >> 8) & 1) << 5 | ((o >> 5) & 1) << 4, ((o >> 6) & 3) << 1 | (o >> 4) & 1)
        )
    return tuple(out)


RUNS = gob_runs()


def pick_tile(rows: int) -> int:
    gobs = rows * 3 // 16
    return 4 if gobs >= 16 else 3 if gobs >= 8 else 2 if gobs >= 4 else 1 if gobs >= 2 else 0


def tiled_size(width_bytes: int, rows: int, tile_h: int) -> int:
    block_rows = 8 << tile_h
    return -(-rows // block_rows) * -(-width_bytes // 64) << (9 + tile_h)


def gobs(width_bytes: int, rows: int, tile_h: int):
    gobs_x = -(-width_bytes // 64)
    block_rows = 8 << tile_h
    for by in range(-(-rows // block_rows)):
        for bx in range(gobs_x):
            base = (by * gobs_x + bx) << (9 + tile_h)
            for g in range(1 << tile_h):
                y0 = by * block_rows + g * 8
                if y0 < rows:
                    yield base + g * GOB, bx * 64, y0


def runs_of(width_bytes: int, rows: int, at: int, x0: int, y0: int):
    if x0 + 64 <= width_bytes and y0 + 8 <= rows:
        for s, x, y in RUNS:
            yield at + s, (y0 + y) * width_bytes + x0 + x, 16
        return
    for s, x, y in RUNS:
        n = min(16, width_bytes - x0 - x)
        if n > 0 and y0 + y < rows:
            yield at + s, (y0 + y) * width_bytes + x0 + x, n


def untile(data: bytes, width: int, height: int, tile_h: int) -> bytes:
    wb = 4 * width
    want = tiled_size(wb, height, tile_h)
    if len(data) != want:
        raise Error(
            "tiled data of %d bytes, not the %d of %dx%d" % (len(data), want, width, height)
        )
    src = memoryview(data)
    out = bytearray(wb * height)
    for at, x0, y0 in gobs(wb, height, tile_h):
        for s, p, n in runs_of(wb, height, at, x0, y0):
            out[p : p + n] = src[s : s + n]
    return bytes(out)


def retile(pixels: bytes, width: int, height: int, tile_h: int) -> bytes:
    wb = 4 * width
    if len(pixels) != wb * height:
        raise Error(
            "%d bytes of pixels, not the %d of %dx%d" % (len(pixels), wb * height, width, height)
        )
    src = memoryview(pixels)
    out = bytearray(tiled_size(wb, height, tile_h))
    for at, x0, y0 in gobs(wb, height, tile_h):
        for s, p, n in runs_of(wb, height, at, x0, y0):
            out[s : s + n] = src[p : p + n]
    return bytes(out)


def half(pixels: bytes, width: int, height: int, srgb: bool) -> bytes:
    if width < 2 or height < 2 or width % 2 or height % 2:
        raise Error("%dx%d does not halve" % (width, height))
    if len(pixels) != 4 * width * height:
        raise Error(
            "%d bytes of pixels, not the %d of %dx%d"
            % (len(pixels), 4 * width * height, width, height)
        )
    px = array("I")
    px.frombytes(pixels)
    if sys.byteorder != "little":
        px.byteswap()
    nw, nh = width // 2, height // 2
    out = array("I", bytes(4 * nw * nh))
    lin, enc = K_SRGB_LIN, ENCODE
    for y in range(nh):
        top = px[2 * y * width : (2 * y + 1) * width]
        bottom = px[(2 * y + 1) * width : (2 * y + 2) * width]
        o = y * nw
        for x, (a, b, c, d) in enumerate(zip(top[0::2], top[1::2], bottom[0::2], bottom[1::2])):
            if a == b == c == d:
                out[o + x] = a
                continue
            alpha = ((a >> 24) + (b >> 24) + (c >> 24) + (d >> 24) + 2) >> 2
            if srgb:
                c0 = enc[(lin[a & 255] + lin[b & 255] + lin[c & 255] + lin[d & 255] + 2) >> 2]
                a, b, c, d = a >> 8, b >> 8, c >> 8, d >> 8
                c1 = enc[(lin[a & 255] + lin[b & 255] + lin[c & 255] + lin[d & 255] + 2) >> 2]
                a, b, c, d = a >> 8, b >> 8, c >> 8, d >> 8
                c2 = enc[(lin[a & 255] + lin[b & 255] + lin[c & 255] + lin[d & 255] + 2) >> 2]
            else:
                c0 = ((a & 255) + (b & 255) + (c & 255) + (d & 255) + 2) >> 2
                a, b, c, d = a >> 8, b >> 8, c >> 8, d >> 8
                c1 = ((a & 255) + (b & 255) + (c & 255) + (d & 255) + 2) >> 2
                a, b, c, d = a >> 8, b >> 8, c >> 8, d >> 8
                c2 = ((a & 255) + (b & 255) + (c & 255) + (d & 255) + 2) >> 2
            out[o + x] = alpha << 24 | c2 << 16 | c1 << 8 | c0
    if sys.byteorder != "little":
        out.byteswap()
    return out.tobytes()


def name_batch(data: bytes, at: int) -> tuple[list[str], int]:
    (count,) = struct.unpack_from("<I", data, at)
    at += 4
    if not count:
        return [], at
    size, _ = struct.unpack_from("<IQ", data, at)
    at += 12
    heads = data[at + 8 * count : at + 10 * count]
    pos, end = at + 10 * count, at + 10 * count + size
    if end > len(data):
        raise Error("the package is cut short")
    names = []
    for i in range(count):
        n = (heads[2 * i] & 0x7F) << 8 | heads[2 * i + 1]
        if heads[2 * i] & 0x80:
            names.append(data[pos : pos + 2 * n].decode("utf-16-le"))
            pos += 2 * n
        else:
            names.append(data[pos : pos + n].decode("latin-1"))
            pos += n
    if pos != end:
        raise Error("the package's names do not end where their batch says")
    return names, end


def properties(data: bytes, at: int) -> tuple[dict[int, bytes], int]:
    indices, i = [], 0
    while True:
        (v,) = struct.unpack_from("<H", data, at)
        at += 2
        if v & ZERO_MASK:
            raise Error("its properties have a zero mask (not read)")
        i += v & 0x7F
        indices += range(i, i + (v >> 9))
        i += v >> 9
        if v & LAST_FRAGMENT:
            break
    values = {}
    for i in indices:
        if i not in PROPERTY_SIZES:
            raise Error("its properties hold property %d (not read)" % i)
        values[i] = data[at : at + PROPERTY_SIZES[i]]
        at += PROPERTY_SIZES[i]
    return values, at


def read_texture(data: bytes) -> Texture:
    if len(data) < SUMMARY:
        raise Error("the package is cut short")
    versioned, header_size = struct.unpack_from("<II", data)
    if versioned:
        raise Error("the package has versioning info (not read)")
    offsets = struct.unpack_from("<9i", data, 24)
    names, at = name_batch(data, SUMMARY)
    (pad,) = struct.unpack_from("<q", data, at)
    at += 8 + pad
    (bulk_size,) = struct.unpack_from("<q", data, at)
    bulk_at = at + 8
    if bulk_size < 0 or bulk_size % BULK_ENTRY or bulk_at + bulk_size > header_size:
        raise Error("its bulk data map is damaged")
    exports = offsets[2]
    end = min([o for o in offsets if o > exports] + [header_size])
    count = (end - exports) // EXPORT_ENTRY
    offset, export_size, _, _, _, cls = struct.unpack_from("<QQIIQQ", data, exports)
    if count != 1 or cls != TEXTURE_2D:
        raise Error("not one Texture2D export (%d exports, the first of class 0x%x)" % (count, cls))
    if offset:
        raise Error("its export does not start its data")
    if header_size + export_size > len(data):
        raise Error("the package is cut short")
    if header_size + export_size < len(data):
        raise Error("the package does not end where its export does")
    values, at = properties(data, header_size)
    if data[at : at + len(COOKED)] != COOKED:
        raise Error("its properties are not followed by a cooked texture header")
    name, number = struct.unpack_from("<II", data, at + len(COOKED))
    if name >= len(names) or number:
        raise Error("its pixel format name is damaged")
    fmt = names[name]
    skip_at = at + len(COOKED) + 8
    (skip,) = struct.unpack_from("<q", data, skip_at)
    at = skip_at + 8
    if data[at : at + PLACEHOLDER] != bytes(PLACEHOLDER):
        raise Error("its platform data placeholder is not zero")
    width, height, packed, n = struct.unpack_from("<iiIi", data, at + PLACEHOLDER)
    at += PLACEHOLDER + 16
    text = data[at : at + n] if n > 0 else b""
    if text[-1:] != b"\0" or text[:-1].decode("latin-1") != fmt:
        raise Error("its pixel format %r does not match its name %s" % (text, fmt))
    at += n
    if fmt not in FORMATS:
        raise Error("pixel format %s (only %s)" % (fmt, ", ".join(FORMATS)))
    if packed != PACKED:
        raise Error(
            "PackedData 0x%x, not 0x%x (one slice, ExtData, no CPU copy)" % (packed, PACKED)
        )
    ext_at = at
    ext, tail_mips, _, mips, bulk_index = struct.unpack_from("<IIiii", data, at)
    at += 20
    if mips != 1:
        raise Error("%d mips (only one is read)" % mips)
    if tail_mips:
        raise Error("%d mips in its tail" % tail_mips)
    if not 0 <= bulk_index < bulk_size // BULK_ENTRY:
        raise Error("its mip has no bulk data entry")
    bulk_entry = bulk_at + BULK_ENTRY * bulk_index
    serial_offset, _, payload_size, flags = struct.unpack_from("<qqqI", data, bulk_entry)
    if flags not in FLAGS:
        raise Error("bulk data flags 0x%x, not an inline payload (0x40 or 0x48)" % flags)
    if header_size + serial_offset != at or payload_size < 0:
        raise Error("its payload is not where its bulk data map says")
    mip_at = at + payload_size
    mip_width, mip_height, depth, virtual, none, none_number = struct.unpack_from(
        "<iiiIII", data, mip_at
    )
    if mip_at + 24 != len(data):
        raise Error("its export does not end after its mip")
    if skip_at + skip != mip_at + 16 or none >= len(names) or names[none] != "None" or none_number:
        raise Error("its platform data does not end where its SkipOffset says")
    if depth != 1 or virtual:
        raise Error("its mip is %d deep, virtual %d (not read)" % (depth, virtual))
    tile_h = ext & TILE_MASK
    if ext != EXT_PACKAGED | tile_h:
        raise Error("ExtData 0x%x is not a packaged layout" % ext)
    want = tiled_size(4 * mip_width, mip_height, tile_h)
    if mip_width < 1 or mip_height < 1 or payload_size != want:
        raise Error(
            "its payload of %d bytes is not the %d of a %dx%d level with ExtData 0x%x"
            % (payload_size, want, mip_width, mip_height, ext)
        )
    if tile_h != pick_tile(mip_height):
        raise Error(
            "ExtData 0x%x is not the layout the cooker gives %d rows (0x%x)"
            % (ext, mip_height, EXT_PACKAGED | pick_tile(mip_height))
        )
    return Texture(
        fmt,
        values.get(SRGB, b"\1") != b"\0",
        width,
        height,
        mip_width,
        mip_height,
        tile_h,
        ext,
        header_size,
        exports,
        export_size,
        bulk_entry,
        skip_at,
        skip,
        ext_at,
        at,
        payload_size,
        mip_at,
    )


def parse(data: bytes) -> Texture:
    try:
        return read_texture(data)
    except (struct.error, UnicodeError):
        raise Error("the package is cut short or damaged") from None


def rebuild(data: bytes, tex: Texture, payload: bytes, width: int, height: int) -> bytes:
    delta = tex.payload_size - len(payload)
    out = bytearray(data[: tex.payload_at]) + payload + data[tex.mip_at :]
    struct.pack_into("<Q", out, tex.export_entry + 8, tex.export_size - delta)
    struct.pack_into("<q", out, tex.bulk_entry + 16, len(payload))
    struct.pack_into("<q", out, tex.skip_at, tex.skip - delta)
    struct.pack_into("<I", out, tex.ext_at, (tex.ext & ~TILE_MASK) | pick_tile(height))
    struct.pack_into("<ii", out, tex.payload_at + len(payload), width, height)
    return bytes(out)


def shrink(data: bytes) -> tuple[bytes, Texture]:
    tex = parse(data)
    w, h = tex.width, tex.height
    if (tex.mip_width, tex.mip_height) != (w, h):
        raise Error(
            "its mip is %dx%d and its platform data %dx%d (shrunk already?)"
            % (tex.mip_width, tex.mip_height, w, h)
        )
    if w < 2 or h < 2 or w % 2 or h % 2:
        raise Error("%dx%d does not halve" % (w, h))
    payload = data[tex.payload_at : tex.payload_at + tex.payload_size]
    pixels = untile(payload, w, h, tex.tile_h)
    if sum(payload) != sum(pixels):
        raise Error("its payload has data in the padding of its tiles")
    nw, nh = w // 2, h // 2
    small = retile(half(pixels, w, h, tex.srgb), nw, nh, pick_tile(nh))
    new = rebuild(data, tex, small, nw, nh)
    got = parse(new)
    if (got.width, got.height, got.mip_width, got.mip_height, got.payload_size) != (
        w,
        h,
        nw,
        nh,
        len(small),
    ):
        raise Error("the half-size package does not read back")
    return new, tex


def encode_blocks(
    data: bytes, block_size: int, originals: list[tuple[int, bytes, bytes]], zlib_method: int | None
) -> list[Block]:
    known: dict[bytes, tuple[int, bytes]] = {}
    for method, stored, plain in originals:
        if method:
            known.setdefault(plain, (method, stored))
    out = []
    for at in range(0, len(data), block_size):
        piece = data[at : at + block_size]
        hit = known.get(piece)
        if hit is not None:
            out.append(Block(hit[0], hit[1], len(piece), True))
            continue
        if zlib_method:
            packed = zlib.compress(piece, ZLIB_LEVEL)
            if len(packed) < len(piece):
                out.append(Block(zlib_method, packed, len(piece), False))
                continue
        out.append(Block(0, piece, len(piece), False))
    return out


def place_blocks(
    blocks: list[Block], start: int, end: int
) -> tuple[list[tuple[int, int, int, int]], bytes]:
    data = bytearray()
    where: dict[tuple[int, bytes], int] = {}
    entries = []
    for b in blocks:
        at = where.get((b.method, b.stored))
        if at is None:
            if data:
                data += bytes(-(start + len(data)) % ALIGN)
            at = start + len(data)
            data += b.stored
            where[(b.method, b.stored)] = at
        entries.append((at, len(b.stored), b.size, b.method))
    if start + len(data) > end:
        raise Error("needs %d bytes and has %d" % (len(data), end - start))
    return entries, bytes(data)
