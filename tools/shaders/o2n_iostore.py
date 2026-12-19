import collections
import os
import struct
from typing import Iterator, NamedTuple

import o2n_oodle

TOC_MAGIC = b"-==--==--==--==-"
VERSIONS = range(3, 9)
CHUNK_SHADER_LIBRARY = 8
CHUNK_SHADER_CODE = 9
HEADER = struct.Struct("<16sBBHIIIIIIIIIQ16sBBHIQII40s")
BLOCK_ENTRY = 12
ENCRYPTED = 2
SHADER_LIBRARY_VERSION = 1
LIBRARY_ARRAYS = (20, 20, 12, 8, 8, 16, 4)
GROUP_MASK = (1 << 30) - 1


def partition_paths(utoc: str, count: int) -> list[str]:
    base = os.path.splitext(utoc)[0]
    return [base + ".ucas"] + ["%s_s%d.ucas" % (base, n) for n in range(1, count)]


class Container:
    def __init__(self, utoc: str):
        with open(utoc, "rb") as f:
            d = f.read()
        if d[:16] != TOC_MAGIC:
            raise ValueError("not an IoStore table")
        if len(d) < HEADER.size:
            raise ValueError("IoStore table cut short")
        head = HEADER.unpack_from(d)
        version, header_size, entries, block_count, block_entry_size = head[1], *head[4:8]
        method_count, method_length, self.block_size = head[8:11]
        partition_count, flags, seeds = head[12], head[15], head[18]
        self.partition_size, no_perfect_hash = head[19], head[20]
        if version not in VERSIONS:
            raise ValueError("IoStore container version %d (only 3 to 8 are read)" % version)
        if flags & ENCRYPTED:
            raise ValueError("encrypted IoStore container")
        if block_entry_size != BLOCK_ENTRY or not self.block_size or not self.partition_size:
            raise ValueError("IoStore table of an unknown layout")
        pos = header_size
        ids_at, pos = pos, pos + 12 * entries
        spans_at, pos = pos, pos + 10 * entries
        if version >= 4:
            pos += 4 * seeds
        if version >= 5:
            pos += 4 * no_perfect_hash
        blocks_at, pos = pos, pos + BLOCK_ENTRY * block_count
        names_at, pos = pos, pos + method_length * method_count
        if len(d) < pos:
            raise ValueError("IoStore table cut short")
        self.chunk_ids = [d[ids_at + 12 * i : ids_at + 12 * i + 12] for i in range(entries)]
        self.spans = d[spans_at : spans_at + 10 * entries]
        self.blocks = d[blocks_at : blocks_at + BLOCK_ENTRY * block_count]
        self.block_count = block_count
        self.methods = [
            d[names_at + method_length * i : names_at + method_length * (i + 1)]
            .rstrip(b"\0")
            .decode("ascii", errors="replace")
            for i in range(method_count)
        ]
        self.indexes = {cid: i for i, cid in enumerate(self.chunk_ids)}
        self.files = []
        try:
            for path in partition_paths(utoc, max(1, partition_count)):
                if not os.path.isfile(path):
                    raise ValueError(
                        "IoStore container partition %s is missing" % os.path.basename(path)
                    )
                self.files.append(open(path, "rb"))
        except BaseException:
            self.close()
            raise

    def close(self):
        for f in self.files:
            f.close()
        self.files = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def chunks_of_type(self, chunk_type: int) -> list[int]:
        return [i for i, cid in enumerate(self.chunk_ids) if cid[11] == chunk_type]

    def index_of(self, chunk_id: bytes) -> int | None:
        return self.indexes.get(chunk_id)

    def read(self, index: int) -> bytes:
        span = self.spans[10 * index : 10 * index + 10]
        offset = int.from_bytes(span[:5], "big")
        length = int.from_bytes(span[5:], "big")
        if not length:
            return b""
        first = offset // self.block_size
        last = (offset + length - 1) // self.block_size
        if last >= self.block_count:
            raise ValueError("IoStore chunk outside its blocks")
        out = bytearray()
        for i in range(first, last + 1):
            out += self.block(i)
        start = offset - first * self.block_size
        data = bytes(out[start : start + length])
        if len(data) != length:
            raise ValueError("IoStore chunk outside its blocks")
        return data

    def block(self, i: int) -> bytes:
        entry = self.blocks[BLOCK_ENTRY * i : BLOCK_ENTRY * (i + 1)]
        where = int.from_bytes(entry[:5], "little")
        stored = int.from_bytes(entry[5:8], "little")
        size = int.from_bytes(entry[8:11], "little")
        method = entry[11]
        name = ""
        if method:
            name = self.methods[method - 1] if method <= len(self.methods) else "#%d" % method
            if name.lower() != "oodle":
                raise ValueError("IoStore block compression %s (only Oodle is read)" % name)
        part, at = divmod(where, self.partition_size)
        if part >= len(self.files):
            raise ValueError("IoStore chunk outside its blocks")
        f = self.files[part]
        f.seek(at)
        raw = f.read(stored)
        if len(raw) != stored:
            raise ValueError("IoStore chunk outside its blocks")
        if not method:
            if size > len(raw):
                raise ValueError("IoStore chunk outside its blocks")
            return raw[:size]
        try:
            return o2n_oodle.decompress(raw, size)
        except o2n_oodle.OodleError as e:
            raise ValueError("IoStore block %d: %s" % (i, e)) from None


