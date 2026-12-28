import argparse
import hashlib
import os
import struct
import sys
from typing import NamedTuple

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shaders"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import o2n_iostore
import o2n_movies
import o2n_oodle
from o2n_shextract import UeReader

PAK_MAGIC = 0x5A6F12E1
PAK_VERSION = 11
FOOTER = 221
FOOTER_INFO = 17
METHODS = 5
METHOD_NAME = 32
ENTRY_HEADER = 53
BLOCK = 16
WIDE_ENTRY = 16
OFFSET_32 = 1 << 31
SIZE_32 = 1 << 30
STORED_32 = 1 << 29
ENCRYPTED = 1 << 22
BOM = b"\xef\xbb\xbf"
PROFILE_SUFFIX = " DeviceProfile"
CVAR = "+CVars="
SETTINGS = ("pak", "ini", "room")
OPTIONAL = ("utoc", "block")
EXPORT_BUNDLE_DATA = 1


class Error(Exception):
    pass


class Cvars(NamedTuple):
    pak: str
    ini: str
    room: list[str]
    edits: dict[str, dict[str, str]]
    utoc: str = ""
    block: list[str] = []


class Entry(NamedTuple):
    at: int
    length: int
    offset: int
    size: int
    stored: int
    method: int
    block_size: int
    blocks: tuple[int, ...]
    encrypted: bool

    @property
    def header(self) -> int:
        return ENTRY_HEADER + (4 + BLOCK * len(self.blocks) if self.method else 0)

    @property
    def end(self) -> int:
        return self.offset + self.header + self.stored


def read_cvars(path: str) -> Cvars:
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read().splitlines()
    except (OSError, UnicodeError) as e:
        raise Error("cannot read %s (%s)" % (path, e)) from None
    settings = {}
    edits = {}
    section = None
    for n, raw in enumerate(text, 1):
        line = raw.strip()
        at = "%s line %d" % (path, n)
        if not line or line[0] in "#;":
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if not section or section in edits:
                raise Error("%s: [%s] is empty or comes twice" % (at, section))
            edits[section] = {}
            continue
        if "=" not in line:
            what = "a setting = value" if section is None else "a cvar = value"
            raise Error("%s: not %s line" % (at, what))
        key, value = (s.strip() for s in line.split("=", 1))
        if section is None:
            if key not in SETTINGS + OPTIONAL or key in settings:
                raise Error(
                    "%s: %s is not a setting, or comes twice (before the first section: %s)"
                    % (at, key, ", ".join(SETTINGS + OPTIONAL))
                )
            settings[key] = value
            continue
        if not key or any(c.isspace() for c in key):
            raise Error("%s: %r is not a cvar name" % (at, key))
        if key.lower() in (k.lower() for k in edits[section]):
            raise Error("%s: %s is set twice in [%s]" % (at, key, section))
        edits[section][key] = value
    for key in SETTINGS:
        if not settings.get(key):
            raise Error("%s: no %s = line before the first section" % (path, key))
    utoc, block = settings.get("utoc", ""), settings.get("block", "").split()
    if bool(utoc) != bool(block):
        raise Error("%s: utoc = and block = come together, or not at all" % path)
    return Cvars(settings["pak"], settings["ini"], settings["room"].split(), edits, utoc, block)


