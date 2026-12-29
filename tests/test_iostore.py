import os
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from tests.iostore_build import (
    chunk_id,
    encode_library,
    library_parts,
    nvn2_shader,
    pattern,
    shader_library,
    shader_record,
    write_container,
)
from tests.paths import add_tool_paths

add_tool_paths()

import o2n_iostore

METHOD_COUNT_AT = 36


def toc_layout(toc: bytes) -> tuple[int, int, int, int, int]:
    header_size, entries, blocks, _, count, length = struct.unpack_from("<6I", toc, 20)
    blocks_at = header_size + 22 * entries
    return blocks_at, blocks, blocks_at + 12 * blocks, count, length


def rename_methods(utoc: str, names: list[str], length: int) -> None:
    toc = bytearray(Path(utoc).read_bytes())
    _, _, names_at, count, old = toc_layout(toc)
    table = b"".join(name.encode().ljust(length, b"\0") for name in names)
    if len(table) != count * old:
        raise AssertionError("the method names take %d bytes, not %d" % (len(table), count * old))
    toc[METHOD_COUNT_AT : METHOD_COUNT_AT + 8] = struct.pack("<II", len(names), length)
    toc[names_at : names_at + len(table)] = table
    Path(utoc).write_bytes(bytes(toc))


def restore_blocks(utoc: str, blocks, method: int, encode) -> None:
    toc = bytearray(Path(utoc).read_bytes())
    blocks_at = toc_layout(toc)[0]
    ucas = Path(utoc).with_suffix(".ucas")
    data = bytearray(ucas.read_bytes())
    for i in blocks:
        at = blocks_at + 12 * i
        where = int.from_bytes(toc[at : at + 5], "little")
        stored = int.from_bytes(toc[at + 5 : at + 8], "little")
        size = int.from_bytes(toc[at + 8 : at + 11], "little")
        raw = bytes(data[where : where + stored])
        plain = raw[2:] if toc[at + 11] else raw[:size]
        new = encode(plain)
        data += bytes(-len(data) % 16)
        entry = len(data).to_bytes(5, "little") + len(new).to_bytes(3, "little")
        toc[at : at + 12] = entry + size.to_bytes(3, "little") + bytes([method])
        data += new
    ucas.write_bytes(bytes(data))
    Path(utoc).write_bytes(bytes(toc))


