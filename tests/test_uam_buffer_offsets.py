import json
import re
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO

UAM = REPO / "external/bin/o2n-uam"
CHANGES = REPO / "tools/shaders/uam/changes.json"

LDG_OPCODE = 0x1DDA

HEADER = """#version 450 core
layout (binding = 0, std430) buffer _vp_s0
{
    uint data[];
} vp_s0;
layout (binding = 1, std430) buffer _vp_s1
{
    uint data[];
} vp_s1;
"""

VECTOR_WORDS = (
    HEADER
    + """void main()
{
    int o = gl_VertexID * 0x2C0 + 16;
    uint a = vp_s0.data[int(uint(o) >> 2)];
    uint b = vp_s0.data[int(uint(o + 4) >> 2)];
    uint c = vp_s0.data[int(uint(o + 8) >> 2)];
    uint d = vp_s0.data[int(uint(o + 12) >> 2)];
    gl_Position = uintBitsToFloat(uvec4(a, b, c, d));
}
"""
)

ARRAY_INDEX = (
    HEADER
    + """void main()
{
    int i = gl_VertexID * 3;
    uint a = vp_s1.data[i];
    uint b = vp_s1.data[i + 1];
    uint c = vp_s1.data[i + 2];
    gl_Position = uintBitsToFloat(uvec4(a, b, c, 0u));
}
"""
)

APART = (
    HEADER
    + """void main()
{
    int o = gl_VertexID * 0x2C0 + 16;
    uint a = vp_s0.data[int(uint(o) >> 2)];
    uint b = vp_s1.data[int(uint(o + 4) >> 2)];
    uint c = vp_s0.data[int(uint(o + 2) >> 2)];
    gl_Position = uintBitsToFloat(uvec4(a, b, c, 0u));
}
"""
)


def compile_raw(source: str) -> list[int]:
    with tempfile.TemporaryDirectory() as tmp:
        glsl = Path(tmp) / "shader.glsl"
        raw = Path(tmp) / "shader.raw"
        glsl.write_text(source, encoding="utf-8")
        out = subprocess.run(
            [
                str(UAM),
                "-s",
                "vert",
                "-r",
                str(raw),
                "-o",
                str(Path(tmp) / "shader.dksh"),
                str(glsl),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if out.returncode != 0:
            raise AssertionError(out.stdout + out.stderr)
        code = raw.read_bytes()
    words = struct.unpack_from("<%dQ" % (len(code) // 8), code)
    return [w for i, w in enumerate(words) if i % 4]


def global_loads(words: list[int]) -> list[tuple[int, int]]:
    return [((w >> 8) & 0xFF, (w >> 20) & 0xFFFFFF) for w in words if w >> 51 == LDG_OPCODE]


@unittest.skipUnless(UAM.exists(), "run make shader-tools")
class UamBufferOffsetTest(unittest.TestCase):
    def assert_shared_address(self, source: str, offsets: list[int]):
        loads = global_loads(compile_raw(source))
        self.assertEqual(sorted(off for _, off in loads), offsets)
        self.assertEqual(len({reg for reg, _ in loads}), 1)

    def test_words_of_one_vector_share_their_address(self):
        self.assert_shared_address(VECTOR_WORDS, [0, 4, 8, 12])

    def test_neighbouring_elements_share_their_address(self):
        self.assert_shared_address(ARRAY_INDEX, [0, 4, 8])

    def test_other_buffer_and_unaligned_word_keep_their_own_address(self):
        loads = global_loads(compile_raw(APART))
        self.assertEqual([off for _, off in loads], [0, 0, 0])


class UamBufferChangeTest(unittest.TestCase):
    def test_last_change_reaches_storage_buffers(self):
        last = json.loads(CHANGES.read_text(encoding="utf-8"))["changes"][-1]
        rules = [re.compile(t["glsl"]) for t in last.get("rule", []) if "glsl" in t]
        self.assertTrue(any(r.search(VECTOR_WORDS) for r in rules))
        self.assertTrue(any(r.search("layout (binding = 2, std140) buffer _cp_s2") for r in rules))
        self.assertFalse(
            any(r.search("layout (binding = 1, std140) uniform _fp_c3") for r in rules)
        )


if __name__ == "__main__":
    unittest.main()