def block_ranges(romfs: str, utoc: str, block: list[str]) -> list[dict]:
    toc_path = os.path.join(romfs, utoc)
    if not os.path.isfile(toc_path):
        raise Error("no %s in %s" % (utoc, romfs))
    try:
        c = o2n_iostore.Container(toc_path)
    except ValueError as e:
        raise Error("%s: %s" % (utoc, e)) from None
    with c, open(toc_path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        ranges = []
        for name in block:
            i = c.paths.get(name)
            if i is None:
                raise Error("%s is not in the index of %s" % (name, utoc))
            cid = c.chunk_ids[i]
            if cid[11] != EXPORT_BUNDLE_DATA:
                raise Error(
                    "%s is chunk %d of type %d in %s, not a package's data (type %d)"
                    % (name, i, cid[11], utoc, EXPORT_BUNDLE_DATA)
                )
            if c.index_of(cid[:11] + b"\0") is not None:
                raise Error("%s: %s has a chunk of type 0 already" % (utoc, name))
            at = c.ids_at + 12 * i + 11
            f.seek(at)
            ranges.append(
                {
                    "path": utoc,
                    "file_size": size,
                    "offset": at,
                    "data": b"\0",
                    "check": o2n_movies.fnv64(f.read(1)),
                    "name": name,
                    "chunk": i,
                }
            )
    return ranges


def edit_ini(text: str, edits: dict[str, dict[str, str]], name: str) -> tuple[str, list]:
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    heads = [i for i, ln in enumerate(lines) if ln.strip()[:1] == "[" and ln.strip()[-1:] == "]"]
    profiles = {}
    for n, start in enumerate(heads):
        head = lines[start].strip()[1:-1]
        if head.endswith(PROFILE_SUFFIX):
            end = heads[n + 1] if n + 1 < len(heads) else len(lines)
            profiles[head[: -len(PROFILE_SUFFIX)]] = (start, end)
    for section in edits:
        if section not in profiles:
            raise Error(
                "[%s] is not a device profile in %s (it has %s)"
                % (section, name, ", ".join(profiles) or "none")
            )
    changes = []
    added = {}
    for section, cvars in edits.items():
        start, end = profiles[section]
        wanted = {k.lower(): k for k in cvars}
        seen = set()
        last = start
        for i in range(start + 1, end):
            line = lines[i].strip()
            if line:
                last = i
            if not line.startswith(CVAR):
                continue
            key, _, old = line[len(CVAR) :].partition("=")
            k = wanted.get(key.lower())
            if k is None:
                continue
            lines[i] = "%s%s=%s" % (CVAR, k, cvars[k])
            seen.add(k)
            changes.append((section, k, old, cvars[k]))
        new = [k for k in cvars if k not in seen]
        added[last] = ["%s%s=%s" % (CVAR, k, cvars[k]) for k in new]
        changes += [(section, k, None, cvars[k]) for k in new]
    out = []
    for i, line in enumerate(lines):
        out.append(line)
        out += added.get(i, [])
    return newline.join(out), changes


def decode_entry(encoded: bytes, at: int) -> Entry:
    r = UeReader(encoded, at, len(encoded))
    (flags,) = r.unpack("<I")
    method = (flags >> 23) & 0x3F
    count = (flags >> 6) & 0xFFFF
    block_size = flags & 0x3F
    if block_size == 0x3F:
        (block_size,) = r.unpack("<I")
    else:
        block_size <<= 11
    (offset,) = r.unpack("<I" if flags & OFFSET_32 else "<Q")
    (size,) = r.unpack("<I" if flags & SIZE_32 else "<Q")
    stored = size
    if method:
        (stored,) = r.unpack("<I" if flags & STORED_32 else "<Q")
    encrypted = bool(flags & ENCRYPTED)
    blocks = ()
    if count == 1 and not encrypted:
        blocks = (stored,)
    elif count:
        blocks = r.unpack("<%dI" % count)
    return Entry(
        at, r.pos - at, offset, size, stored, method, block_size or size, blocks, encrypted
    )


class Pak:
    def __init__(self, path: str, ranges: list | tuple = ()):
        self.path = path
        self.ranges = list(ranges)
        try:
            self.size = os.path.getsize(path)
        except OSError as e:
            raise Error("cannot read %s (%s)" % (path, e)) from None
        if self.size < FOOTER:
            raise Error("%s is too small for a pak" % path)
        footer_at = self.size - FOOTER
        foot = self.read_at(footer_at, FOOTER)
        magic, version, self.index_at, self.index_size = struct.unpack_from(
            "<IIqq", foot, FOOTER_INFO
        )
        if magic != PAK_MAGIC:
            raise Error("%s: no pak footer %d bytes from its end" % (path, FOOTER))
        if version != PAK_VERSION:
            raise Error("%s: pak version %d (only %d is read)" % (path, version, PAK_VERSION))
        if foot[FOOTER_INFO - 1]:
            raise Error("%s: encrypted pak index" % path)
        self.hash_at = footer_at + FOOTER_INFO + 24
        names = FOOTER_INFO + 44
        self.methods = [
            foot[names + METHOD_NAME * i : names + METHOD_NAME * (i + 1)]
            .rstrip(b"\0")
            .decode("ascii", "replace")
            for i in range(METHODS)
        ]
        if self.index_at < 0 or self.index_size < 0 or self.index_at + self.index_size > footer_at:
            raise Error("%s: the pak index is outside the file" % path)
        self.index = self.read_at(self.index_at, self.index_size)
        if hashlib.sha1(self.index).digest() != self.read_at(self.hash_at, 20):
            raise Error("%s: the pak index does not match its hash" % path)
        try:
            self.parse_index()
        except ValueError as e:
            raise Error("%s: %s" % (path, e)) from None

    def parse_index(self) -> None:
        r = UeReader(self.index, 0, len(self.index))
        r.fstring()
        r.unpack("<IQ")
        self.bounds = [self.index_at]
        (has_hashes,) = r.unpack("<I")
        if has_hashes:
            hashes_at, _, _ = r.unpack("<qq20s")
            self.bounds.append(hashes_at)
        (has_dirs,) = r.unpack("<I")
        if not has_dirs:
            raise ValueError("the pak has no directory index")
        dirs_at, dirs_size, _ = r.unpack("<qq20s")
        self.bounds.append(dirs_at)
        (encoded_size,) = r.unpack("<I")
        self.encoded_at = r.skip(encoded_size)
        self.encoded = self.index[self.encoded_at : r.pos]
        (plain,) = r.unpack("<I")
        if plain:
            raise ValueError("%d pak entries are not encoded (not read)" % plain)
        dirs = self.read_at(dirs_at, dirs_size)
        d = UeReader(dirs, 0, len(dirs))
        self.files = {}
        (count,) = d.unpack("<i")
        for _ in range(count):
            folder = d.fstring()
            (n,) = d.unpack("<i")
            for _ in range(n):
                name = d.fstring()
                (at,) = d.unpack("<i")
                if at < 0:
                    raise ValueError("%s%s has no encoded entry (not read)" % (folder, name))
                self.files[folder + name] = at

    def read_at(self, at: int, n: int) -> bytes:
        with open(self.path, "rb") as f:
            f.seek(at)
            d = bytearray(f.read(n))
        if len(d) != n:
            raise Error("%s: %d bytes at 0x%x are past its end" % (self.path, n, at))
        for offset, data in self.ranges:
            lo, hi = max(at, offset), min(at + n, offset + len(data))
            if lo < hi:
                d[lo - at : hi - at] = data[lo - offset : hi - offset]
        return bytes(d)

    def entry(self, name: str) -> Entry:
        if name not in self.files:
            raise Error("%s: no %s in the pak" % (self.path, name))
        try:
            return decode_entry(self.encoded, self.files[name])
        except ValueError as e:
            raise Error("%s: %s: %s" % (self.path, name, e)) from None

    def read(self, name: str) -> bytes:
        e = self.entry(name)
        if e.encrypted:
            raise Error("%s: %s is encrypted" % (self.path, name))
        data = self.read_at(e.offset + e.header, e.stored)
        if not e.method:
            return data
        method = self.methods[e.method - 1] if e.method <= METHODS else "#%d" % e.method
        if method.lower() != "oodle":
            raise Error(
                "%s: %s is compressed with %s (only Oodle is read)" % (self.path, name, method)
            )
        out = bytearray()
        at, left = 0, e.size
        for size in e.blocks:
            n = min(e.block_size, left)
            out += o2n_oodle.decompress(data[at : at + size], n)
            at += size
            left -= n
        if len(out) != e.size:
            raise Error("%s: %s reads %d bytes, not %d" % (self.path, name, len(out), e.size))
        return bytes(out)

    def room(self, names: list[str], ini: str) -> tuple[int, int]:
        if ini in names:
            raise Error("the room cannot hold %s itself" % ini)
        spans = sorted((e.offset, e.end, n) for n, e in ((n, self.entry(n)) for n in self.files))
        taken = [s for s in spans if s[2] in names]
        missing = sorted(set(names) - {s[2] for s in taken})
        if missing:
            raise Error("%s: room file %s is not in the pak" % (self.path, missing[0]))
        start, end = taken[0][0], max(s[1] for s in taken)
        for s in spans:
            if s[2] not in names and s[0] < end and s[1] > start:
                raise Error("%s lies inside the room: give files next to each other" % s[2])
        after = [s[0] for s in spans if s[0] >= end] + [b for b in self.bounds if b >= end]
        return start, min(after)


def entry_bytes(old: Entry, offset: int, size: int) -> bytes:
    if old.length >= WIDE_ENTRY:
        return struct.pack("<IQI", SIZE_32 | STORED_32, offset, size)
    if offset >= 1 << 32:
        raise Error("the room is past 4 GiB and the old entry has no room for a 64-bit offset")
    return struct.pack("<III", OFFSET_32 | SIZE_32 | STORED_32, offset, size)


def make_pack(romfs: str, cvars_path: str, out: str) -> dict:
    cv = read_cvars(cvars_path)
    pak_path = os.path.join(romfs, cv.pak)
    if not os.path.isfile(pak_path):
        raise Error("no %s in %s" % (cv.pak, romfs))
    pak = Pak(pak_path)
    orig = pak.read(cv.ini)
    try:
        text = orig.decode("utf-8-sig")
    except UnicodeError as e:
        raise Error("%s is not UTF-8 (%s)" % (cv.ini, e)) from None
    new_text, changes = edit_ini(text, cv.edits, cv.ini)
    new = (BOM if orig.startswith(BOM) else b"") + new_text.encode("utf-8")
    start, limit = pak.room(cv.room, cv.ini)
    data = struct.pack("<qqqI", 0, len(new), len(new), 0) + hashlib.sha1(new).digest()
    data += struct.pack("<BI", 0, 0) + new
    if start + len(data) > limit:
        raise Error(
            "the patched %s takes %d bytes and does not fit in the room's %d (%s): drop cvars, "
            "or give more files the game never reads, next to these in the pak"
            % (cv.ini, len(data), limit - start, ", ".join(os.path.basename(n) for n in cv.room))
        )
    old = pak.entry(cv.ini)
    entry = entry_bytes(old, start, len(new))
    entry_at = pak.encoded_at + old.at
    index = pak.index[:entry_at] + entry + pak.index[entry_at + len(entry) :]
    pieces = [
        (start, data),
        (pak.index_at + entry_at, entry),
        (pak.hash_at, hashlib.sha1(index).digest()),
    ]
    check = Pak(pak_path, pieces)
    if check.read(cv.ini) != new or check.entry(cv.ini).offset != start:
        raise Error("the patched pak does not read the new %s back" % cv.ini)
    for name in pak.files:
        if name != cv.ini and check.entry(name) != pak.entry(name):
            raise Error("the patched pak changes the entry of %s" % name)
    ranges = [
        {
            "path": cv.pak,
            "file_size": pak.size,
            "offset": at,
            "data": d,
            "check": o2n_movies.fnv64(pak.read_at(at, min(len(d), o2n_movies.CHECK))),
        }
        for at, d in pieces
    ]
    blocked = block_ranges(romfs, cv.utoc, cv.block) if cv.block else []
    o2n_movies.write_pack(out, ranges + blocked)
    return {
        "changes": changes,
        "ini": cv.ini,
        "old": len(orig),
        "new": len(new),
        "used": len(data),
        "room": limit - start,
        "ranges": len(ranges) + len(blocked),
        "size": os.path.getsize(out),
        "blocked": [(r["path"], r["name"], r["chunk"]) for r in blocked],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Sets cvars in a UE pak's device profile ini (from a profile's cvars.ini), "
        "optionally keeps packages of an IoStore container from loading (block =), and writes "
        "the changed bytes as a RomFS overlay pack (movies.pack)."
    )
    ap.add_argument("romfs", help="the dump's romfs folder")
    ap.add_argument("cvars", help="the profile's cvars.ini")
    ap.add_argument("out", help="the pack to write (movies.pack)")
    a = ap.parse_args(argv)
    try:
        r = make_pack(a.romfs, a.cvars, a.out)
    except (Error, o2n_movies.Error, o2n_oodle.OodleError, OSError) as e:
        print("o2n_cvarpack: %s" % e, file=sys.stderr)
        return 1
    for section, cvar, old, value in r["changes"]:
        print(
            "o2n_cvarpack: [%s] %s = %s (%s)"
            % (section, cvar, value, "new" if old is None else "was %s" % old)
        )
    print(
        "o2n_cvarpack: %s: %d -> %d bytes, %d of the room's %d"
        % (r["ini"], r["old"], r["new"], r["used"], r["room"])
    )
    for utoc, name, chunk in r["blocked"]:
        print("o2n_cvarpack: %s: %s blocked (chunk %d)" % (utoc, name, chunk))
    print("o2n_cvarpack: %s: %d ranges, %d bytes" % (a.out, r["ranges"], r["size"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
