# Road section import, C05 offline tool

> Published copy (draft). Local drive paths were replaced: historical run evidence is read from the folder named by the environment variable `YACS_WORK_ROOT` (default `work`). The tests are skipped when that evidence is missing, and the fixture builders and earlier run folders they use are not part of this folder. The tool was made for the older BTIB based road; a new road source is being worked on. It claims no contact, visual or performance PASS.

Issue #365, M3. This is one data-driven CLI with a Stage B MCP executor, a pinned actor-patch adapter, a read-only post-check and offline audit/rollback plans. Its three end-to-end flows pass against historical mocks. **No call from this new CLI has run in Unreal or a live MCP session.** A live G2 import or map save requires the normal heavy-workflow gates and fresh operator review; this folder authorizes neither.

## Commands

Use `python -I -B` for every command.

```text
route_import.py prepare --batch batch.json [--run new_run_dir]
route_import.py stage-a --batch batch.json [--run prepared_run_dir]
route_import.py stage-b replay --batch batch.json [--run prepared_run_dir]
route_import.py stage-b <pre|probe|scene|earthworks|final_reads|traces|ribbon|inventory> --batch batch.json --run prepared_run_dir --session initialized_mcp_session [--confirm-probe for scene]
route_import.py post-check --batch batch.json [--run prepared_run_dir] [--session fresh_initialized_mcp_session]
route_import.py audit-prepare --batch batch.json
route_import.py rollback-plan --batch batch.json
```

`prepare` reads source inputs and creates a new run folder under this directory. It refuses an existing run folder and pins the batch SHA. `stage-a` writes a UE Python script/spec but does not launch it. The eight Stage B steps require the prepared request and run in order; `probe` stops for review and `scene` needs `--confirm-probe`. A failing step exits nonzero, writes no success record, and requires discarding that editor state. `stage-b replay` rejudges historical MCP results with the same pure `judging.py` gates used by live Stage B. The CLI never calls `save_assets` or launches Unreal. A real session must already be initialized through the proven MCP client and must satisfy `RULES_EXECUTOR.md` preflight and heavy lock before this CLI is used.

`post-check` with `--session` reads the fresh scene and packages without writing; a live call additionally requires `map_after` and `save_receipt` pins in a post-save derivative batch. Without a session it reports only a pinned historical post-save record (`RECORDED_PASS_ONLY`), or `NOT_RUN` when no record exists. `audit-prepare` carries forward the pinned base frame plan and lists the new inspection targets; `rollback-plan` lists packages and backup requirements. Both are plans, not visual acceptance or a restore drill.

`batch_g1c_mock_v1.json`, `batch_p3_patch_v3.json`, and `batch_masonry_patch_v4.json` are offline test batches. `run_prepare_g1c_v3` is the earlier G1c preparation proof. Numbered mock runs preserve attempts; tests always create a new numbered run. The masonry batch targets six pilot/P3-02 parapet and kerb actors. Its material instance path is a **fictional mock path** and its pilot current-material/folder expectations are inferred from the earlier inventory plus accepted look-session materials; it is `offline_replay=true` and cannot be used live.

## Batch schema v1

Required fields:

- `schema`: `yacs.route_import.batch.v1`.
- `run_dir`: new output folder under this project; `--run` overrides it.
- `source_params`: historical parameter JSON used by the copied section preparer for `new_section` and `replace_case`.
- `import_tag`: provenance tag for newly authored actors.
- `map`: `{path, sha256, package}`. A live batch must match the map SHA; `offline_replay=true` yields a non-runnable request.
- `existing_specs`: paths of all already applied earthworks specs except a case explicitly being replaced. Priorities are read from these specs and checked against every new spec. `existing_cases`, if supplied, is an independent assertion of the occupied priority list.
- `operations`: ordered objects `{type, key, section}` for `new_section`/`replace_case`, or `{type:"patch_actors", key, manifest, manifest_sha256}` for actor patches. A section follows the proven G1c section parameter shape: `key`, `dir`, `run`, `gates`, `ordinal`, `mesh_folder`, `probe_item`, optional `only_items`, and `depends_on_case`. Every dependency in the current batch must appear earlier in apply order. A patch batch uses a separate pinned `yacs.route_import.actor_manifest.v1` with `replacements` and `moves`; mixed earthworks/actor-patch batches fail closed.
- `materials`, `tolerances`, `collision`: tables from the accepted import parameters; the tool does not tune their values.

