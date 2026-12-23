import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "route_import"))

from judging import GateError, check_actor_set, check_dirty, check_transform, priorities, seam_plane, seam_vertex
from replay import (load, matching_hits, replay_g1_v2_diagnosis, replay_g1_v3_diagnosis,
                    replay_import, replay_patch, trace_index)

WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence
SOURCE = WORK / 'road_template_v1' / 'import_batch_g1'
if not SOURCE.is_dir():
    raise unittest.SkipTest('historical run evidence not found; set YACS_WORK_ROOT to the folder that holds road_template_v1/import_batch_g1')


class Replays(unittest.TestCase):
    def test_g1_v4(self):
        r = replay_import(SOURCE / "run_g1_v4")
        self.assertEqual((r["vertices"], r["vertex_one_step"], r["dirty_packages"]), (181, 12, 44))
        self.assertEqual([x["judged"] for x in r["planes"].values()], [163, 104, 98])

    def test_g1c(self):
        r = replay_import(SOURCE / "run_g1c_v1")
        self.assertEqual((r["vertices"], r["vertex_one_step"], r["vertex_recorded_only"], r["dirty_packages"]), (337, 29, 3, 16))
        self.assertEqual([x["judged"] for x in r["planes"].values()], [157, 163])

    def test_p3_patch(self):
        r = replay_patch(SOURCE / "run_p3_02_v7_v2")
        self.assertEqual((r["replaced_meshes"], r["moved_posts"], r["dirty_packages"]), (3, 1, 4))

    def test_g1_v2_diagnosis(self):
        self.assertEqual(replay_g1_v2_diagnosis(SOURCE)["class_failures"], 0)

    def test_g1_v3_diagnosis(self):
        r = replay_g1_v3_diagnosis(SOURCE)
        self.assertEqual(r["original_over"], 28)
        self.assertEqual(sum(x["over"] + x["step_over"] for x in r["class_planes"].values()), 0)

    def test_prepare_g1c_item_list(self):
        actual = load(ROOT / "run_prepare_g1c_v3" / "import_request_v1.json")
        proven = load(SOURCE / "run_g1c_v1" / "import_request_v1.json")
        fields = ("section", "id", "kind", "asset_path", "expected_triangles")
        self.assertEqual([{k: i[k] for k in fields} for i in actual["items"]],
                         [{k: i[k] for k in fields} for i in proven["items"]])
        self.assertEqual(len(actual["post_instances"]), 99)


class InjectedDefects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded_run = SOURCE / "run_g1_v4"
        cls.plan = load(cls.recorded_run / "seam_traces_v2.json")
        cls.index = trace_index(cls.recorded_run / "mcp_raw" / "transcript.jsonl")

    def test_one_centimetre_seam_step_fails(self):
        samples = self.plan["planes"][0]["samples"]
        hits = matching_hits(samples, self.index)
        i = next(i for i, s in enumerate(samples) if s["kind"] == "probe" and hits[i] is not None)
        hits[i] += 1.0
        r = seam_plane(samples, hits, tolerance_cm=0.5, step_tolerance_cm=0.5, ring_ok=True)
        self.assertFalse(r["pass"])
        self.assertGreaterEqual(len(r["over"]), 1)

    def test_five_millimetre_crack_fails(self):
        samples = self.plan["planes"][0]["samples"]
        hits = matching_hits(samples, self.index)
        i = next(i for i, s in enumerate(samples) if s["kind"] == "crack")
        hits[i] = None  # a 5 mm open crack gives a fall-through/no pavement hit at the +/-2 mm probe
        r = seam_plane(samples, hits, tolerance_cm=0.5, step_tolerance_cm=0.5, ring_ok=True)
        self.assertFalse(r["pass"])
        self.assertEqual(len(r["missing"]), 1)

    def test_alpha_one_two_steps_fails(self):
        run = self.recorded_run
        request = load(run / "import_request_v1.json")
        sv = load(request["seam_vertices"]["file"]["path"])
        cls = load(run / "seam_class_v1.json")
        before = load(run / "stageB_seam_z_before.json")["z_cm"]
        live = load(run / "stageB_final_reads.json")["seam_vertices"]["rows"]
        i = next(i for i, row in enumerate(cls["rows"]) if row["class"] == "alpha1" and not sv["one_step"][i])
        r = seam_vertex(live[i]["z"] + 2*sv["lsb_cm"], i, sv, cls, before[i])
        self.assertFalse(r["pass"])

    def test_missing_actor_fails(self):
        with self.assertRaisesRegex(GateError, "missing"):
            check_actor_set(["A"], ["A", "B"])

    def test_extra_dirty_package_fails(self):
        with self.assertRaisesRegex(GateError, "extra"):
            check_dirty({"map": True, "unexpected": True}, ["map"])

    def test_duplicate_priority_fails(self):
        with self.assertRaisesRegex(GateError, "duplicate priority"):
            priorities([("new", [1012, 1013])], [("existing", [1013])])

    def test_reset_scale_fails(self):
        expected = {"location": [0, 0, 1], "rotation": [0, 0, 0], "scale": [1.0093, 1.0093, 1]}
        actual = {**expected, "scale": [1, 1, 1]}
        with self.assertRaisesRegex(GateError, "scale error"):
            check_transform(actual, expected)


if __name__ == "__main__":
    unittest.main()