def chunk_blocks(utoc: str, index: int) -> range:
    with o2n_iostore.Container(utoc) as c:
        offset, length = c.span(index)
        return range(offset // c.block_size, (offset + length - 1) // c.block_size + 1)


class ContainerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "io store"
        self.dir.mkdir()
        self.base = str(self.dir / "game")

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_chunks_across_blocks(self):
        chunks = [
            (chunk_id(1, 9), pattern(200, 1)),
            (chunk_id(2, 8), pattern(64, 2)),
            (chunk_id(3, 2), pattern(1, 3)),
        ]
        utoc = write_container(self.base, chunks, block_size=64)
        with o2n_iostore.Container(utoc) as c:
            for i, (_, data) in enumerate(chunks):
                self.assertEqual(c.read(i), data)
            self.assertEqual(c.chunks_of_type(9), [0])
            self.assertEqual(c.chunks_of_type(8), [1])
            self.assertEqual(c.chunks_of_type(2), [2])

    def test_reads_oodle_blocks(self):
        data = pattern(300, 4)
        utoc = write_container(self.base, [(chunk_id(1, 8), data)], block_size=64, method="Oodle")
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual(c.read(0), data)

    def test_reads_chunk_across_partitions(self):
        chunks = [(chunk_id(1, 9), pattern(100, 5)), (chunk_id(2, 9), pattern(150, 6))]
        utoc = write_container(self.base, chunks, block_size=64, partition_size=128)
        self.assertTrue(os.path.isfile(self.base + "_s1.ucas"))
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual(c.read(0), chunks[0][1])
            self.assertEqual(c.read(1), chunks[1][1])

    def test_perfect_hash_arrays_follow_the_version(self):
        chunks = [(chunk_id(1, 9), pattern(100, 7)), (chunk_id(2, 8), pattern(30, 8))]
        for version in range(3, 9):
            with self.subTest(version=version):
                utoc = write_container(
                    self.base, chunks, version=version, block_size=64, seeds=3, no_perfect_hash=2
                )
                with o2n_iostore.Container(utoc) as c:
                    self.assertEqual([c.read(i) for i in range(2)], [d for _, d in chunks])

    def test_refuses_unsupported_versions(self):
        for version in (2, 9):
            with self.subTest(version=version):
                utoc = write_container(self.base, [(chunk_id(1, 8), b"x")], version=version)
                with self.assertRaisesRegex(ValueError, "version"):
                    o2n_iostore.Container(utoc)

    def test_refuses_encrypted(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"x")], flags=2)
        with self.assertRaisesRegex(ValueError, "encrypted"):
            o2n_iostore.Container(utoc)

    def test_other_compression_is_refused_on_read(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"xyz")], method="LZ4")
        with o2n_iostore.Container(utoc) as c:
            with self.assertRaisesRegex(ValueError, "LZ4"):
                c.read(0)

    def test_method_names_are_read_with_their_length(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"xyz")], method="Oodle")
        rename_methods(utoc, ["Oodle", "Zlib"], 16)
        blocks_at, _, names_at, _, _ = toc_layout(Path(utoc).read_bytes())
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual(c.methods, ["Oodle", "Zlib"])
            self.assertEqual(c.method_length, 16)
            self.assertEqual((c.blocks_at, c.names_at), (blocks_at, names_at))
            self.assertEqual(c.spans_at, 144 + 12)
            self.assertEqual(c.read(0), b"xyz")

    def test_reads_zlib_blocks_next_to_oodle(self):
        data = pattern(300, 4)
        utoc = write_container(self.base, [(chunk_id(1, 8), data)], block_size=64, method="Oodle")
        rename_methods(utoc, ["Oodle", "Zlib"], 16)
        restore_blocks(utoc, [1, 3], 2, zlib.compress)
        restore_blocks(utoc, [4], 0, bytes)
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual([c.block_entry(i)[3] for i in range(5)], [1, 2, 1, 2, 0])
            self.assertEqual(c.block_entry(4)[1:3], (300 - 256, 300 - 256))
            self.assertEqual(c.raw_block(1), zlib.compress(data[64:128]))
            self.assertEqual(c.block(3), data[192:256])
            self.assertEqual(c.read(0), data)

    def test_bad_zlib_blocks_are_refused(self):
        data = pattern(100, 4)
        cases = {
            "cut short": lambda p: zlib.compress(p)[:-1],
            "trailing bytes": lambda p: zlib.compress(p) + b"\0",
            "wrong size": lambda p: zlib.compress(p + b"x"),
            "not zlib": lambda p: bytes(len(p)),
        }
        for name, encode in cases.items():
            with self.subTest(name):
                utoc = write_container(self.base, [(chunk_id(1, 8), data)], method="Oodle")
                rename_methods(utoc, ["Oodle", "Zlib"], 16)
                restore_blocks(utoc, [0], 2, encode)
                with o2n_iostore.Container(utoc) as c:
                    with self.assertRaisesRegex(ValueError, "block 0.*Zlib"):
                        c.read(0)

    def test_overlay_replaces_bytes_of_the_table_and_a_partition(self):
        chunks = [(chunk_id(1, 9), pattern(100, 5)), (chunk_id(2, 9), pattern(150, 6))]
        utoc = write_container(self.base, chunks, block_size=64, partition_size=128)
        with o2n_iostore.Container(utoc) as c:
            span = c.spans_at + 5
            self.assertEqual(c.span(1), (128, 150))
        overlay = {
            os.path.join(self.dir, ".", "game.utoc"): [(span, (90).to_bytes(5, "big"))],
            self.base + "_s1.ucas": [(1, b"\xff\xfe"), (70, b"\xfd")],
        }
        with o2n_iostore.Container(utoc, overlay) as c:
            self.assertEqual(c.span(0), (0, 90))
            self.assertEqual(c.read(0), chunks[0][1][:90])
            want = bytearray(chunks[1][1])
            want[1:3] = b"\xff\xfe"
            want[70] = 0xFD
            self.assertEqual(c.read(1), bytes(want))
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual([c.read(i) for i in range(2)], [d for _, d in chunks])

    def test_missing_partition_is_refused(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"x")])
        os.unlink(self.base + ".ucas")
        with self.assertRaisesRegex(ValueError, "missing"):
            o2n_iostore.Container(utoc)

    def test_truncated_toc_is_refused(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"x"), (chunk_id(2, 9), b"y")])
        data = Path(utoc).read_bytes()
        for size in (len(data) // 2, len(data) - 1):
            with self.subTest(size=size):
                Path(utoc).write_bytes(data[:size])
                with self.assertRaisesRegex(ValueError, "cut short"):
                    o2n_iostore.Container(utoc)

    def test_refuses_bad_magic(self):
        utoc = write_container(self.base, [(chunk_id(1, 8), b"x")])
        data = bytearray(Path(utoc).read_bytes())
        data[0] ^= 0xFF
        Path(utoc).write_bytes(bytes(data))
        with self.assertRaisesRegex(ValueError, "not an IoStore"):
            o2n_iostore.Container(utoc)

    def test_maps_index_paths_to_chunks(self):
        chunks = [
            (chunk_id(1, 1), pattern(10, 1)),
            (chunk_id(2, 2), pattern(10, 2)),
            (chunk_id(3, 1), pattern(10, 3)),
        ]
        files = [
            ("Game/Content/A.uasset", 0),
            ("Game/Content/Maps/B.umap", 2),
            ("Game/C.ubulk", 1),
        ]
        for signed in (False, True):
            with self.subTest(signed=signed):
                utoc = write_container(self.base, chunks, files=files, signed=signed)
                with o2n_iostore.Container(utoc) as c:
                    self.assertEqual(c.paths, dict(files))
                    self.assertEqual(c.ids_at, 144)

    def test_table_without_an_index_has_no_paths(self):
        utoc = write_container(self.base, [(chunk_id(1, 1), pattern(10, 1))])
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual(c.paths, {})

    def test_index_of(self):
        ids = [chunk_id(n, 9) for n in (7, 8, 9)]
        utoc = write_container(self.base, [(i, b"z") for i in ids])
        with o2n_iostore.Container(utoc) as c:
            self.assertEqual([c.index_of(i) for i in ids], [0, 1, 2])
            self.assertIsNone(c.index_of(chunk_id(10, 9)))


LIBRARY_ID = chunk_id(1, 8)


def sample_groups():
    return [
        [(3, shader_record(*nvn2_shader("ps", 1))), (5, shader_record(*nvn2_shader("cs", 2)))],
        [(0, shader_record(*nvn2_shader("vs", 3)))],
    ]


class ShaderLibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "io store"
        self.dir.mkdir()
        self.base = str(self.dir / "game")

    def tearDown(self):
        self.tmp.cleanup()

    def records(self, library, chunks):
        utoc = write_container(self.base, [(LIBRARY_ID, library)] + chunks)
        with o2n_iostore.Container(utoc) as c:
            parsed = o2n_iostore.parse_shader_library(c.read(c.index_of(LIBRARY_ID)))
            return list(o2n_iostore.library_records(c, parsed))

    def expected(self, groups):
        flat = [record for records in groups for record in records]
        return [(i, frequency, record) for i, (frequency, record) in enumerate(flat)]

    def test_parses_shader_library(self):
        library, chunks = shader_library(sample_groups(), compressed=True)
        parsed = o2n_iostore.parse_shader_library(library)
        self.assertEqual(len(parsed.groups), 2)
        self.assertEqual(len(parsed.shaders), 3)
        self.assertEqual(parsed.group_ids, [cid for cid, _ in chunks])

    def test_refuses_library_version_2(self):
        library, _ = shader_library(sample_groups(), compressed=True)
        with self.assertRaisesRegex(ValueError, "version 2"):
            o2n_iostore.parse_shader_library(b"\2\0\0\0" + library[4:])

    def test_refuses_library_with_trailing_bytes(self):
        library, _ = shader_library(sample_groups(), compressed=True)
        with self.assertRaisesRegex(ValueError, "does not end"):
            o2n_iostore.parse_shader_library(library + b"\0")

    def test_refuses_library_entry_outside_groups(self):
        group_ids, shaders, entries, indices, _ = library_parts(sample_groups(), compressed=True)
        shaders[0] |= 5 << 4
        library = encode_library(group_ids, shaders, entries, indices)
        with self.assertRaisesRegex(ValueError, "outside its groups"):
            o2n_iostore.parse_shader_library(library)

    def test_yields_each_record(self):
        groups = sample_groups()
        library, chunks = shader_library(groups, compressed=True)
        self.assertEqual(self.records(library, chunks), self.expected(groups))

    def test_uncompressed_group_is_read_as_is(self):
        groups = sample_groups()
        library, chunks = shader_library(groups, compressed=False)
        self.assertEqual(self.records(library, chunks), self.expected(groups))

    def test_group_size_mismatch_is_skipped(self):
        groups = sample_groups()
        group_ids, shaders, entries, indices, chunks = library_parts(groups, compressed=True)
        entries[0][3] += 1
        library = encode_library(group_ids, shaders, entries, indices)
        out = self.records(library, chunks)
        self.assertEqual(out[0], "IoStore shader group size mismatch")
        self.assertEqual(out[1:], self.expected(groups)[2:])

    def test_bad_oodle_group_is_skipped(self):
        groups = sample_groups()
        library, chunks = shader_library(groups, compressed=True)
        chunks[0] = (chunks[0][0], bytes(len(chunks[0][1])))
        out = self.records(library, chunks)
        self.assertEqual(out[0], "IoStore shader group Oodle decompression failed")
        self.assertEqual(out[1:], self.expected(groups)[2:])

    def test_group_members_disagree_is_skipped(self):
        groups = sample_groups()
        group_ids, shaders, entries, indices, chunks = library_parts(groups, compressed=True)
        entries[0][1] += 1
        library = encode_library(group_ids, shaders, entries, indices)
        out = self.records(library, chunks)
        self.assertEqual(out[0], "IoStore shader group entries disagree")
        self.assertEqual(out[1:], self.expected(groups)[2:])

    def test_missing_group_is_skipped(self):
        groups = sample_groups()
        library, chunks = shader_library(groups, compressed=True)
        out = self.records(library, chunks[:1])
        self.assertEqual(out[:2], self.expected(groups)[:2])
        self.assertEqual(out[2:], ["IoStore shader group missing from the container"])


if __name__ == "__main__":
    unittest.main()