class ShaderLibrary(NamedTuple):
    group_ids: list[bytes]
    shaders: list[int]
    groups: list[tuple[int, int, int, int]]
    indices: list[int]


def parse_shader_library(data: bytes) -> ShaderLibrary:
    short = "IoStore shader library does not end where its arrays do"
    if len(data) < 4:
        raise ValueError(short)
    (version,) = struct.unpack_from("<I", data)
    if version != SHADER_LIBRARY_VERSION:
        raise ValueError("IoStore shader library version %d (only 1 is read)" % version)
    pos = 4
    arrays = []
    for width in LIBRARY_ARRAYS:
        if pos + 4 > len(data):
            raise ValueError(short)
        (count,) = struct.unpack_from("<i", data, pos)
        pos += 4
        if count < 0 or pos + count * width > len(data):
            raise ValueError(short)
        arrays.append((data[pos : pos + count * width], count))
        pos += count * width
    if pos != len(data):
        raise ValueError(short)
    ids, shaders, groups, indices = arrays[2], arrays[4], arrays[5], arrays[6]
    library = ShaderLibrary(
        [ids[0][12 * i : 12 * i + 12] for i in range(ids[1])],
        list(struct.unpack("<%dQ" % shaders[1], shaders[0])),
        list(struct.iter_unpack("<4I", groups[0])),
        list(struct.unpack("<%dI" % indices[1], indices[0])),
    )
    if len(library.group_ids) != len(library.groups) or any(
        (s >> 4) & GROUP_MASK >= len(library.groups) for s in library.shaders
    ):
        raise ValueError("IoStore shader library entries point outside its groups")
    return library


def library_records(
    container: Container, library: ShaderLibrary
) -> Iterator[tuple[int, int, bytes] | str]:
    members = collections.defaultdict(list)
    for i, entry in enumerate(library.shaders):
        members[(entry >> 4) & GROUP_MASK].append((entry >> 34, i, entry & 0xF))
    for g, (first, count, size, packed) in enumerate(library.groups):
        index = container.index_of(library.group_ids[g])
        if index is None:
            yield "IoStore shader group missing from the container"
            continue
        try:
            data = container.read(index)
        except ValueError:
            yield "IoStore shader group not readable from the container"
            continue
        if len(data) != packed:
            yield "IoStore shader group size mismatch"
            continue
        if packed != size:
            try:
                data = o2n_oodle.decompress(data, size)
            except o2n_oodle.OodleError:
                yield "IoStore shader group Oodle decompression failed"
                continue
        group = sorted(members.get(g, []))
        offsets = [off for off, _, _ in group]
        if (
            len(group) != count
            or {i for _, i, _ in group} != set(library.indices[first : first + count])
            or (group and offsets[0] != 0)
            or len(set(offsets)) != len(offsets)
            or any(off >= size for off in offsets)
        ):
            yield "IoStore shader group entries disagree"
            continue
        for k, (off, i, frequency) in enumerate(group):
            end = offsets[k + 1] if k + 1 < len(group) else size
            yield i, frequency, data[off:end]
