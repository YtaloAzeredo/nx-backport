import collections
import os
import struct
import zlib
from typing import Iterator, NamedTuple

import o2n_oodle

TOC_MAGIC = b"-==--==--==--==-"
VERSIONS = range(3, 9)
CHUNK_SHADER_LIBRARY = 8
CHUNK_SHADER_CODE = 9
HEADER = struct.Struct("<16sBBHIIIIIIIIIQ16sBBHIQII40s")
BLOCK_ENTRY = 12
ENCRYPTED = 2
SIGNED = 4
INDEXED = 8
NO_ENTRY = 0xFFFFFFFF
SHADER_LIBRARY_VERSION = 1
LIBRARY_ARRAYS = (20, 20, 12, 8, 8, 16, 4)
GROUP_MASK = (1 << 30) - 1


def index_string(buf: bytes, at: int) -> tuple[str, int]:
    (n,) = struct.unpack_from("<i", buf, at)
    at += 4
    if n < 0:
        end = at - 2 * n
        if end > len(buf):
            raise ValueError("IoStore directory index cut short")
        return buf[at:end].decode("utf-16-le").rstrip("\0"), end
    if at + n > len(buf):
        raise ValueError("IoStore directory index cut short")
    return buf[at : at + n].decode("utf-8").rstrip("\0"), at + n


def read_index(buf: bytes) -> dict[str, int]:
    try:
        mount, at = index_string(buf, 0)
        (nd,) = struct.unpack_from("<i", buf, at)
        dirs = [struct.unpack_from("<4I", buf, at + 4 + 16 * i) for i in range(nd)]
        at += 4 + 16 * nd
        (nf,) = struct.unpack_from("<i", buf, at)
        files = [struct.unpack_from("<3I", buf, at + 4 + 12 * i) for i in range(nf)]
        at += 4 + 12 * nf
        (ns,) = struct.unpack_from("<i", buf, at)
        at += 4
        strings = []
        for _ in range(ns):
            text, at = index_string(buf, at)
            strings.append(text)
    except (struct.error, UnicodeError):
        raise ValueError("IoStore directory index is damaged") from None
    root = "/".join(part for part in mount.split("/") if part and part != "..")
    out: dict[str, int] = {}
    seen = set()
    todo = [(0, root)] if dirs else []
    while todo:
        di, prefix = todo.pop()
        if di >= len(dirs) or di in seen:
            raise ValueError("IoStore directory index is damaged")
        seen.add(di)
        name, child, _, first = dirs[di]
        path = prefix
        if name != NO_ENTRY:
            if name >= len(strings):
                raise ValueError("IoStore directory index is damaged")
            path = "%s/%s" % (prefix, strings[name]) if prefix else strings[name]
        f, steps = first, 0
        while f != NO_ENTRY:
            if f >= len(files) or files[f][0] >= len(strings) or steps > len(files):
                raise ValueError("IoStore directory index is damaged")
            leaf = strings[files[f][0]]
            out["%s/%s" % (path, leaf) if path else leaf] = files[f][2]
            f, steps = files[f][1], steps + 1
        c = child
        while c != NO_ENTRY:
            if c >= len(dirs):
                raise ValueError("IoStore directory index is damaged")
            todo.append((c, path))
            c = dirs[c][2]
    return out


def partition_paths(utoc: str, count: int) -> list[str]:
    base = os.path.splitext(utoc)[0]
    return [base + ".ucas"] + ["%s_s%d.ucas" % (base, n) for n in range(1, count)]


def patched(data: bytes, at: int, pieces: list[tuple[int, bytes]]) -> bytes:
    out = None
    for offset, piece in pieces:
        lo, hi = max(at, offset), min(at + len(data), offset + len(piece))
        if lo < hi:
            out = bytearray(data) if out is None else out
            out[lo - at : hi - at] = piece[lo - offset : hi - offset]
    return data if out is None else bytes(out)


