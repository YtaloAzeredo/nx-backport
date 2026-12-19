import hashlib
import struct
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from tests.paths import OOZ_TESTDATA, SILESIA_XML_SHA256, add_tool_paths

add_tool_paths()

import o2n_oodle


def stored_block(payload: bytes) -> bytes:
    return b"\xcc\x0a" + payload


def ooz_file_body(blob: bytes) -> tuple[bytes, int]:
    (size,) = struct.unpack("<Q", blob[:8])
    if size >= 0x10000000000:
        (size,) = struct.unpack("<I", blob[:4])
        return blob[4:], size
    return blob[8:], size


class OodleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.missing = str(Path(self.tmp.name) / "no such dir" / "ooz")

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, body: str) -> str:
        path = Path(self.tmp.name) / "fake bin" / "ooz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n%s\n" % body)
        path.chmod(0o755)
        return str(path)

    def test_decompress_matches_silesia_xml(self):
        body, size = ooz_file_body((OOZ_TESTDATA / "xml.mermaid").read_bytes())
        out = o2n_oodle.decompress(body, size)
        self.assertEqual(hashlib.sha256(out).hexdigest(), SILESIA_XML_SHA256)

    def test_stored_block_returns_payload(self):
        payload = bytes(range(256)) * 4
        self.assertEqual(o2n_oodle.decompress(stored_block(payload), len(payload)), payload)

    def test_garbage_raises_oodle_error(self):
        with self.assertRaisesRegex(o2n_oodle.OodleError, "decompress error"):
            o2n_oodle.decompress(b"\0" * 64, 100)

    def test_missing_binary_names_make_target(self):
        with self.assertRaisesRegex(o2n_oodle.OodleError, "make ooz"):
            o2n_oodle.decompress(b"x", 1, ooz=self.missing)

    def test_zero_size_returns_empty_without_running(self):
        self.assertEqual(o2n_oodle.decompress(b"", 0, ooz=self.missing), b"")

    def test_size_out_of_range_raises(self):
        for size in (-1, o2n_oodle.MAX_SIZE + 1):
            with self.subTest(size=size):
                with self.assertRaisesRegex(o2n_oodle.OodleError, "1 GiB"):
                    o2n_oodle.decompress(b"x", size, ooz=self.missing)

    def test_short_output_raises(self):
        ooz = self.stub("printf abc")
        with self.assertRaisesRegex(o2n_oodle.OodleError, "3 bytes, expected 4"):
            o2n_oodle.decompress(b"x", 4, ooz=ooz)

    def test_unrunnable_binary_raises_oodle_error(self):
        path = Path(self.tmp.name) / "fake bin" / "ooz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("not a program\n")
        path.chmod(0o755)
        with self.assertRaisesRegex(o2n_oodle.OodleError, "cannot run ooz"):
            o2n_oodle.decompress(b"x", 4, ooz=str(path))

    def test_hung_ooz_raises_timeout(self):
        ooz = self.stub("exec /bin/sleep 5")
        with mock.patch.object(o2n_oodle, "TIMEOUT", 0.5):
            with self.assertRaisesRegex(o2n_oodle.OodleError, "timed out"):
                o2n_oodle.decompress(b"x", 4, ooz=ooz)

    def test_parallel_calls_keep_outputs_apart(self):
        payloads = [bytes([i]) * (1000 + i) for i in range(16)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(
                pool.map(lambda p: o2n_oodle.decompress(stored_block(p), len(p)), payloads)
            )
        self.assertEqual(results, payloads)


if __name__ == "__main__":
    unittest.main()
