"""Prepare the single Stage A Unreal Python entrypoint; never launch Unreal here."""
from __future__ import annotations

import json
from pathlib import Path

from judging import require
from prepare import ROOT, read, write_new


def generate(batch_path, run_dir):
    batch, run = read(batch_path), Path(run_dir)
    require(run.resolve().is_relative_to(ROOT.resolve()), "run outside writable root")
    request = read(run / "import_request_v1.json")
    require(request["source_batch"]["path"] == str(Path(batch_path)), "run belongs to another batch")
    out = run / "stage_a"
    require(not out.exists(), f"stage_a already generated: {out}")
    out.mkdir(parents=True)
    template = Path(__file__).with_name("stage_a_template.py").read_text(encoding="utf-8")
    require(template.count("__RUN_DIR__") >= 1, "stage A placeholder missing")
    script = out / "stage_a_run.py"
    script.write_text(template.replace("__RUN_DIR__", str(run).replace("\\", "/")), encoding="utf-8")
    audit = read(batch["audit_base_spec"]) if batch.get("audit_base_spec") else {}
    spec = {k: audit[k] for k in ("project", "consumer", "level", "external_plugin", "plugin_files", "quality_reference", "quality_cvars", "protected") if k in audit}
    spec["abort_flag_path"] = str(out / "guard" / "ABORT_RESERVE.json")
    spec["guard"] = audit.get("guard", {})
    spec["stage_a_writes"] = "new mesh packages only; no map save"
    spec["save_authorized"] = False
    write_new(out / "spec.json", spec)
    return {"status": "GENERATED_NOT_RUN", "script": str(script), "items": len(request["items"]), "runnable": request["runnable"]}
