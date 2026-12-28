import json
import os
import struct
import tempfile
import unittest
from types import SimpleNamespace

from tests.paths import add_tool_paths

add_tool_paths()

import o2n_shbuild

CONTROL_BYTES = 0x60
CODE_BYTES = 16


def control(viewport_relative: bool = False) -> bytes:
    ctl = bytearray(CONTROL_BYTES)
    struct.pack_into("<I", ctl, 0x38, CODE_BYTES)
    ctl[0x5A] = 1 if viewport_relative else 0
    return bytes(ctl)


class Extraction:
    def __init__(self, root: str, stages: dict):
        self.opts = SimpleNamespace(
            extract=os.path.join(root, "extract"),
            work=os.path.join(root, "work"),
            gs_masks={},
        )
        os.makedirs(os.path.join(self.opts.extract, "parts"))
        os.makedirs(os.path.join(self.opts.work, "glsl"))
        self.rows = {}
        blob = bytearray()
        for key, stage in stages.items():
            self.rows[key] = (stage, "p0", len(blob), CONTROL_BYTES, CODE_BYTES)
            blob += control() + bytes(CODE_BYTES)
        with open(os.path.join(self.opts.extract, "parts", "p0"), "wb") as f:
            f.write(blob)

    def translated(self, key: str, **fields):
        with open(os.path.join(self.opts.work, "glsl", key + ".json"), "w") as f:
            json.dump(dict({"key": key, "stage": "gs"}, **fields), f)


GS = "00000000000000a1"
VS = "00000000000000a2"


class GeometryInputTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.x = Extraction(self.tmp.name, {GS: "gs", VS: "vs"})

    def tearDown(self):
        self.tmp.cleanup()

    def jobs(self):
        made = o2n_shbuild.make_jobs(self.x.opts, self.x.rows, [GS, VS])
        return {j["key"]: j for j in made}

    def test_new_geometry_job_reads_triangles(self):
        self.assertEqual(self.jobs()[GS]["gs_input"], "triangles")

    def test_geometry_job_saved_without_input_reads_triangles(self):
        with open(os.path.join(self.x.opts.work, "jobs.json"), "w") as f:
            json.dump([{"key": GS, "stage": "gs", "stage_bank": 6, "code": "x"}], f)
        self.assertEqual(self.jobs()[GS]["gs_input"], "triangles")

    def test_other_stages_name_no_geometry_input(self):
        self.assertNotIn("gs_input", self.jobs()[VS])

    def test_geometry_shader_translated_for_points_is_stale(self):
        jobs = list(self.jobs().values())
        self.x.translated(GS, gs_input="points", gs_viewport_relative=False, gs_attributes=None)
        self.assertEqual([j["key"] for j in o2n_shbuild.gs_stale(self.x.opts, jobs)], [GS])

    def test_geometry_shader_translated_for_triangles_is_kept(self):
        jobs = list(self.jobs().values())
        self.x.translated(GS, gs_input="triangles", gs_viewport_relative=False, gs_attributes=None)
        self.assertEqual(o2n_shbuild.gs_stale(self.x.opts, jobs), [])


if __name__ == "__main__":
    unittest.main()
