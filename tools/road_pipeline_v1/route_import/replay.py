"""Rejudge frozen MCP readbacks from the accepted G1 sessions."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from judging import GateError, check_dirty, check_transform, compare_read, require, seam_plane, seam_vertices
import os


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def trace_index(transcript):
    found = defaultdict(list)
    with Path(transcript).open(encoding="utf-8") as stream:
        for line in stream:
            if 'trace_world' not in line:
                continue
            rec = json.loads(line)
            call = rec.get("request", {}).get("params", {}).get("arguments", {})
            if call.get("tool_name") != "trace_world":
                continue
            start = call["arguments"]["start"]
            contents = rec.get("response", {}).get("result", {}).get("content", [])
            value = None
            if contents:
                value = json.loads(contents[0]["text"]).get("returnValue")
            k = (round(start["x"], 3), round(start["y"], 3))
            found[k].append((float(start["z"]), value))
    return found


def matching_hits(samples, index):
    hits = []
    for s in samples:
        if s["z_expected_cm"] is None:
            hits.append(None)
            continue
        x, y = s["xy"]
        k = (round(x, 3), round(y, 3))
        start = float(s["z_expected_cm"]) + 50.0
        choices = [p for p in index.get(k, []) if abs(p[0]-start) < 0.02]
        require(choices, f"no recorded MCP trace for {s['id']} at {k}, start z {start:.4f}")
        response = choices[-1][1]
        hits.append(None if response is None or isinstance(response, bool) or not isinstance(response, (float, int)) else start-response)
    return hits


def replay_import(run):
    run = Path(run)
    request = load(run / "import_request_v1.json")
    final = load(run / "stageB_final_reads.json")
    earth = load(run / "stageB_earthworks.json")
    inventory = load(run / "stageB_inventory.json")
    require(final.get("status") == "FINAL_OK" and earth.get("status") == "EARTHWORKS_OK", "recorded stage statuses failed")
    read_count, cases = 0, {}
    for sec in request["sections"]:
        case = sec["case"]
        cases[case] = {}
        for name, info in sec["reads"].items():
            source = load(info["path"])
            actual = final["cases"][case][name]["z_cm"]
            before = earth["cases"][case]["z_before"].get(name)
            verdict = compare_read(source, actual, before)
            require(verdict["pass"] or final["cases"][case][name].get("status") == "EXCEEDED_EXPLAINED",
                    f"{case}/{name}: max {verdict['max_dev_cm']} cm, over {verdict['over_tolerance']}")
            cases[case][name] = verdict
            read_count += 1
    sv = load(request["seam_vertices"]["file"]["path"])
    sv["tolerance_lsb"] = request["seam_vertices"]["tolerance_lsb"]
    cls = load(run / "seam_class_v1.json")
    before = load(run / "stageB_seam_z_before.json")["z_cm"]
    z = [r["z"] for r in final["seam_vertices"]["rows"]]
    vertex = seam_vertices(z, sv, cls, before, allow_invalid_old_baseline="g1c" in run.name)
    require(vertex["pass"], f"seam vertices: {len(vertex['fails'])} fails, indices {vertex['fails'][:10]}")
    plan = load(run / "seam_traces_v2.json")
    proof = load(run / "ring_proof_v1.json")
    index = trace_index(run / "mcp_raw" / "transcript.jsonl")
    planes = {}
    for pl in plan["planes"]:
        hits = matching_hits(pl["samples"], index)
        verdict = seam_plane(pl["samples"], hits, tolerance_cm=plan["tolerance_cm"],
                             step_tolerance_cm=plan["seam_step_tolerance_cm"], ring_ok=proof["planes"][pl["name"]]["ok"])
        require(verdict["pass"], f"seam {pl['name']}: missing {len(verdict['missing'])}, over {len(verdict['over'])}, step {len(verdict['step_over'])}")
        planes[pl["name"]] = {k: v for k, v in verdict.items() if k not in ("missing", "over", "step_over")}
    dirty = check_dirty(inventory["dirty"], request["expected_save_list"])
    return {"status": "PASS", "run": run.name, "read_sets": read_count, "vertices": vertex["n"],
            "vertex_one_step": vertex["one_step"], "vertex_recorded_only": vertex["recorded_not_judged"],
            "planes": planes, "dirty_packages": dirty}


def replay_patch(run):
    run = Path(run)
    request = load(run / "import_request_v1.json")
    patch = load(run / "stageB_patch.json")
    inventory = load(run / "stageB_inventory.json")
    require(patch.get("status") == "PATCH_OK", "patch record failed")
    require(len(patch["logs"]) == len(request["items"]), "replaced mesh count mismatch")
    for name, record in patch["logs"].items():
        check_transform(record["new_state"], record["old"],
                        location_tol=request["tolerances"]["location_cm"], scale_tol=request["tolerances"]["scale"])
        require(record["tags_ok"] and record["overrides_equal_old"] and record["mesh_ok"] and record["coll_equal_old"] and record["body_ok"],
                f"{name}: replacement state differs")
    post = patch["post"]
    want = request["post_change"]
    check_transform(post["new_state"], {"location": want["new_location_ue_cm"],
                                         "scale": want["scale"], "rotation": post["old"]["rotation"]},
                    location_tol=request["tolerances"]["location_cm"], scale_tol=request["tolerances"]["scale"])
    require(abs(post["dz_cm"] - want["dz_cm"]) <= request["tolerances"]["location_cm"], "post z delta mismatch")
    dirty = check_dirty(inventory["dirty"], request["expected_save_list"])
    return {"status": "PASS", "run": run.name, "replaced_meshes": len(patch["logs"]),
            "moved_posts": 1, "post_dz_cm": post["dz_cm"], "dirty_packages": dirty}


def replay_g1_v2_diagnosis(base):
    base = Path(base)
    old = load(base / "run_g1_v2" / "stageB_final_reads.json")["seam_vertices"]["rows"]
    accepted = load(base / "run_g1_v4" / "stageB_final_reads.json")["seam_vertices"]["rows"]
    require(len(old) == len(accepted) and all(a["xy"] == b["xy"] and a["z"] == b["z"] for a, b in zip(old, accepted)),
            "v2 vertices differ from the same map replay v4")
    request = load(base / "run_g1_v4" / "import_request_v1.json")
    sv = load(request["seam_vertices"]["file"]["path"])
    sv["tolerance_lsb"] = request["seam_vertices"]["tolerance_lsb"]
    cls = load(base / "run_g1_v4" / "seam_class_v1.json")
    before = load(base / "run_g1_v3" / "stageB_seam_z_before.json")["z_cm"]
    result = seam_vertices([r["z"] for r in old], sv, cls, before)
    require(result["pass"], f"v2 class rejudge has {len(result['fails'])} failures")
    require(len(load(base / "run_g1_v2" / "stageB_final_reads.json")["seam_vertices"]["fails"]) == 34,
            "v2 original failure count differs from diagnosis")
    return {"status": "PASS", "run": "run_g1_v2", "original_failures": 34,
            "class_failures": len(result["fails"]), "vertices": result["n"]}


def replay_g1_v3_diagnosis(base):
    base = Path(base)
    old_run = base / "run_g1_v3"
    old_req = load(old_run / "import_request_v1.json")
    old_plan = load(old_req["seam_traces"]["file"]["path"])
    new_plan = load(base / "run_g1_v4" / "seam_traces_v2.json")
    proof = load(base / "run_g1_v4" / "ring_proof_v1.json")
    index = trace_index(old_run / "mcp_raw" / "transcript.jsonl")
    by_name = {x["name"]: x for x in new_plan["planes"]}
    summary = {}
    for plane in old_plan:
        upgraded = {x["id"]: x for x in by_name[plane["name"]]["samples"] if x["kind"] != "crack"}
        samples = []
        for s in plane["samples"]:
            require(s["id"] in upgraded, f"old sample {s['id']} missing from accepted plan")
            n = dict(s)
            n["kind"] = upgraded[s["id"]]["kind"]
            n["alt_ribbon_z_cm"] = upgraded[s["id"]]["alt_ribbon_z_cm"]
            samples.append(n)
        hits = matching_hits(samples, index)
        result = seam_plane(samples, hits, tolerance_cm=0.5, step_tolerance_cm=0.5,
                            ring_ok=proof["planes"][plane["name"]]["ok"], require_crack=False)
        require(result["pass"], f"v3 plane {plane['name']}: over {len(result['over'])}, step {len(result['step_over'])}, missing {len(result['missing'])}")
        summary[plane["name"]] = {"judged": result["judged"], "over": len(result["over"]), "step_over": len(result["step_over"])}
    original = load(old_run / "stageB_traces.json")["seams"]
    orig_over = sum(len(x["over"]) for x in original.values())
    require(orig_over == 28, f"v3 original over count {orig_over} != 28")
    return {"status": "PASS", "run": "run_g1_v3", "original_over": orig_over, "class_planes": summary}
