import json
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.paths import REPO

UAM = REPO / "external/bin/o2n-uam"
CHANGES = REPO / "tools/shaders/uam/changes.json"
SUATOM_CHANGE = "fe581f699edf5ca4"

SUATOM_FAMILY = {
    "suatom": "11101010x0",
    "suatom_reg": "1110101001110",
    "suatom_reg_b2": "1110101110",
    "suatom_cas_reg": "1110101011010",
    "suatom_cas": "1110101x1",
}
SUST_IMM = "1110101100101"

HEADER = """#version 450 core
layout (local_size_x = 64, local_size_y = 1, local_size_z = 1) in;
layout (binding = 0, std430) buffer _out
{
    uint data[];
} out_buf;
"""

ATOMIC_BUFFER = (
    HEADER
    + """layout (binding = 0, r32ui) uniform uimageBuffer counts;
void main()
{
    int i = int(gl_LocalInvocationID.x);
    out_buf.data[i] = imageAtomicAdd(counts, i * 5 + 1, 1u);
}
"""
)

ATOMIC_EXCHANGE_2D = (
    HEADER
    + """layout (binding = 1, r32ui) uniform uimage2D marks;
void main()
{
    ivec2 p = ivec2(gl_LocalInvocationID.xy);
    out_buf.data[p.x] = imageAtomicExchange(marks, p, 7u);
}
"""
)

ATOMIC_CAS_BUFFER = (
    HEADER
    + """layout (binding = 2, r32ui) uniform uimageBuffer slots;
void main()
{
    int i = int(gl_LocalInvocationID.x);
    out_buf.data[i] = imageAtomicCompSwap(slots, i, 0u, 9u);
}
"""
)

STORE_BUFFER = (
    HEADER
    + """layout (binding = 0, rgba8) uniform imageBuffer pixels;
void main()
{
    int i = int(gl_LocalInvocationID.x);
    imageStore(pixels, i, vec4(0.0));
    out_buf.data[i] = 1u;
}
"""
)


def matches(word: int, prefix: str) -> bool:
    for k, bit in enumerate(prefix):
        if bit != "x" and (word >> (63 - k)) & 1 != int(bit):
            return False
    return True


def compile_raw(source: str) -> list[int]:
    with tempfile.TemporaryDirectory() as tmp:
        glsl = Path(tmp) / "shader.glsl"
        raw = Path(tmp) / "shader.raw"
        glsl.write_text(source, encoding="utf-8")
        out = subprocess.run(
            [
                str(UAM),
                "-s",
                "comp",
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


def decode_family(word: int) -> list[str]:
    hits = [(len(p) - p.count("x"), n) for n, p in SUATOM_FAMILY.items() if matches(word, p)]
    if not hits:
        return []
    best = max(fixed for fixed, _ in hits)
    return [n for fixed, n in hits if fixed == best]


def surface_atomics(words: list[int]) -> list[tuple[int, list[str]]]:
    return [(w, decode_family(w)) for w in words if w >> 56 == 0xEA]


@unittest.skipUnless(UAM.exists(), "run make shader-tools")
class UamSurfaceAtomicTest(unittest.TestCase):
    def assert_register_handle(self, source: str, want: str):
        atomics = surface_atomics(compile_raw(source))
        self.assertTrue(atomics, "no surface atomic emitted")
        for word, names in atomics:
            with self.subTest(word="%016x" % word):
                self.assertEqual(names, [want])
                self.assertNotEqual((word >> 39) & 0xFF, 0xFF)

    def test_image_atomic_add_on_buffer_takes_handle_register(self):
        self.assert_register_handle(ATOMIC_BUFFER, "suatom_reg")

    def test_image_atomic_exchange_on_2d_takes_handle_register(self):
        self.assert_register_handle(ATOMIC_EXCHANGE_2D, "suatom_reg")

    def test_image_atomic_compare_swap_takes_handle_register(self):
        self.assert_register_handle(ATOMIC_CAS_BUFFER, "suatom_cas_reg")

    def test_image_store_keeps_bound_handle(self):
        words = compile_raw(STORE_BUFFER)
        stores = [w for w in words if w >> 52 == 0xEB2]
        self.assertTrue(stores)
        for w in stores:
            self.assertTrue(matches(w, SUST_IMM), "%016x" % w)
            self.assertEqual((w >> 36) & 0x1FFF, 0xA0 // 4 + 32)


class UamChangesTest(unittest.TestCase):
    def test_suatom_change_reaches_image_atomics(self):
        changes = json.loads(CHANGES.read_text(encoding="utf-8"))["changes"]
        change = next(c for c in changes if c["id"] == SUATOM_CHANGE)
        self.assertIn({"glsl": "imageAtomic"}, change.get("rule", []))


if __name__ == "__main__":
    unittest.main()
