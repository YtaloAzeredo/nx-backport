import struct

TOC_MAGIC = b"-==--==--==--==-"
ONE_PARTITION = 2**64 - 1
NONE = 0xFFFFFFFF
INDEXED = 8
SIGNED = 4
MOUNT = "../../../"


def chunk_id(n: int, chunk_type: int) -> bytes:
    return struct.pack("<Q", n) + b"\0\0\0" + bytes([chunk_type])


def pattern(n: int, salt: int = 0) -> bytes:
    return bytes((i * 7 + salt) % 256 for i in range(n))


def write_container(
    path_base,
    chunks,
    version=8,
    block_size=0x10000,
    method="",
    partition_size=None,
    flags=None,
    seeds=0,
    no_perfect_hash=0,
    files=None,
    signed=False,
) -> str:
    offsets = []
    blocks = []
    virtual = 0
    for _, data in chunks:
        offsets.append((virtual, len(data)))
        for at in range(0, len(data), block_size):
            blocks.append(data[at : at + block_size])
        virtual += -(-len(data) // block_size) * block_size
    size = ONE_PARTITION if partition_size is None else partition_size
    parts = [bytearray()]
    entries = []
    method_index = 1 if method else 0
    for piece in blocks:
        stored = b"\xcc\x0a" + piece if method == "Oodle" else piece
        if partition_size is not None and len(parts[-1]) + len(stored) > partition_size:
            parts.append(bytearray())
        where = (len(parts) - 1) * (0 if partition_size is None else partition_size)
        entries.append((where + len(parts[-1]), len(stored), len(piece), method_index))
        parts[-1] += stored
    if flags is None:
        flags = (1 if method else 0) | (INDEXED if files else 0) | (SIGNED if signed else 0)
    names = [method] if method else []
    dir_index = directory_index(files) if files else b""
    header = struct.pack(
        "<16sBBHIIIIIIIIIQ16sBBHIQII40s",
        TOC_MAGIC,
        version,
        0,
        0,
        144,
        len(chunks),
        len(entries),
        12,
        len(names),
        32,
        block_size,
        len(dir_index),
        len(parts),
        0,
        bytes(16),
        flags,
        0,
        0,
        seeds,
        size,
        no_perfect_hash,
        0,
        bytes(40),
    )
    toc = bytearray(header)
    for cid, _ in chunks:
        toc += cid
    for off, length in offsets:
        toc += off.to_bytes(5, "big") + length.to_bytes(5, "big")
    if version >= 4:
        toc += b"\xee" * (4 * seeds)
    if version >= 5:
        toc += b"\xee" * (4 * no_perfect_hash)
    for off, stored, piece, index in entries:
        toc += off.to_bytes(5, "little") + stored.to_bytes(3, "little")
        toc += piece.to_bytes(3, "little") + bytes([index])
    for name in names:
        toc += name.encode().ljust(32, b"\0")
    if signed:
        toc += struct.pack("<i", 20) + b"\x5a" * (40 + 20 * len(entries))
    toc += dir_index
    utoc = "%s.utoc" % path_base
    with open(utoc, "wb") as f:
        f.write(toc)
    for n, data in enumerate(parts):
        name = "%s.ucas" % path_base if n == 0 else "%s_s%d.ucas" % (path_base, n)
        with open(name, "wb") as f:
            f.write(data)
    return utoc


def fstring(text: str) -> bytes:
    raw = text.encode() + b"\0"
    return struct.pack("<i", len(raw)) + raw


def directory_index(files) -> bytes:
    strings: list[str] = []
    dirs = [[NONE, NONE, NONE, NONE]]
    entries: list[list[int]] = []

    def name(text: str) -> int:
        if text not in strings:
            strings.append(text)
        return strings.index(text)

    def child(parent: int, text: str) -> int:
        at = dirs[parent][1]
        while at != NONE:
            if dirs[at][0] == name(text):
                return at
            at = dirs[at][2]
        dirs.append([name(text), NONE, dirs[parent][1], NONE])
        dirs[parent][1] = len(dirs) - 1
        return len(dirs) - 1

    for path, chunk in files:
        *folders, leaf = path.split("/")
        at = 0
        for folder in folders:
            at = child(at, folder)
        entries.append([name(leaf), dirs[at][3], chunk])
        dirs[at][3] = len(entries) - 1
    out = fstring(MOUNT) + struct.pack("<i", len(dirs))
    out += b"".join(struct.pack("<4I", *d) for d in dirs)
    out += struct.pack("<i", len(entries)) + b"".join(struct.pack("<3I", *e) for e in entries)
    return out + struct.pack("<i", len(strings)) + b"".join(fstring(t) for t in strings)


CTL_MAGIC = bytes.fromhex("34127698")
SPH_TYPE = {"vs": 1, "ps": 5}


def nvn2_shader(stage: str, salt: int) -> tuple[bytes, bytes]:
    code = bytearray(32)
    struct.pack_into("<I", code, 0, SPH_TYPE.get(stage, 0) << 10)
    struct.pack_into("<I", code, 16, salt)
    ctl = bytearray(0x60)
    ctl[0:8] = CTL_MAGIC + b"\xc9\0\0\0"
    struct.pack_into("<I", ctl, 0x30, len(ctl))
    struct.pack_into("<I", ctl, 0x44, len(code))
    if stage == "cs":
        ctl[0x56] = 5
    return bytes(ctl), bytes(code)


def shader_record(ctl, code, head=b"UE-HEADER") -> bytes:
    return (
        head
        + struct.pack("<I", len(code))
        + code
        + struct.pack("<I", len(ctl))
        + ctl
        + b"\x0e\0\0\0"
    )


def library_parts(groups, compressed):
    group_ids, shaders, entries, indices, chunks = [], [], [], [], []
    for g, records in enumerate(groups):
        cid = chunk_id(1000 + g, 9)
        body = bytearray()
        first = len(indices)
        for frequency, record in records:
            indices.append(len(shaders))
            shaders.append(frequency | (g << 4) | (len(body) << 34))
            body += record
        stored = b"\xcc\x0a" + bytes(body) if compressed else bytes(body)
        group_ids.append(cid)
        entries.append([first, len(records), len(body), len(stored)])
        chunks.append((cid, stored))
    return group_ids, shaders, entries, indices, chunks


def encode_library(group_ids, shaders, entries, indices, version=1) -> bytes:
    out = bytearray(struct.pack("<I", version))
    out += struct.pack("<i", 0)
    out += struct.pack("<i", len(shaders)) + bytes(20 * len(shaders))
    out += struct.pack("<i", len(group_ids)) + b"".join(group_ids)
    out += struct.pack("<i", 0)
    out += struct.pack("<i", len(shaders)) + b"".join(struct.pack("<Q", s) for s in shaders)
    out += struct.pack("<i", len(entries)) + b"".join(struct.pack("<4I", *e) for e in entries)
    out += struct.pack("<i", len(indices)) + b"".join(struct.pack("<I", i) for i in indices)
    return bytes(out)


def shader_library(groups, compressed) -> tuple[bytes, list[tuple[bytes, bytes]]]:
    group_ids, shaders, entries, indices, chunks = library_parts(groups, compressed)
    return encode_library(group_ids, shaders, entries, indices), chunks