For a live Stage B section batch, also supply `toolset`, `landscape_ref`, `actors_before`, `dirty_universe`, `seam_evidence` (`vertices`, `class`, `traces`, `ring_proof`), and a pinned `pre_patch_baseline` for any replacement case. The `dirty_universe` must contain the map, every new mesh/texture package and every other package that may be dirty. The MCP toolset exposes per-asset `is_dirty`, not a global dirty enumeration, so an omitted package cannot be detected by this interface. For a live post-check, supply a post-save derivative batch with `post_save_derivative=true`, `map_after` and `save_receipt`; it must retain the prepared request's scope.

An actor manifest replacement row pins exact `label`, `old_mesh`, `new_mesh`, `old_materials`, `old_tags`, `tags`, `folder`, and full `transform`; a mesh change also pins an `asset` record. A move pins `label`, full `before` and full `after` transforms. A replacement pins `new_materials` directly or lists `new_material_keys` resolved from the batch's material table. The masonry test batch uses `new_material_keys`, so its new instance path comes from the batch file. Preflight reads the old actor, and post-action readback checks mesh, materials, tags, folder, collision, mobility, shadow and transform. Mesh changes respawn the actor; material-only rows update its overrides in place. Moves send location, rotation and scale explicitly through ActorTools.

An actor-patch batch may pin `toolset` and `landscape_ref`; the P3-02 and masonry tests do so and check that `InspectEarthworks` rows stay identical. Mixed `patch_actors` and earthworks operations in one batch remain unsupported and fail closed.

Optional fields: `offline_replay`, `recorded_run` for recorded result judging, `audit_base_spec` for the Stage A and audit plan.

All new mesh items, tags, actor positions, earthworks rasters, expected triangle counts and readback set pins come from the named generator run folders through the copied section preparer. `prepare` emits `import_request_v1.json` and `expected_changes_v1.json`. The G1c replay reproduced the exact seven-item import list and 99 post actors. Section seam evidence is supplied as pinned batch inputs; the current derivation copies remain historical references and a fresh G2 seam proof must be generated before a G2 batch can run.

## Rule provenance

| Rule in this candidate | Source | Recorded proof |
| --- | --- | --- |
| Kerb OBJ metres to centimetres and `o` to `g` groups | `prepare_section_import_fixed.py`, `DIFF_prepare_section_fixed_to_g1c.txt` | `run_g1_v4/RECEIPT_batch_g1.md` (G1 fix1) |
| Pin generator files, gates, mesh bounds, triangle counts and output packages | `prepare_section_import_g1c.py`, `stageA_batch_g1c_ue.py` | `run_g1c_v1/RECEIPT_batch_g1c.md` |
| Edge-line mesh has no simple/convex collision and `CTF_USE_SIMPLE_AS_COMPLEX` | `stageA_batch_g1c_ue.py`, `ribbon_fix_v1` | `ribbon_fix_v1/RECEIPT_ribbon_nocollision.md`, G1c receipt |
| Unique priorities and apply order | `prepare_batch_import_fixed.py`, `prepare_batch_g1c.py` | G1 v4 and G1c receipts; section decisions P5-07 and P5-06 |
| Wait for full actor load before pre; one probe per new item kind | `stageB_batch_g1c_mcp.py`, `wait_actors_g1c.py` | G1c receipt, P3-02 v7 receipt; expanded kind coverage in this tool is mock-only |
| Transform readback preserves location, rotation and scale | `stageB_patch_p3_02_v7_mcp_fixed.py` | `run_p3_02_v7_v1/RECEIPT_p3_02_v7.md`; v2 recorded data |
| Apply with `adopt_existing`, exact `replaced_actors`, immediate gate reference | `stageB_batch_g1_mcp_fixed3.py`, `stageB_batch_g1c_mcp.py` | G1 v4, G1c receipts; `diag_seam_v1/REPORT_diag_seam.txt` |
| Seam class: alpha-1, partial composite, untouched within 0.01 cm, one-step | `derive_seam_class.py`, `stageB_batch_g1_mcp_fixed3.py`, G1c copy | G1 v2 diagnosis, G1 v4 and G1c receipts |
| Judge only at least 0.05 m off plane, ribbon-aware z, crack probes at ±0.002 m, ring proof | `derive_seam_traces_v2.py`, `stageB_batch_g1_mcp_fixed3.py` | G1 v3 diagnosis, G1 v4 and G1c receipts |
| Dirty package set equals map plus new packages | `stageB_batch_g1_mcp_fixed3.py`, `stageB_batch_g1c_mcp.py` | G1 v4 and G1c receipts |
| Fresh read-only post-save check, audit plan and rollback plan | `post_save_check_batch_g1_fixed3.py`, `prepare_audit_v48.py`, `rollback_batch_g1_fixed.py` | G1 v4 and G1c receipts; mock post-check here, live use unverified |

