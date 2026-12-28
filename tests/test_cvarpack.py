import hashlib
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.iostore_build import chunk_id, write_container
from tests.paths import REPO, add_tool_paths

add_tool_paths()

import o2n_cvarpack
import o2n_movies

PAK = "Game/Content/Paks/Game-Switch2.pak"
UTOC = "Game/Content/Paks/Game-Switch2.utoc"
DEBUG = "Game/Content/Debug/DA_Debug.uasset"
BULK = "Game/Content/Debug/DA_Debug.ubulk"
KEPT = "Game/Content/Maps/Kept.umap"
INI = "Game/Platforms/Switch2/Config/Switch2DeviceProfiles.ini"
ROOM = ["Engine/Config/Layouts/A.ini", "Engine/Config/Layouts/B.ini"]
BEFORE = "Game/Content/Before.bin"
AFTER = "Game/Content/After.bin"
MOUNT = "../../../"
PAK_MAGIC = 0x5A6F12E1
ENTRY_HEADER = 53
ROVL_MAGIC = b"O2NROVL1"
ROVL_HEADER = 0x10
ROVL_ENTRY = 0x140
CHECK = 4096
BOM = b"\xef\xbb\xbf"
WIDE = (1 << 31) | (1 << 30) | (1 << 29)
NARROW_SIZE = (1 << 30) | (1 << 29)

INI_LINES = [
    "[DeviceProfiles]",
    "+DeviceProfileNameAndTypes=Switch2,Switch2",
    "",
    "[Switch2 DeviceProfile]",
    "DeviceType=Switch2",
    "BaseProfileName=",
    "+CVars=r.Alpha=1",
    "+CVars=r.Beta=2",
    "",
    "",
    "[Switch2Handheld DeviceProfile]",
    "DeviceType=Switch2",
    "BaseProfileName=Switch2",
    "+CVars=r.Gamma=3",
    "",
]
PATCHED_LINES = [
    "[DeviceProfiles]",
    "+DeviceProfileNameAndTypes=Switch2,Switch2",
    "",
    "[Switch2 DeviceProfile]",
    "DeviceType=Switch2",
    "BaseProfileName=",
    "+CVars=r.Alpha=1",
    "+CVars=r.Beta=5",
    "+CVars=gc.New=7",
    "",
    "",
    "[Switch2Handheld DeviceProfile]",
    "DeviceType=Switch2",
    "BaseProfileName=Switch2",
    "+CVars=r.Gamma=0.5",
    "",
]
SETTINGS = "pak = %s\nini = %s\nroom = %s\n" % (PAK, INI, " ".join(ROOM))
CVARS = (
    "# test profile\n"
    + SETTINGS
    + "\n[Switch2]\nr.Beta = 5\ngc.New = 7\n\n[Switch2Handheld]\n# handheld\nr.Gamma = 0.5\n"
)


def ini_bytes(lines: list[str]) -> bytes:
    return BOM + "\r\n".join(lines).encode()


def fstring(text: str) -> bytes:
    raw = text.encode() + b"\0"
    return struct.pack("<i", len(raw)) + raw


def pattern(n: int, salt: int) -> bytes:
    return bytes((i * 7 + salt) % 256 for i in range(n))


def entry_header(stored: bytes, size: int, compressed: bool) -> bytes:
    head = struct.pack("<qqqI", 0, len(stored), size, 1 if compressed else 0)
    head += hashlib.sha1(stored).digest()
    if compressed:
        start = ENTRY_HEADER + 4 + 16
        head += struct.pack("<Iqq", 1, start, start + len(stored))
    return head + struct.pack("<BI", 0, size if compressed else 0)


def encoded_entry(offset: int, size: int, stored: int, compressed: bool) -> bytes:
    if compressed:
        return struct.pack("<IIII", WIDE | (1 << 23) | (1 << 6), offset, size, stored)
    return struct.pack("<III", WIDE, offset, size)


