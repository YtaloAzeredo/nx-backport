import gzip
import json
import os
import tempfile
import unittest
from types import SimpleNamespace

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shbuild

COMPILER_ATTRIBUTES = 16


def vertex_source(locations: list[int]) -> bytes:
    decls = "".join("layout (location = %d) in vec4 in_attr%d;\n" % (loc, loc) for loc in locations)
    uses = " + ".join("in_attr%d.x" % loc for loc in locations)
    return ("#version 460\n%svoid main() { gl_Position = vec4(%s); }\n" % (decls, uses)).encode()


def declared(source: bytes) -> dict[int, int]:
    out = {}
    for line in source.decode().splitlines():
        if line.startswith("layout (location = ") and " in_attr" in line:
            loc = int(line.split("= ")[1].split(")")[0])
            out[int(line.rsplit("in_attr", 1)[1].rstrip(";"))] = loc
    return out


class AttributeRemapTest(unittest.TestCase):
    def test_attributes_past_the_compilers_16_take_free_locations_below_it(self):
        src = vertex_source([0, 3, 4, 9, 14, 15, 16])
        out, pairs = o2n_shbuild.remap_attrs(src)
        self.assertEqual(pairs, [[16, 1]])
        self.assertEqual(declared(out), {0: 0, 3: 3, 4: 4, 9: 9, 14: 14, 15: 15, 16: 1})
        self.assertIn(b"in_attr16.x", out)

    def test_several_past_15_go_to_the_lowest_free_locations_in_order(self):
        src = vertex_source([0, 1, 2, 3, 4, 5, 9, 10, 13, 14, 15, 16, 20, 31])
        out, pairs = o2n_shbuild.remap_attrs(src)
        self.assertEqual(pairs, [[16, 6], [20, 7], [31, 8]])
        self.assertTrue(all(loc < COMPILER_ATTRIBUTES for loc in declared(out).values()))

    def test_a_shader_within_16_locations_is_left_as_it_is(self):
        src = vertex_source([0, 1, 15])
        self.assertEqual(o2n_shbuild.remap_attrs(src), (src, []))

    def test_a_shader_with_no_free_location_is_left_as_it_is(self):
        src = vertex_source(list(range(17)))
        self.assertEqual(o2n_shbuild.remap_attrs(src), (src, []))


class StoredRemapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.opts = SimpleNamespace(work=self.tmp.name, j=2)
        os.makedirs(os.path.join(self.tmp.name, "glsl"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, key: str, stage: str, source: bytes, packed: bool) -> None:
        gd = os.path.join(self.tmp.name, "glsl")
        with open(os.path.join(gd, key + ".json"), "w") as f:
            json.dump({"key": key, "stage": stage}, f)
        if packed:
            with open(os.path.join(gd, key + ".glsl.gz"), "wb") as f:
                f.write(gzip.compress(source))
        else:
            with open(os.path.join(gd, key + ".glsl"), "wb") as f:
                f.write(source)

    def meta(self, key: str) -> dict:
        with open(os.path.join(self.tmp.name, "glsl", key + ".json")) as f:
            return json.load(f)

    def test_a_translated_vertex_shader_is_stored_remapped_with_its_pairs(self):
        self.write("a", "vs", vertex_source([0, 16]), packed=False)
        o2n_shbuild.pack_glsl(self.opts, "a")
        self.assertEqual(declared(o2n_shbuild.read_glsl(self.opts, "a")), {0: 0, 16: 1})
        self.assertEqual(self.meta("a")["attr_remap"], [[16, 1]])

    def test_a_vertex_shader_stored_before_the_remap_is_remapped_once(self):
        self.write("b", "vs", vertex_source([0, 1, 17]), packed=True)
        jobs = [{"key": "b", "stage": "vs"}]
        self.assertEqual(o2n_shbuild.remap_stored(self.opts, jobs), 1)
        self.assertEqual(declared(o2n_shbuild.read_glsl(self.opts, "b")), {0: 0, 1: 1, 17: 2})
        self.assertEqual(self.meta("b")["attr_remap"], [[17, 2]])
        self.assertEqual(o2n_shbuild.remap_stored(self.opts, jobs), 0)
        self.assertEqual(self.meta("b")["attr_remap"], [[17, 2]])

    def test_inputs_of_other_stages_keep_their_locations(self):
        src = vertex_source([0, 16, 20])
        self.write("c", "ps", src, packed=False)
        o2n_shbuild.pack_glsl(self.opts, "c")
        self.assertEqual(o2n_shbuild.read_glsl(self.opts, "c"), src)
        self.assertNotIn("attr_remap", self.meta("c"))


if __name__ == "__main__":
    unittest.main()