## Verification and limits

`tests/test_route_import.py` rejudges saved MCP outputs for G1 v4, G1c v1 and P3-02 v7 v2, the accepted G1 v2/v3 diagnoses, and seven pure-gate defects. `tests/test_stage_b_cli.py` drives the whole CLI through prepare, stage-a generation, all eight Stage B steps, recorded post-check, audit and rollback plans for G1c, P3-02 v7 and the six-actor masonry patch. It also injects all seven required defects through the CLI path; the failing step writes no success record and never calls `save_assets`. The test output and SHA-256 by script are in `REPORT_C05.md`.

The mock tests call the CLI's `main(argv, call_fn=mock.call)` in one process so the historical mock retains actor and earthworks state between steps. They exercise the same parser, command dispatcher, step order and judge as the shell entrypoint; the actual MCP transport and process-session persistence remain live UNVERIFIED.

The test batches reproduce historical sessions and use `audit_v47` base frames. The current published map pin and audit spec are in `<work>/road_template_v1/import_batch_g1/audit_v51/spec.json`; these historical mock runs do not establish compatibility with that current map. A new live candidate needs fresh batch pins and a fresh audit plan based on `audit_v51`.

Regenerate the report with `make_report_v2.py`. The retained `make_report.py` is the first, superseded report generator and still describes the earlier partial candidate.

The mock can verify control flow and the historical return formats, not UE behavior. No new mesh, material, actor or map was saved. The audit plan reuses base frames and names patch targets; new camera framing and human visual acceptance remain open. Rollback plans have `restore_ready=false` until an actual backup manifest, exact SHAs and scratch restore drill exist. Historical MCP modules copied into `route_import` are reference implementations and are not dispatched by this CLI.

## UNVERIFIED live Unreal/MCP calls in this tool

Every following call is **UNVERIFIED in a live session through this CLI**, even if an earlier historical script used it:

| Toolset | Calls |
| --- | --- |
| SceneTools | `get_current_level`, `find_actors`, `add_to_scene_from_asset`, `remove_from_scene`, `set_actor_folder`, `trace_world` |
| ActorTools | `get_actor_transform`, `get_label`, `get_tags`, `set_label`, `add_tag`, `set_actor_transform` |
| StaticMeshTools | `get_triangle_count`, `get_bounds`, `remove_collisions`, `get_material_slots` |
| ObjectTools | `get_properties`, `set_properties` |
| AssetTools | `exists`, `is_dirty` |
| YacsRoadEarthworksToolset | `InspectEarthworks`, `ReadLandscapeHeights`, `ApplyConformPatch` |

Generated Stage A Unreal Python also has **UNVERIFIED** calls through this CLI: `SystemLibrary.get_engine_version`, `SystemLibrary.get_command_line`, `FbxImportUI`, `AssetImportTask`, `FbxFactory`, `AssetToolsHelpers.get_asset_tools().import_asset_tasks`, `load_asset`, `YacsTextureEditorProbeLibrary.inspect_open`, `EditorAssetLibrary.does_asset_exist`, `EditorAssetLibrary.save_asset` for new mesh packages, `StaticMeshEditorSubsystem.get_simple_collision_count`, `get_convex_collision_count`, `remove_collisions`, `get_editor_subsystem`, `body_setup.set_editor_property`, `EditorPythonScripting.set_keep_python_script_alive`, and `register_slate_post_tick_callback`/`unregister_slate_post_tick_callback`.