class Container:
    def __init__(self, utoc: str, overlay: dict[str, list[tuple[int, bytes]]] | None = None):
        overlay = {os.path.normpath(k): v for k, v in (overlay or {}).items()}
        with open(utoc, "rb") as f:
            d = patched(f.read(), 0, overlay.get(os.path.normpath(utoc), []))
        if d[:16] != TOC_MAGIC:
            raise ValueError("not an IoStore table")
        if len(d) < HEADER.size:
            raise ValueError("IoStore table cut short")
        head = HEADER.unpack_from(d)
        version, header_size, entries, block_count, block_entry_size = head[1], *head[4:8]
        method_count, method_length, self.block_size, index_size = head[8:12]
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
        if flags & SIGNED and len(d) >= pos + 4:
            (hash_size,) = struct.unpack_from("<i", d, pos)
            pos += 4 + 2 * hash_size + 20 * block_count
        index_at, pos = pos, pos + (index_size if flags & INDEXED else 0)
        if len(d) < pos:
            raise ValueError("IoStore table cut short")
        self.ids_at, self.spans_at, self.blocks_at, self.names_at = (
            ids_at,
            spans_at,
            blocks_at,
            names_at,
        )
        self.method_length = method_length
        self.paths = read_index(d[index_at:pos]) if flags & INDEXED and index_size else {}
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
        self.overlays = []
        try:
            for path in partition_paths(utoc, max(1, partition_count)):
                if not os.path.isfile(path):
                    raise ValueError(
                        "IoStore container partition %s is missing" % os.path.basename(path)
                    )
                self.overlays.append(overlay.get(os.path.normpath(path), []))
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

    def span(self, index: int) -> tuple[int, int]:
        span = self.spans[10 * index : 10 * index + 10]
        return int.from_bytes(span[:5], "big"), int.from_bytes(span[5:], "big")

    def block_entry(self, i: int) -> tuple[int, int, int, int]:
        entry = self.blocks[BLOCK_ENTRY * i : BLOCK_ENTRY * (i + 1)]
        return (
            int.from_bytes(entry[:5], "little"),
            int.from_bytes(entry[5:8], "little"),
            int.from_bytes(entry[8:11], "little"),
            entry[11],
        )

    def raw_block(self, i: int) -> bytes:
        where, stored, _, _ = self.block_entry(i)
        part, at = divmod(where, self.partition_size)
        if part >= len(self.files):
            raise ValueError("IoStore chunk outside its blocks")
        f = self.files[part]
        f.seek(at)
        raw = f.read(stored)
        if len(raw) != stored:
            raise ValueError("IoStore chunk outside its blocks")
        return patched(raw, at, self.overlays[part])

    def read(self, index: int) -> bytes:
        offset, length = self.span(index)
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

    def raw_ranges(self, index: int, start: int, length: int) -> list[tuple[int, int, int]]:
        span = self.spans[10 * index : 10 * index + 10]
        if start < 0 or length <= 0 or start + length > int.from_bytes(span[5:], "big"):
            raise ValueError("bytes outside the IoStore chunk")
        offset = int.from_bytes(span[:5], "big") + start
        out: list[tuple[int, int, int]] = []
        while length:
            i, within = divmod(offset, self.block_size)
            if i >= self.block_count:
                raise ValueError("IoStore chunk outside its blocks")
            entry = self.blocks[BLOCK_ENTRY * i : BLOCK_ENTRY * (i + 1)]
            where = int.from_bytes(entry[:5], "little")
            stored = int.from_bytes(entry[5:8], "little")
            size = int.from_bytes(entry[8:11], "little")
            if entry[11] or stored != size:
                raise ValueError("IoStore block %d is compressed" % i)
            n = min(length, size - within)
            if n <= 0:
                raise ValueError("IoStore chunk outside its blocks")
            part, at = divmod(where, self.partition_size)
            at += within
            if out and out[-1][0] == part and out[-1][1] + out[-1][2] == at:
                out[-1] = (part, out[-1][1], out[-1][2] + n)
            else:
                out.append((part, at, n))
            offset += n
            length -= n
        return out

    def block(self, i: int) -> bytes:
        _, _, size, method = self.block_entry(i)
        name = ""
        if method:
            name = self.methods[method - 1] if method <= len(self.methods) else "#%d" % method
            if name.lower() not in ("oodle", "zlib"):
                raise ValueError(
                    "IoStore block compression %s (only Oodle and Zlib are read)" % name
                )
        raw = self.raw_block(i)
        if not method:
            if size > len(raw):
                raise ValueError("IoStore chunk outside its blocks")
            return raw[:size]
        if name.lower() == "zlib":
            z = zlib.decompressobj()
            try:
                out = z.decompress(raw)
            except zlib.error as e:
                raise ValueError("IoStore block %d: Zlib: %s" % (i, e)) from None
            if not z.eof or z.unused_data or len(out) != size:
                raise ValueError(
                    "IoStore block %d: Zlib stream of %d bytes does not end at %d bytes"
                    % (i, len(raw), size)
                )
            return out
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
