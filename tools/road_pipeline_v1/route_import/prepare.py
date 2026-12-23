"""Offline section preparation from pinned generator folders."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from _legacy_prepare_section import build_section
from judging import GateError, priorities, require


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pin(path):
    p = Path(path)
    require(p.is_file(), f"missing pinned input {p}")
    return {"path": str(p), "sha256": sha(p), "bytes": p.stat().st_size}


def write_new(path, value):
    p = Path(path)
    require(not p.exists(), f"refusing to overwrite {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def build(batch_path, output_dir):
    batch_path, output_dir = Path(batch_path), Path(output_dir)
    require(output_dir.resolve().is_relative_to(ROOT.resolve()), f"output must be under {ROOT}")
    require(not output_dir.exists(), f"output already exists: {output_dir}")
    batch = read(batch_path)
    require(batch.get("schema") == "yacs.route_import.batch.v1", "batch schema mismatch")
    ops = batch["operations"]
    require(bool(ops), "empty operation list")
    require(len({o.get("key") for o in ops}) == len(ops), "duplicate operation key")
    if all(o.get("type") == "patch_actors" for o in ops):
        return build_actor_patches(batch_path, output_dir, batch)
    params = read(batch["source_params"])
    params["offline_replay"] = bool(batch.get("offline_replay", False))
    params["import_tag"] = batch["import_tag"]
    require(all(o.get("type") in ("new_section", "replace_case", "patch_actors") for o in ops), "unknown operation type")
    if any(o["type"] == "patch_actors" for o in ops):
        raise GateError("patch_actors preparation requires a pinned actor manifest; this implementation has no safe adapter")
    sections = []
    for o in ops:
        sec = dict(o["section"])
        require(sec.get("key") == o["key"], f"{o['key']}: section key differs")
        desc = build_section(params, sec, output_dir / "sections")
        desc["operation"] = o["type"]
        desc["replace"] = o["type"] == "replace_case"
        if desc["replace"]:
            prior_request = read(params["g1_request"])
            old_items = {(i["section"], i["id"]): i for i in prior_request["items"]}
            for item in desc["items"]:
                old = old_items.get((item["section"], item["id"]))
                require(old is not None, f"{item['section']}:{item['id']}: old item missing in pinned request")
                item["old_object_path"] = old["object_path"]
                item["old_tags"] = old["tags"]
                item["old_asset_path"] = old["asset_path"]
                item["old_triangles"] = old["expected_triangles"]
                item["label"] = old["label"]
        sections.append(desc)
    occupied = []
    for spec_path in batch.get("existing_specs", []):
        spec = read(spec_path)
        occupied.append((spec["case"], [p["priority"] for p in spec["patches"]]))
    declared = [(x["case"], x["priorities"]) for x in batch.get("existing_cases", [])]
    if declared:
        actual = sorted(float(p) for _, ps in occupied for p in ps)
        stated = sorted(float(p) for _, ps in declared for p in ps)
        require(actual == stated, f"declared existing priorities {stated} differ from specs {actual}")
    priorities([(s["case"], s["earthworks"]["priorities"]) for s in sections], occupied)
    cases = [s["case"] for s in sections]
    require(len(set(cases)) == len(cases), "duplicate earthworks case")
    for index, s in enumerate(sections):
        for dep in s["depends_on_case"]:
            require(dep in cases or dep in {c for c, _ in occupied}, f"{s['key']}: unpinned dependency {dep}")
            if dep in cases:
                require(cases.index(dep) < index, f"{s['key']}: dependency {dep} must be applied before this section")
    items = [i for s in sections for i in s["items"]]
    require(len({i["asset_path"] for i in items}) == len(items), "duplicate mesh package")
    require(len({i["label"] for i in items if i["kind"] != "post"}) == sum(i["kind"] != "post" for i in items), "duplicate actor label")
    map_pin = batch["map"]
    if not batch.get("offline_replay", False):
        require(sha(map_pin["path"]) == map_pin["sha256"], "live map SHA differs from batch pin")
    request = {
        "schema": "yacs.route_import.request.v1", "runnable": not batch.get("offline_replay", False),
        "source_batch": pin(batch_path), "import_tag": batch["import_tag"], "map": map_pin,
        "operations": [{"key": s["key"], "type": s["operation"], "case": s["case"]} for s in sections],
        "apply_order": cases, "sections": [{k: v for k, v in s.items() if k not in ("items", "posts", "sources", "all_item_pins", "all_posts")} for s in sections],
        "items": items, "post_instances": [p for s in sections for p in s["posts"]],
        "materials": batch["materials"], "tolerances": batch["tolerances"], "collision": batch["collision"],
        "expected_save_list": sorted({map_pin["package"]} | {i["asset_path"] for i in items} |
                                     {x for s in sections for x in s["earthworks"]["expected_texture_packages"]}),
    }
    write_new(output_dir / "import_request_v1.json", request)
    write_new(output_dir / "expected_changes_v1.json", {
        "schema": "yacs.route_import.expected_changes.v1", "map_changed": map_pin["path"],
        "new_mesh_packages": [i["asset_path"] for i in items],
        "new_texture_packages": [x for s in sections for x in s["earthworks"]["expected_texture_packages"]],
        "removed_packages": [], "expected_save_list": request["expected_save_list"],
        "note": "Compare against a tree snapshot taken before Stage A; never delete an old package."})
    return request


def build_actor_patches(batch_path, output_dir, batch):
    """Pin explicit actor rows; no section geometry or earthworks is inferred."""
    require(not any(o.get("type") != "patch_actors" for o in batch["operations"]),
            "patch_actors cannot share a batch with earthworks operations")
    patches, assets, moves = [], [], []
    for op in batch["operations"]:
        manifest = op.get("manifest")
        require(manifest and Path(manifest).is_file(), f"{op['key']}: pinned actor manifest missing")
        expected_pin = op.get("manifest_sha256")
        require(expected_pin and sha(manifest) == expected_pin, f"{op['key']}: actor manifest SHA mismatch")
        rows = read(manifest)
        require(rows.get("schema") == "yacs.route_import.actor_manifest.v1", "actor manifest schema mismatch")
        for row in rows.get("replacements", []):
            row = dict(row)
            if row.get("new_material_keys"):
                row["new_materials"] = [batch["materials"][key]["object_path"] for key in row["new_material_keys"]]
            require(row.get("label") and row.get("old_mesh") and row.get("new_mesh"), "replacement needs label and both meshes")
            require(row.get("old_materials") is not None and row.get("new_materials") is not None,
                    f"{row['label']}: material slots must be pinned")
            require(row.get("tags") is not None and row.get("folder") is not None and row.get("transform"),
                    f"{row['label']}: full actor state must be pinned")
            patches.append(dict(row, operation=op["key"]))
            if row["new_mesh"] != row["old_mesh"]:
                asset = row.get("asset")
                require(asset and asset.get("object_path") == row["new_mesh"], f"{row['label']}: new mesh asset record missing")
                assets.append(asset)
        for row in rows.get("moves", []):
            require(row.get("label") and row.get("before") and row.get("after"), "move requires label and both full transforms")
            moves.append(dict(row, operation=op["key"]))
    require(patches or moves, "empty actor patch manifest")
    labels = [p["label"] for p in patches] + [m["label"] for m in moves]
    require(len(labels) == len(set(labels)), "actor label appears twice in patch batch")
    require(len({a["asset_path"] for a in assets}) == len(assets), "duplicate new mesh package")
    map_pin = batch["map"]
    if not batch.get("offline_replay", False):
        require(sha(map_pin["path"]) == map_pin["sha256"], "live map SHA differs from batch pin")
    request = {
        "schema": "yacs.route_import.request.v1", "runnable": not batch.get("offline_replay", False),
        "source_batch": pin(batch_path), "map": map_pin, "operations": batch["operations"],
        "actor_patches": patches, "actor_moves": moves, "items": assets, "post_instances": [],
        "sections": batch.get("sections", []), "collision": batch.get("collision", {}),
        "materials": batch.get("materials", {}), "tolerances": batch["tolerances"],
        "expected_save_list": sorted({map_pin["package"]} | {a["asset_path"] for a in assets}),
        "landscape_ref": batch.get("landscape_ref"), "toolset": batch.get("toolset"),
    }
    write_new(output_dir / "import_request_v1.json", request)
    write_new(output_dir / "expected_changes_v1.json", {
        "schema": "yacs.route_import.expected_changes.v1", "map_changed": map_pin["path"],
        "new_mesh_packages": [a["asset_path"] for a in assets], "new_texture_packages": [],
        "removed_packages": [], "expected_save_list": request["expected_save_list"],
        "note": "Read-only source inputs; actor replacements and moves require live readback before any save."})
    return request