def build_pak(files: list[tuple[str, bytes, bool]]) -> tuple[bytes, dict]:
    data = bytearray()
    encoded = bytearray()
    where = {}
    offsets = {}
    for name, payload, compressed in files:
        stored = b"\xcc\x0a" + payload if compressed else payload
        offsets[name] = len(data)
        where[name] = len(encoded)
        encoded += encoded_entry(len(data), len(payload), len(stored), compressed)
        data += entry_header(stored, len(payload), compressed) + stored
        data += bytes(-len(data) % 16)
    folders = {}
    for name in where:
        folder, _, leaf = name.rpartition("/")
        folders.setdefault(folder + "/", []).append(leaf)
    dirs = struct.pack("<i", len(folders))
    for folder, leaves in folders.items():
        dirs += fstring(folder) + struct.pack("<i", len(leaves))
        for leaf in leaves:
            dirs += fstring(leaf) + struct.pack("<i", where[folder + leaf])
    hashes = struct.pack("<I", 0)
    head = fstring(MOUNT) + struct.pack("<IQ", len(files), 0)

    def primary(hashes_at: int, dirs_at: int) -> bytes:
        return (
            head
            + struct.pack("<Iqq20s", 1, hashes_at, len(hashes), hashlib.sha1(hashes).digest())
            + struct.pack("<Iqq20s", 1, dirs_at, len(dirs), hashlib.sha1(dirs).digest())
            + struct.pack("<I", len(encoded))
            + encoded
            + struct.pack("<I", 0)
        )

    index_at = len(data)
    size = len(primary(0, 0))
    index = primary(index_at + size, index_at + size + len(hashes))
    footer = bytes(16) + b"\0" + struct.pack("<IIqq", PAK_MAGIC, 11, index_at, len(index))
    footer += hashlib.sha1(index).digest() + b"Oodle".ljust(32, b"\0") + bytes(32 * 4)
    blob = bytes(data + index + hashes + dirs + footer)
    layout = {
        "where": where,
        "offsets": offsets,
        "index_at": index_at,
        "index_size": len(index),
        "encoded_at": index_at + len(head) + 2 * 40 + 4,
        "hash_at": len(blob) - len(footer) + 17 + 24,
    }
    return blob, layout


def game_files(ini: bytes, compressed_ini: bool = True) -> list[tuple[str, bytes, bool]]:
    return [
        (BEFORE, pattern(100, 1), False),
        (INI, ini, compressed_ini),
        (ROOM[0], pattern(400, 2), True),
        (ROOM[1], pattern(400, 3), False),
        (AFTER, pattern(64, 4), False),
    ]


def read_pack(path: Path) -> list[dict]:
    d = path.read_bytes()
    if d[:8] != ROVL_MAGIC:
        raise AssertionError("not an overlay pack")
    count, size = struct.unpack_from("<II", d, 8)
    if size != ROVL_ENTRY:
        raise AssertionError("entry size %d" % size)
    out = []
    for i in range(count):
        e = d[ROVL_HEADER + i * ROVL_ENTRY : ROVL_HEADER + (i + 1) * ROVL_ENTRY]
        file_size, offset, length, at, check = struct.unpack_from("<QQQQQ", e, 0x100)
        out.append(
            {
                "path": e[:0x100].split(b"\0", 1)[0].decode(),
                "file_size": file_size,
                "offset": offset,
                "data": d[at : at + length],
                "check": check,
            }
        )
    return out


def apply(blob: bytes, ranges: list[dict]) -> bytes:
    out = bytearray(blob)
    for r in ranges:
        out[r["offset"] : r["offset"] + len(r["data"])] = r["data"]
    return bytes(out)


class CvarPackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.romfs = self.root / "rom fs"
        self.out = self.root / "out pack" / "movies.pack"
        self.out.parent.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, cvars: str = CVARS, compressed_ini: bool = True) -> tuple[bytes, dict]:
        blob, layout = build_pak(game_files(ini_bytes(INI_LINES), compressed_ini))
        pak = self.romfs / PAK
        pak.parent.mkdir(parents=True, exist_ok=True)
        pak.write_bytes(blob)
        self.cvars = self.root / "profile dir" / "cvars.ini"
        self.cvars.parent.mkdir(exist_ok=True)
        self.cvars.write_text(cvars)
        return blob, layout

    def run_tool(self) -> None:
        o2n_cvarpack.make_pack(str(self.romfs), str(self.cvars), str(self.out))

    def patched(self, compressed_ini: bool = True) -> tuple[bytes, bytes, dict, list[dict]]:
        blob, layout = self.make(compressed_ini=compressed_ini)
        self.run_tool()
        ranges = read_pack(self.out)
        return blob, apply(blob, ranges), layout, ranges

    def test_patched_ini_replaces_and_appends_cvars(self):
        _, patched, layout, _ = self.patched()
        at = layout["encoded_at"] + layout["where"][INI]
        _, offset, size = struct.unpack_from("<IQI", patched, at)
        text = patched[offset + ENTRY_HEADER : offset + ENTRY_HEADER + size]
        self.assertEqual(text, ini_bytes(PATCHED_LINES))

    def test_index_entry_points_at_the_room_uncompressed(self):
        _, patched, layout, _ = self.patched()
        at = layout["encoded_at"] + layout["where"][INI]
        flags, offset, size = struct.unpack_from("<IQI", patched, at)
        new = ini_bytes(PATCHED_LINES)
        self.assertEqual(flags, NARROW_SIZE)
        self.assertEqual(offset, layout["offsets"][ROOM[0]])
        self.assertEqual(size, len(new))
        head = struct.unpack_from("<qqqI20sBI", patched, offset)
        self.assertEqual(head, (0, len(new), len(new), 0, hashlib.sha1(new).digest(), 0, 0))
        self.assertLessEqual(offset + ENTRY_HEADER + size, layout["offsets"][AFTER])

    def test_uncompressed_ini_keeps_its_twelve_byte_entry(self):
        blob, patched, layout, _ = self.patched(compressed_ini=False)
        at = layout["encoded_at"] + layout["where"][INI]
        flags, offset, size = struct.unpack_from("<III", patched, at)
        self.assertEqual(flags, WIDE)
        self.assertEqual(offset, layout["offsets"][ROOM[0]])
        self.assertEqual(size, len(ini_bytes(PATCHED_LINES)))
        self.assertEqual(patched[at + 12 : at + 16], blob[at + 12 : at + 16])

    def test_index_hash_matches_the_patched_index(self):
        blob, patched, layout, _ = self.patched()
        index = patched[layout["index_at"] : layout["index_at"] + layout["index_size"]]
        stored = patched[layout["hash_at"] : layout["hash_at"] + 20]
        self.assertEqual(stored, hashlib.sha1(index).digest())
        self.assertNotEqual(stored, blob[layout["hash_at"] : layout["hash_at"] + 20])

    def test_ranges_are_the_room_the_entry_and_the_hash(self):
        blob, _, layout, ranges = self.patched()
        entry = layout["encoded_at"] + layout["where"][INI]
        spans = sorted((r["offset"], r["offset"] + len(r["data"])) for r in ranges)
        self.assertEqual(len(spans), 3)
        self.assertEqual(spans[0][0], layout["offsets"][ROOM[0]])
        self.assertLessEqual(spans[0][1], layout["offsets"][AFTER])
        self.assertEqual(spans[1], (entry, entry + 16))
        self.assertEqual(spans[2], (layout["hash_at"], layout["hash_at"] + 20))
        for r in ranges:
            with self.subTest(offset=r["offset"]):
                self.assertEqual(r["path"], PAK)
                self.assertEqual(r["file_size"], len(blob))
                original = blob[r["offset"] : r["offset"] + min(len(r["data"]), CHECK)]
                self.assertEqual(r["check"], o2n_movies.fnv64(original))

    def make_toc(self) -> bytes:
        chunks = [
            (chunk_id(11, 1), pattern(40, 5)),
            (chunk_id(12, 1), pattern(40, 6)),
            (chunk_id(12, 2), pattern(40, 7)),
        ]
        files = [(KEPT, 0), (DEBUG, 1), (BULK, 2)]
        base = str(self.romfs / UTOC)[: -len(".utoc")]
        return Path(write_container(base, chunks, files=files)).read_bytes()

    def blocking(self, block: str) -> str:
        return (
            SETTINGS + "utoc = %s\nblock = %s\n" % (UTOC, block) + CVARS[CVARS.index("[Switch2]") :]
        )

    def test_block_clears_the_package_chunk_type_in_the_toc(self):
        self.make(self.blocking(DEBUG))
        toc = self.make_toc()
        self.run_tool()
        ranges = [r for r in read_pack(self.out) if r["path"] == UTOC]
        at = 144 + 12 * 1 + 11
        self.assertEqual(len(ranges), 1)
        self.assertEqual(ranges[0]["offset"], at)
        self.assertEqual(ranges[0]["data"], b"\0")
        self.assertEqual(ranges[0]["file_size"], len(toc))
        self.assertEqual(ranges[0]["check"], o2n_movies.fnv64(toc[at : at + 1]))
        self.assertEqual(len(read_pack(self.out)), 4)

    def test_block_of_a_path_not_in_the_index_fails(self):
        self.make(self.blocking("Game/Content/Debug/Missing.uasset"))
        self.make_toc()
        with self.assertRaisesRegex(o2n_cvarpack.Error, r"Missing\.uasset is not in"):
            self.run_tool()
        self.assertFalse(self.out.exists())

    def test_block_of_a_chunk_that_is_not_package_data_fails(self):
        self.make(self.blocking(BULK))
        self.make_toc()
        with self.assertRaisesRegex(o2n_cvarpack.Error, r"DA_Debug\.ubulk.*type 2"):
            self.run_tool()

    def test_block_and_utoc_come_together(self):
        for extra in ("utoc = %s\n" % UTOC, "block = %s\n" % DEBUG):
            with self.subTest(extra):
                self.make(SETTINGS + extra + "[Switch2]\nr.A = 1\n")
                self.make_toc()
                with self.assertRaisesRegex(o2n_cvarpack.Error, r"utoc = and block = "):
                    self.run_tool()

    def test_unknown_section_fails(self):
        self.make(SETTINGS + "\n[Switch9]\nr.Beta = 5\n")
        with self.assertRaisesRegex(o2n_cvarpack.Error, r"\[Switch9\].*Switch2, Switch2Handheld"):
            self.run_tool()
        self.assertFalse(self.out.exists())

    def test_no_room_left_fails(self):
        self.make(SETTINGS + "\n[Switch2]\nr.Long = %s\n" % ("9" * 1200))
        with self.assertRaisesRegex(o2n_cvarpack.Error, r"does not fit.*A\.ini, B\.ini"):
            self.run_tool()
        self.assertFalse(self.out.exists())

    def test_room_must_be_one_run_of_files(self):
        room = "room = %s %s\n" % (ROOM[0], AFTER)
        self.make(SETTINGS.replace("room = %s\n" % " ".join(ROOM), room) + "[Switch2]\nr.A = 1\n")
        with self.assertRaisesRegex(o2n_cvarpack.Error, r"B\.ini lies inside the room"):
            self.run_tool()

    def test_bad_cvars_files_fail(self):
        cases = {
            "no pak": (SETTINGS.replace("pak = %s\n" % PAK, "") + "[Switch2]\n", "no pak ="),
            "no equals": (SETTINGS + "[Switch2]\nr.Beta 5\n", "line 5: not a cvar = value"),
            "twice": (SETTINGS + "[Switch2]\nr.Beta = 1\nR.BETA = 2\n", "R.BETA is set twice"),
            "setting": (SETTINGS + "texture_size = 1\n", "line 4: texture_size"),
        }
        for name, (cvars, message) in cases.items():
            with self.subTest(name):
                self.make(cvars)
                with self.assertRaisesRegex(o2n_cvarpack.Error, message):
                    self.run_tool()

    def test_command_line(self):
        self.make()
        tool = str(REPO / "tools/host/o2n_cvarpack.py")
        args = [sys.executable, "-I", tool, str(self.romfs), str(self.cvars), str(self.out)]
        run = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("[Switch2] r.Beta = 5 (was 2)", run.stdout)
        self.assertIn("[Switch2] gc.New = 7 (new)", run.stdout)
        self.assertIn("3 ranges", run.stdout)
        self.assertEqual(len(read_pack(self.out)), 3)
        self.cvars.write_text(SETTINGS + "[Switch9]\n")
        run = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertTrue(run.stderr.startswith("o2n_cvarpack: "), run.stderr)


if __name__ == "__main__":
    unittest.main()
