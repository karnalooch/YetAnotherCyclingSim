# Task C05 (Codex): one tested import tool for road sections (consolidation, offline)

Follow `<work>/RULES_EXECUTOR.md`. Project YACS, issue #365. Offline only: no Unreal, MCP, Houdini or GPU. Write only in `tools/road_pipeline_v1` (create `route_import\`, `tests\`). Do not edit or move the existing scripts; they stay as evidence.

## Why
`<work>/REVIEW_critical_20261113.md` (B3): every map batch so far needed two or three UE attempts, each failing on a script detail, and the import tooling is now many `_fixed` copies. The next batches (G2 and later) must run from ONE tool that already contains every accepted fix.

## Sources (read all of them; they are the specification)
`<work>/road_template_v1/import_batch_g1/`: `NOTES_batch_g1.txt`, `prepare_section_import_fixed.py`, `prepare_batch_import_fixed.py`, `stageA_batch_g1_ue.py`, the G1c stage A (`stageA_batch_g1c_ue.py`), `stageB_batch_g1_mcp_fixed3.py`, the G1c stage B and the P3-02 patch stage B (`stageB_patch_p3_02_v7_mcp_fixed.py`), `post_save_check_batch_g1_fixed3.py`, `rollback_batch_g1_fixed.py`, `prepare_audit_v4*.py` / `audit_in_ue_v4*.py`, `derive_seam_class.py`, `derive_seam_traces_v2.py`, the ring proof, `mock_mcp.py`, `test_g1.py`, `test_g1c.py`, all `DIFF_*.txt`; the receipts with their deviation lists: `run_g1_v2`, `run_g1_v3`, `run_g1_v4` (RECEIPT_batch_g1.md), `run_g1c_v1\RECEIPT_batch_g1c.md`, `run_p3_02_v7_v1\RECEIPT_p3_02_v7.md`, `ribbon_fix_v1\RECEIPT_ribbon_nocollision.md`; the diagnoses `diag_seam_v1\REPORT_diag_seam.txt`, `diag_traces_v1\REPORT_diag_traces.txt`; the decisions `sections\P5-07\DECISION_closure_v2_20261112.md`, `sections\P5-06\DECISION_P5-06_v2_20261113.md`; `<work>/tools/Test-YacsPreflight.ps1`, `Invoke-YacsDiskRetention.ps1`.

## Deliver: package `route_import` with one CLI
`route_import.py <command> --batch batch.json` with commands `prepare`, `stage-a`, `stage-b <step>`, `post-check`, `audit-prepare`, `rollback-plan`. A batch file lists operations of three kinds: `new_section` (a generator run folder), `replace_case` (re-save a section: which meshes and which earthworks case), `patch_actors` (replace named meshes and move named actors). Everything section-specific comes from the batch file and the run folders; nothing is hard-wired per section.
Built in, each traceable to its source (a table in the README: rule, source file, receipt that proved it):
- pins and expected-changes; unique earthworks priorities checked against all specs; apply order (the section applied last pins the already-applied neighbour);
- stage A: mesh import options per item kind; kerb OBJ groups (`g`, metres to cm conversion); edge-line meshes get no collision geometry (`remove_collisions`, `CTF_USE_SIMPLE_AS_COMPLEX`); log scan;
- stage B: wait until all actors are loaded before `pre`; one probe per new item kind with a stop; transforms always set with location, rotation and scale; earthworks apply per case with `adopt_existing`, `replaced_actors` readback; seam vertex reads by class (alpha 1 / partial / untouched = `z_before` within 0.01 cm / the accepted one-step vertices); `final_reads` against the immediate reference; seam planes: only probes at least 0.05 m off the plane are judged, ribbon-aware expected z, crack probes at +-0.002 m, offline ring proof; dirty list = the map plus the new packages; never saves by itself;
- fail closed everywhere: a failing gate ends the step with a non-zero exit and the real numbers; no fallback checks.

## Tests (the acceptance)
- Replays: feed the recorded MCP results of the real sessions through the tool's judging code: `run_g1_v4`, `run_g1c_v1` and `run_p3_02_v7_v2` must come out PASS with the same counts as their receipts; `run_g1_v2` and `run_g1_v3` data must be judged the way the accepted diagnoses say (v2's 34 seam vertices are not failures under the class rule; v3's 28 plane samples are not failures under the off-plane rule).
- Injected defects must FAIL: a 1 cm step across a seam, a 5 mm crack, an alpha-1 vertex off by two height steps, a missing actor, an extra dirty package, a duplicate priority, a transform whose scale was reset.
- `prepare` runs for real (read-only on the inputs) for a batch file describing G1c and reproduces its import request item list.
- README: commands, the batch file schema, the rule table, what is still unverified in Unreal. `REPORT_C05.md` with test output and SHA-256 by script.

When done, send the completion message the orchestration preamble asks for.
