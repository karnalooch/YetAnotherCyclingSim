"""YACS issue #365 offline import preparation and recorded-readback validation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "route_import"))

from judging import GateError, require
from prepare import ROOT, build, read, write_new
from replay import replay_import, replay_patch
from stage_a import generate
from stage_b import StageB
from aftercare import post_check, audit_prepare, rollback_plan


def run_dir(batch, arg):
    value = arg or batch.get("run_dir")
    require(value, "--run or batch.run_dir is required")
    path = Path(value)
    require(path.resolve().is_relative_to(ROOT.resolve()), f"run outside {ROOT}")
    return path


def main(argv=None, *, call_fn=None, sleep=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("prepare", "stage-a", "stage-b", "post-check", "audit-prepare", "rollback-plan"):
        x = sub.add_parser(name)
        x.add_argument("--batch", required=True)
        x.add_argument("--run")
        if name == "stage-b":
            x.add_argument("step", choices=("pre", "probe", "scene", "earthworks", "final_reads", "traces", "ribbon", "inventory", "replay"))
            x.add_argument("--session")
            x.add_argument("--confirm-probe", action="store_true")
        if name == "post-check":
            x.add_argument("--session")
    a = p.parse_args(argv)
    batch = read(a.batch)
    require(batch.get("schema") == "yacs.route_import.batch.v1", "batch schema mismatch")
    run = run_dir(batch, a.run)
    if a.command == "prepare":
        doc = build(a.batch, run)
        out = {"status": "PREPARED", "run": str(run), "items": len(doc["items"]), "posts": len(doc["post_instances"]), "apply_order": doc.get("apply_order", [])}
    elif a.command == "stage-a":
        out = generate(a.batch, run)
    elif a.command == "stage-b":
        if a.step == "replay":
            source = batch.get("recorded_run")
            require(source, "batch.recorded_run missing")
            types = {x["type"] for x in batch["operations"]}
            out = replay_patch(source) if types == {"patch_actors"} else replay_import(source)
        else:
            options = {"batch_path": a.batch, "session": a.session, "call_fn": call_fn, "mock": call_fn is not None}
            if sleep is not None:
                options["sleep"] = sleep
            out = StageB(batch, run, **options).run_step(a.step, confirm_probe=a.confirm_probe)
    elif a.command == "post-check":
        if a.session or call_fn is not None:
            options = {"batch_path": a.batch, "session": a.session, "call_fn": call_fn, "mock": call_fn is not None}
            if sleep is not None:
                options["sleep"] = sleep
            out = StageB(batch, run, **options).post_check()
        else:
            out = post_check(batch, run)
    elif a.command == "audit-prepare":
        out = audit_prepare(batch, run)
    else:
        out = rollback_plan(batch, run)
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (GateError, FileNotFoundError, KeyError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(2)
