# YetAnotherCyclingSim — MVP roadmap

**Latest owner scope — 2026-10-24:** [the cliff/road extension](WORLD_BUILDING_BIBLE.md#current-executor-decision--houdini--sidefx-2026-10-16) activates source-led Ma-2141 roads and roadside cliffs/rock forms in M3. It supersedes the earlier terrain-only restriction and permits these bounded workstreams ahead of unrelated biome completion. Research and implementation continue on the existing delivery branch; #368/#337/#459 remain open until their actual outputs and proofs are complete. Current appearance is owner-accepted; new geometry, consumer verification and final assembled-world acceptance remain separate. No remote dependency or issue status change is claimed here.

**Active execution decision — 2026-10-16:** rebuild the world-authoring workflow around [Houdini and original SideFX methods](tooling/sidefx/README.md). The immediate deliverable is a separate fresh **real Sa Calobra Landscape**, covering all Ma-2141 with 500 m on either side and surrounding background; no road or other world assets yet. Real macro relief takes precedence over fictional-island noise/erosion values. The latest owner clarification permits delicate, reversible deformation in a separate Houdini layer with measured source-relative deltas. The deformed Pegasus trial is rejected as real Sa Calobra and retained only as negative evidence. This supersedes the native-PCG/Blender-first continuation and blanket freeze only for the independent candidate; existing source data, checkpoints, live scenes, issue history and proof gates remain preserved. No GitHub issue state/dependency changes are claimed by this local documentation update.

**Current #365 technical checkpoint — 2026-10-13:** the [single-command PCGEx preview](tooling/PCG365_ONE_COMMAND.md) is executed through broad local MCP: 20 supplied rock instances with Forge materials were saved, reloaded in a fresh process and regenerated identically. [Evidence](experiments/sa-calobra-pcgex-mcp-20261013/manifest.json) pins producer `e3da98f4` and the resolved collection-builder failure. This is a bounded scree preview; whole-area coverage, visual cleanup and production admission remain open. Existing later-stage gates are unchanged.

**Latest #365/#476 owner continuation — 2026-10-13:** publish the [full verbatim rock rollout plan](tooling/SA_CALOBRA_ROCK_ROLLOUT_PLAN_20261013.md) and start its [bounded implementation](tooling/SA_CALOBRA_ROCK_ROLLOUT_HANDOFF_20261013.md) in a new chat. P0–P4 are retired; gray simplified-object review is deferred without globally blocking other work. Upgrade the currently open Remote session in place, minimize UE restarts and do not restore an older Landscape as routine delivery. This supersedes the prior planning hold without changing downstream issue gates, source authority or proof/acceptance requirements.

**Status:** authoritative delivery plan  
**Current milestone:** **M3 — Route & World Foundation**  
**Scope authority:** `PRODUCT_REQUIREMENTS.md`  
**World-building method:** `WORLD_BUILDING_BIBLE.md`

**Execution resumed — 2026-10-11:** the owner authorized #365 after #364 closeout. The current batch authenticates existing Sa Calobra mask inputs on CPU; the running owner editor and preview remain untouched. Native graph, plugin and asset admission remain pending.

**Latest instruction — #365 execution resumed, 2026-10-12:** implement the bounded
continuation with subagents and reuse Material Forge for surface appearance.
Deterministic CPU XY candidates and safe PCGEx bootstrap are the current slice;
regional mesh/contact admission and native proof remain pending.
The [detailed world-graph plan](tooling/SA_CALOBRA_WORLD_GRAPH_PLAN.md),
[research/tutorial ledger](tooling/SA_CALOBRA_WORLD_GRAPH_RESEARCH.md) and
[LLM handoff](tooling/SA_CALOBRA_WORLD_GRAPH_LLM_HANDOFF.md) cover asset/contact
qualification → native graph/PCGEx preparation → regeneration → saved fresh
readback/render. These documents do not complete #365, install PCGEx or activate
downstream stages. Execution does not waive source, contact or proof gates.

**Predecessor checkpoint — 2026-10-10:** [#363](https://github.com/karnalooch/YetAnotherCyclingSim/issues/363) is completed and its whole-area material foundation is accepted and frozen. [PR #446](https://github.com/karnalooch/YetAnotherCyclingSim/pull/446) merged into `main` as `ad9a487ba2177fd49bb2d90784bac9a9f661ab3b` after [protected CI](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/37978579196) passed. #384 is completed after protected [PR #467](https://github.com/karnalooch/YetAnotherCyclingSim/pull/467) merged as `88f6b95e007b61a122b6515fe29041e5e3a3f220`; its fixed native session, separate [InputBoundary](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38039426402) and authenticated [source-only receipt readback](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38040872136) passed. The approved delivery continues with **#364 asphalt/shoulder → #365 world graph**. Stop MCP infrastructure work. The owner's final whole-area visual audit is at the end of assembled M3, before the FPS benchmark; intermediate technical proof and review images remain required.

Acceptance covers the material baseline on the **2,016.5 m × 2,016.5 m / 1024-component** working Landscape, not a finished rideable world or completed M3. [The material handoff](tooling/SA_CALOBRA_WHOLE_MAP_SURFACE_PREPARATION.md) pins the saved/fresh-rendered consumer and native evidence. Canonical-map promotion, unresolved road/CUT/cliff/contact geometry and production PCGEx admission remain outside this acceptance. Performance is **`DEFERRED_AFTER_M3` / `performance_pass: false`**.

**Project-wide Landscape decision — 2026-10-10 (#471):** accepted whole-Landscape geometry stays globally frozen, while an independently scoped issue may authorize evidence-backed **local repair or local simplification** through [World Building Bible section 6](WORLD_BUILDING_BIBLE.md#6-landscape-edit-layers-contract). Preserve `Base_DTM`, source/grid authority, canonical roads/physics and accepted checkpoints; document AOI, deltas, rollback and required reviews. The exception does not change the 13-step sequence, admit unresolved #459 geometry or authorize global terrain regeneration.

This roadmap answers **what must be delivered and in what order**.

It intentionally does **not** encode every experiment, proof or implementation attempt as another nested stage number. Concrete work belongs in GitHub Issues.

The pre-2026-09-29 roadmap with Stage 3G / 3H / R4.1 / B.x identifiers is preserved unchanged in:

- `archive/ROADMAP_STAGE_TREE_2026-09-29.md`

Those identifiers remain useful for historical PRs, workflows and evidence, but they are no longer the active planning model.

---

## 1. Planning rules

1. Product milestones use only `M0` through `M10`.
2. A milestone may contain **named workstreams**, not recursive numeric sub-stages.
3. A concrete task is identified by its GitHub Issue number and title.
4. Do not create identifiers such as `M3.4.2`, `R4.1B.3` or equivalent.
5. Historical workflow/check names may retain legacy identifiers until a separate migration is justified.
6. Architecture belongs in dedicated SSOT documents, not in roadmap nesting.
7. Experiments belong in `docs/experiments/` or an issue/PR, not in the active roadmap.
8. Proof history belongs in Visual History / Performance History.
9. A milestone closes only when its acceptance criteria pass.
10. Performance is measured throughout development, not postponed to M10.

---

## 2. Current product path

```text
M0 Repository Foundation          DONE
M1 Physics Core                  DONE
M2 Playable Runtime              DONE
M3 Route & World Foundation      IN PROGRESS
M4 Cornering Technique           BLOCKED by M3
M5 HUD & Session
M6 Rider, Bike & Cameras
M7 World Content & Life
M8 Weather & Audio
M9 Save & FIT Export
M10 MVP Stabilization
```

The current goal is still a complete playable ride from start to finish before broad polish.

### Approved world destination — complete real-road coverage

Owner decision of 2026-10-01, with the active terrain benchmark recorded by Issue #312: the final Sa Calobra world must include all roads that actually exist inside the explicit project area, not just Ma-2141 or a few selected rides. [Product Requirements section 3.1](PRODUCT_REQUIREMENTS.md#31-docelowo-wszystkie-rzeczywiste-drogi-obszaru) owns the scope; [World Building Bible section 7.4](WORLD_BUILDING_BIBLE.md#74-full-area-real-road-network-target) owns coverage, topology, provenance and regeneration acceptance.

This destination is approved but not implemented by its documentation record. First import and validate the Sa Calobra MDT50cm terrain, then prove the Ma-2141 corridor before delivering additional roads and junctions through scoped Issues. Plan playable-route activation separately from world coverage without reducing the final network to scenery only. The present MVP still proves one complete ride; this decision does not start later gameplay systems or change M0-M10 entry/exit rules. The expansion schedule remains to be assigned after the inventory and foundation proof.

The owner also approved mixed asphalt/gravel riding (Issue #297; Product Requirements section 3.2). The existing reference model may receive an independent synthetic support proof now; this does not activate roads, calibrate gravel physics or complete a future gameplay milestone. After the terrain/road foundation and source inventory are accepted, select a real mixed-route checkpoint before expanding activation. A fixed mixed itinerary is sufficient initially; free junction navigation remains a separate feature.

---

## 3. Current milestone — M3 Route & World Foundation

### Goal

Produce a believable, deterministic Sa Calobra route/world foundation that can support the later gameplay milestones without rebuilding the terrain and road architecture again.

### Named workstreams

| Workstream | Purpose | Current state |
|---|---|---|
| **Route truth** | canonical route XY, distance, grade, curvature and road-physics profile | established; remains authoritative |
| **Terrain** | real DTM -> source-faithful Houdini HeightField -> verified consumer | active fresh Ma-2141 corridor/background candidate; SideFX methods, source fidelity and explicit sampling proof |
| **Road & Earthworks** | real Ma-2141 alignment, road mesh, non-destructive cut/fill, shoulder tie-in | remaining road/CUT/contact debt; separate #337/#459 scopes |
| **Materials** | coherent terrain/road surface foundation | #363 accepted/frozen; #364 completed through #470 squash and owner manual closeout; #459 geometry debt retained |
| **Biomes** | later Houdini/SideFX recipes consuming source domains and route exclusions | excluded from the current terrain-only work; retained PCG systems are integration/history, not the new generator preference |
| **Proof** | rider-camera visual acceptance, exact-SHA technical evidence, performance | active |
| **Tooling** | reproducible authoring, remote editor, CI/proof orchestration | active support work |

### Foundation dependency order

The list below describes architectural dependencies, not a restart of completed work. The current delivery handoff is completed #364 → #365 CPU world-graph input preparation; unresolved geometry remains separately scoped.

1. Put the production Landscape on the `WORLD_BUILDING_BIBLE.md` layer model.
2. Preserve the canonical DTM as `Base_DTM`.
3. Use real Ma-2141 alignment as the road presentation source.
4. Author road cut/fill on a non-destructive `Road_Earthworks` layer or equivalent reproducible path.
5. Generate the final road mesh independently from the Landscape vertex grid.
6. Add dedicated cliff/retaining geometry where a heightfield is the wrong representation.
7. After road geometry and earthworks are stable, execute the **post-road world-finishing sequence** below.
8. Validate that sequence on a bounded rider-camera section within the current Landscape before expanding beyond that Landscape; the validation section does not limit the authoring area.
9. Expand only the accepted systems beyond the current Landscape across the complete playable route.
10. Run required exact-SHA visual/technical checkpoints.
11. Close M3 implementation only after the assembled route/world foundation is accepted, retaining post-closeout #373 benchmark debt and pending performance admission.

### Post-road world-finishing sequence

This is an ordered M3 delivery sequence, not a new nested milestone hierarchy. Concrete implementation remains tracked by GitHub Issues, while `WORLD_BUILDING_BIBLE.md` remains the methodology authority.

**Owner clarification — 2026-10-04:** the current authoring area is the **entire existing Sa Calobra Landscape**, 2,016.5 m × 2,016.5 m (~4.07 km²), not a 500–1000 m strip. Prepare masks across that full grid and apply the material, biome, foliage, rock and roadside foundations across the current Landscape wherever their source/placement contracts permit. Preserve explicit unknowns and the frozen terrain/road geometry; full-area scope does not authorize invented geography or missing evidence.

**Appearance and performance acceptance also cover the entire current Landscape.** Review the different environments, road/terrain transitions and broad views, and measure representative traversal and demanding views across the full area. Record location-specific results so one fast or attractive section cannot hide problems elsewhere. Use the existing performance framework/budgets and milestone-driven capture cadence; this does not introduce new thresholds or require a heavy benchmark after every edit.

**Owner decision — 2026-10-09:** "wydajność zmierzymy po domknięciu m3".
The benchmark is due after the assembled M3 world is closed out, rather than
at each intermediate handoff. This supersedes the earlier 2A/2B measurement
deadline. Record `DEFERRED_AFTER_M3` with `performance_pass: false`; retain
saved/fresh-rendered consumers, native build/Automation/asset evidence and
protected CI/review. The later benchmark
still measures the actual assembled consumer at its exact SHA against the
same full-area scope, reference hardware and budgets. No performance PASS or
later-stage exception is implied.

**Owner decision — 2026-10-10:** "zrób to jak najlepiej potrafisz, ja zrobię
audyt wizualny na końcu m3 przed testem fpsów". For #364 and the remaining M3
implementation, the owner performs the whole-area visual audit on the complete
assembled M3 consumer, before #373's FPS benchmark. This supersedes repeated
owner visual signoff as an intermediate handoff or rollout prerequisite.
Continue native build/Automation/material/asset checks, saved and freshly
rendered consumer proof, exact-SHA review images, technical review and protected
CI at each scoped delivery. Inspect those images and retain defects and unknowns
for the final audit; intermediate technical completion is not owner visual PASS.
The accepted #363 checkpoint and its historical owner evidence remain accepted.
Performance remains `DEFERRED_AFTER_M3`, with `performance_pass: false` until
actual measured admission.

The 500–1000 m Golden Kilometer is an **additional representative check inside this Landscape**, not an acquisition boundary, reduced implementation scope or replacement for whole-Landscape visual/performance acceptance. Step 13 concerns subsequent expansion **outside the current Landscape** to the remaining playable route. It does not mean that the current Landscape must wait until step 13 to receive its environment foundation. Keep the full 13-step sequence as the execution scope; prepare the complete baseline mask set before detailed quality refinement.

1. [**World Authority inputs and masks**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/335) — establish reproducible spatial inputs for road/shoulder domains, route exclusion, terrain classes, slope/elevation/exposure and road-earthworks zones. Real-world source evidence owns geographically meaningful boundaries; procedural systems do not invent replacement geography.
2. [**Landscape material foundation**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/363) — produce a coherent terrain material baseline for soil, grass, forest ground, exposed limestone/rock and earthworks transitions without using materials to hide unresolved geometry.
3. [**Road surface material system**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/364) — after full #363 closeout and the bounded official MCP adoption #384, establish the asphalt/shoulder presentation foundation, including edge breakup and later wetness compatibility. Visual materials remain presentation only; Road Physics Profile remains physics authority.
4. [**PCG/PCGEx world graph**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/365) — consume canonical route and World Authority outputs to derive stable road-adjacent, roadside, terrain and biome domains. PCG/PCGEx executes reconstruction rules; it does not become geographic or physics authority.
5. [**Route exclusion and safety corridor**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/366) — protect the rideable road and required clearance from trees, large rocks and incompatible props, with deterministic behavior that can be proven after reload/regeneration.
6. [**Biome generators**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/367) — establish source-faithful valley/lower-Mediterranean, forest and exposed-limestone presentation using deterministic generators and real spatial boundaries instead of hand-authored biome replacement.
7. [**Rock, cliff and scree dressing**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/368) — use dedicated meshes/procedural dressing where Landscape is not an adequate representation, especially road cuts, steep limestone faces and scree, while preserving one clear visual ground owner.
8. [**Foliage system**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/369) — place trees, shrubs, grass and understory through deterministic, budgeted instancing/culling/LOD or Nanite policies rather than unconstrained scatter density.
9. [**Roadside procedural foundation**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/370) — establish rule-driven placement for the structural roadside layer such as barriers, posts, signs, walls, drainage and bounded rock/vegetation treatment where source evidence or admitted rules justify it. Rich hero dressing, selected buildings and lived-in scenes remain M7.
10. [**Surface and biome blending**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/371) — remove hard visual seams between asphalt, shoulders, soil, rock and biome domains through reproducible transition logic; blending may improve presentation but may not conceal geometric disagreement.
11. [**Whole-Landscape visual review and rider-camera check**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/372) — prepare and inspect the whole-area review evidence with integrated materials, PCG/PCGEx, biomes, foliage, rocks and roadside foundation. Include different environments, road/terrain transitions and demanding broad views. An approximately **500–1000 m** Golden Kilometer supplies an additional detailed rider-camera check; it does not replace the full-area review. Carry this review contract onto the complete #374 assembled consumer for the owner's final audit before #373; intermediate evidence is not owner visual PASS.
12. [**Whole-Landscape reference-PC performance gate**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/373) — retain the performance obligation and measure it after assembled M3 closeout and the owner's final visual audit under the 2026-10-09/10 decisions. Measure traversal and representative demanding views across the entire current Landscape against `performance/PERFORMANCE_FRAMEWORK.md` and `performance/BUDGETS.md`, including the 1920×1080 / 60 FPS target on the reference RTX 2070 Super system and applicable frame/GPU/memory/streaming evidence. Retain location-specific results; a passing Golden Kilometer alone does not admit whole-Landscape performance.
13. [**Full-route rollout**](https://github.com/karnalooch/YetAnotherCyclingSim/issues/374) — after the entire current Landscape has technical admission and retained saved/fresh-rendered review evidence, expand the same proven systems **beyond the current Landscape** across the remaining playable route and verify representative problem areas plus the end-to-end rider-camera experience. Bind the owner's final whole-area audit to this complete assembled M3 consumer before #373. Record performance as deferred to after assembled M3 closeout, rather than claiming that the rollout is within budget. The entire current Landscape is the preceding authoring and acceptance area, not a new expansion target at this step.


**Issue dependency gate:** steps are separate execution issues in the YACS — MVP Project. Reuse #335 for step 1; each later issue has a native GitHub `blocked_by` dependency on its immediate predecessor. Steps 2–13 remain `Blocked` while that predecessor is open. Do not begin implementation, open an implementation PR or move a step to Ready/In progress until the predecessor is completed with required proof and merged implementation where applicable. Closing as not planned or merely having green CI does not satisfy the gate. Change the order or remove a dependency only with explicit owner authorization. GitHub records the dependency; this execution rule governs agents because the dependency does not itself prevent branch/PR creation.

**Authorized execution-order exception — 2026-10-09, clarified 2026-10-10:** keep the 13 step identifiers and **#372 whole-area review evidence/technical checks → #374 full-route assembly and implementation closeout → #373 performance measurement**. The owner's final visual audit uses #372's review contract on the complete #374 assembled consumer, before #373; it is not a repeated intermediate signoff. Retain #372 as an additional prerequisite of #373. The native graph still has #373 blocking #374 and must be reconciled before #374 starts; this documentation does not change dependencies or Project columns. #363 and #384 are completed; downstream work remains gated by its own open predecessors. M3 implementation closeout carries the outstanding owner-audit and benchmark obligations until each actually passes.

### Small delivery batches and current checkpoint — 2026-10-10

The M3 goal is one believable, reproducible route/world foundation supporting
an end-to-end ride. First finish the **entire current 2016.5 m square Landscape**;
then extend the accepted systems along the approved playable route. The roughly
29–30 km planning estimate is not canonical chainage. This is not permission to
expand to the entire island, implement weather, add M7 hero dressing or start M4.

Use the existing issue IDs and named batches below, not new nested milestone
numbers. Deliver one bounded implementation batch at a time, with a concrete
output and its relevant check. Independent read-only review can run in parallel.
Reuse existing tools and proven inputs; investigate a specific failure before
rerunning native work. A source proof, prepared script, green CI and a saved
Unreal consumer are separate completion states.

**Verified foundations:** #335 World Authority, #349 GIS source
planning, #363 Landscape materials and #384 bounded official MCP adoption are
closed as completed. #429's cliff/erosion classification foundation is complete;
#443/#445 were closed as historical/not planned and do not admit production
cliff topology. #337 road construction and #459 road/shoulder/CUT contact remain
open; the independent #338 road preview remains frozen Draft.

The current independently verified road material result is
`b9fddea3f6023239da98bec7a5107ed1124cf52e`:
[protected CI 38116301824](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38116301824)
and [native run 38116299783](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38116299783)
passed. CI reused verified equivalent Unreal proof. Actual native save, separate
fresh reload and GPU capture passed with **68 Lit, 16 crack controls, 16
window0112 and six hairpin0081 final frames**. All archive identities were
checked, and independent material/road specialists reviewed the images.
The result verifies 370 white overlays, two local crack actors, 186 source
supports, 185 shoulder targets and 67,760 selected tops, retaining original
source geometry, normals and UVs alongside explicitly witnessed material UVs.

Dry asphalt grain, subtle local cracks and near white lines are visible.
Distant line gaps, transverse asphalt bands and the hard outer gravel boundary
remain. The crack UV0/90/neutral controls were captured, but their weak normal
signal leaves normal-space correctness unresolved; two canaries do not prove
network-wide crack distribution or edge erosion. The next separate native
selection uses the existing five-owner outer blend and ten band/paint controls,
with the same 68 Lit cameras and 18 exact selected textures. The previous outer
preparation failed first at the WeightTex check and later on Windows memory;
its strict checks and new diagnostic stage records remain intact.

At 0112, the new support022-hidden view leaves the dark narrow edge band
visible, as do support112 and local-Landscape hides. At 0081, support185 owns
the tall exposed wall; actual native wall/source CUT observations now accompany
the source LiDAR evidence. Final native Landscape height and source-relative
contact/profile corrections remain separately scoped under #459/#337.
Material proof does not repair this geometry or grant road-physics admission.

The [current material evidence](evidence/ROAD_SURFACE_MATERIALS_364.md) retains
source pins, prior failed attempts and their limits. The
[original review subset and role handoff](experiments/sa-calobra-road-materials-20261011/README.md)
pin the successful b9fd images. Stream Level Editor preparation now supports the
manifest-specific 4 MiB bound; a verified current-runtime
retarget remains required before launch; no live stream is claimed. #364 and M3 remain in
progress, owner audit `PENDING_FINAL_M3`, performance `DEFERRED_AFTER_M3` /
`performance_pass: false`.

#### Finish #364 as one complete delivery

Owner feedback, 2026-10-10: complete the current road network as one user
deliverable, with internal incremental checks. Use Material Forge to produce
substantially less glossy, dry asphalt with irregular aggregate, wear and repair
variation, and provide gravel shoulders along the whole existing network.
The hairpin concern is realistic banking/crossfall and longitudinal profiling;
it was not a request for guardrails. Inspect those source-relative geometry
questions separately from this material-only conservation proof.

| Batch | Concrete output and completion check | Current status |
|---|---|---|
| Asphalt source | Pin tools, recipe and scale; render twice; authenticate graph and five maps | **PASS at `27f24ead`:** granular dry source, 4 m / 400 cm, two actual Godot exports and independent receipt/map verification |
| Source-to-consumer handoff | Authenticate both retained bundles against current inputs before import | **PASS at 9519:** producer `27f24ead` / `38096069404-1` authenticated and consumed natively |
| Windows cache identity | Qualify current/cache inputs using the existing authority before native execution | **PASS at 9519:** required protected CI and native build/Automation; next integrated revision still requires its exact checks |
| Saved-scene inventory | Fresh isolated Entry process loads the accepted consumer and records material/mesh/source identities | **PASS at b9fd:** full asphalt/shoulder save and separate fresh reload, all 370 source-clipped paint overlays and two crack canaries; all 68 Lit images reviewed |
| Material conservation | Preserve positions/topology, normals and original UV prefix; independently witness any named appended material channel | **PASS at 9519:** full original buffer conservation plus separately witnessed appended shoulder UV, rollback and fresh readback |
| Road canary | Apply the validated asphalt to the authorized slot; verify 400 cm projection, DirectX normals and exact restoration | **PASS at 9519:** authenticated granular source and exact canary restoration |
| Shoulder coverage | Qualify every source owner, including Nudo; gravel on outer tops, original material on walls/interiors | **PASS at 9519:** 186 owners, 185 material targets and 67,760 selected tops; `rock_ground` remains at its 150 cm provider scale |
| Edges and appearance | Inspect both directions, bends, close/distant views and shoulder/terrain transitions | **Owner manual closeout:** remaining route review accepted for #364; no automated whole-area PASS. Unresolved shoulder/contact geometry remains #459 |
| Local surface details | Author restrained crack motifs and reference-matched white edge markings with stable source-owned placement | **Source PASS at `07ebafad`:** eight crack motifs, 16 actual Godot exits and 80 independently verified maps; white lines and two crack actors saved/fresh/Lit at b9fd; 16 crack controls reviewed, normal-space and sparse network distribution unresolved |
| Contact/profile debt | Isolate the owning surface and prove bounded source-relative corrections separately | **#459 open:** all 22 contact images verified/viewed at b9fd; support185 owns the hairpin wall, support022 hide does not remove the 0112 dark band. Native wall/source CUT payload and source LiDAR retained; final Landscape/contact repair pending |
| Save, reopen and deliver | Save derived outputs, verify fresh reload/render, pass required checks and merge #470 | **Delivered:** #470 merged, protected CI passed; earlier checkpoint freshly reopened/rendered, latest-save readback manually accepted. Final M3 audit `PENDING_FINAL_M3`, performance `DEFERRED_AFTER_M3` / `performance_pass: false` |

Local delivery update, 2026-10-11: the owner-approved live bridge saved a new
derived worn-asphalt/shoulder checkpoint at handler `2a00f7eb`. Native exact
comparison covered 559 dynamic meshes; source asphalt remained unchanged.
At that checkpoint, fresh-process reload and protected delivery were outstanding.
The local shoulder correction retains 50 deferred contacts on one side.
See [live checkpoint evidence](tooling/LEVEL_EDITOR_STREAM.md#explicit-saved-checkpoint-and-current-native-result--2026-10-11).
#364 is completed after squash merge [#470](https://github.com/karnalooch/YetAnotherCyclingSim/pull/470)
as `4dd792219bfc2eaf7dc216bd60cbde6628bba792` and release v0.3.1.
Required PR CI `38174079043` and main CI `38174992518` passed. The owner
manually accepted the remaining route-review/latest-save-readback gate; this is
not an automated whole-route or latest fresh-readback PASS. The earlier
`R2a00f7ebba40` checkpoint was freshly reopened/rendered; the latest
`Rc6b061b933e6` checkpoint was saved with 186 persistent bindings and 559 native
mesh comparisons, with fresh reopening NOT RUN. #459 geometry debt stays deferred.
The #365 predecessor gate is satisfied; its first CPU-only input preparation
is described in [the world graph kickoff](tooling/SA_CALOBRA_WORLD_GRAPH.md).

#### Prepared handoff from #364 to #365 — 2026-10-11

Owner decision: leave the remaining shoulder steps under #459, preserve the
existing correction limits, and finish the material delivery. This does not
waive saved/fresh-rendered material proof, review or protected CI. Do not treat
contact repair as a newly invented prerequisite of the material handoff.

| Handoff item | Pinned input or remaining action |
|---|---|
| Saved material candidate | `/Game/Generated/YACS/LiveCheckpoints/R2a00f7ebba40/L_RoadSurface`; map SHA-256 `cf806999d73e6762ba6d91fab8b4e29d6c475a828ad9afcd525462054602ed1a`; five packages, 186 material bindings, 559 native mesh comparisons; local retention only |
| Native identity | Launcher `6c823eaaeec859cb4c7ae9db52fd82a065351018`, saving handler `2a00f7ebba403cf7cda663bc6fa303c7d72e891b`; checkpoint receipt is the per-package hash authority, not this summary |
| Material admission | Earlier `R2a00f7ebba40` freshly reopened/rendered by reader `fde7a363`; latest `Rc6b061b933e6` saved without fresh reopening. Owner manually accepted remaining route/latest-save gate in [comment 6113634845](https://github.com/karnalooch/YetAnotherCyclingSim/pull/470#issuecomment-6113634845); no automated whole-area PASS |
| Protected delivery | #470 squash `4dd792219bfc2eaf7dc216bd60cbde6628bba792`; required PR CI `38174079043` and main CI `38174992518` PASS; v0.3.1 published. Historical camera failures remain evidence, not current blockers |
| UE / PCG baseline | Present trial copy: UE 5.9.0 (BuildId 61469031), engine PCG descriptor Version 8 / VersionName 1.0 read from the 5.9 install. History: UE 5.8.2-56702186 was the earlier baseline and is no longer installed. Version-specific API audit remains required before graph authoring |
| PCGEx baseline | Present trial copy: engine plugin PCGExtendedToolkit, descriptor VersionName 0.80+0.1+0.1 / EngineVersion 5.9.0. History: authoring pin `39a8f1bdc65b2c4613a1e87b71d93b4576db0a66`, descriptor 0.79 / UE 5.8.0, with the recorded compatibility patch. Earlier 5.8 state: the live snapshot had no PCGExtendedToolkit plugin, and its optional enabled project entry was not proof of availability |
| World inputs | Reauthenticate `pcg-masks-v1-2026-10-04` and applicable transition manifests through the existing Julka identities before consumption. Preserve road, 0.51 m conservative shoulder, BOB, building, water and infrastructure exclusions; unknown height remains unknown |
| First #365 work after admission | Audit installed pinned APIs and reusable graphs; define stable graph/seed/input identities, then prove deterministic regeneration and saved reload over the current 2016.5 m square. Historical Alpine graphs/counts are not Sa Calobra acceptance |

The #364 protected delivery is complete. #365 starts with authenticated,
deterministic CPU input preparation while the owner's live Editor remains open.
No native PCG graph, scatter, rock placement or plugin installation is claimed.
Final owner audit remains `PENDING_FINAL_M3`; performance remains
`DEFERRED_AFTER_M3`, `performance_pass: false`.

#### Complete the remaining world foundation after #364

Each row is an existing issue containing small consecutive batches. Finish its
predecessor and required technical delivery before activating the next issue.
Existing experiments are reusable evidence, not completed production stages.

| Issue / workstream | Small consecutive batches | Ready for the next handoff when |
|---|---|---|
| #337 / #459 road and contact debt | Identify the actual owning surface at each retained defect; verify source stations/topology/CUT/FILL; apply only separately admitted local corrections and prove fresh-load contact | Rideability, road/terrain contact and collision have their own proof; material acceptance does not close this debt |
| #365 world graph | Audit the pinned UE/PCGEx APIs and existing graph; connect admitted masks/route inputs; regenerate with fixed seeds and compare outputs after reload | Stable identities, exclusions and unknown handling are proved across the current area |
| #366 safe road corridor | Define clearance including asset extent/scale; enforce exclusion for trees/rocks/props; inspect the whole current road network after regeneration | The rideable corridor remains clear without moving the road |
| #367 biomes | Build admitted valley/lower-Mediterranean, forest and exposed-limestone domains; select licensed palettes; verify deterministic distribution and exclusions | Whole-area biome character follows evidence or explicitly named fallback limits |
| #368 rocks, cliffs and scree | Reuse admitted classification; verify Landscape/mesh surface ownership; add bounded dressing and inspect steep faces/contact after reload | Production topology and dressing have their own proof; historical rejected variants remain rejected |
| #369 foliage | Select trees/shrubs/grass/understory; configure deterministic density and instancing/culling/LOD; verify asset-size exclusions and retained instance counts | Whole-area vegetation is reproducible and technically budgeted; density is not an invented measured fact |
| #370 roadside structure | Derive evidenced side/placement rules; add barriers/posts/signs/walls/drainage; verify clearance and reload | Structural foundation is reproducible; unknown infrastructure and M7 hero content are not fabricated |
| #371 blending | Inspect asphalt/shoulder/soil/rock/biome seams; add bounded deterministic transitions; compare close/distant views after reload | Transitions preserve hard exclusions and geographic domains and do not hide geometry errors |
| #372 review preparation | Capture different environments, transitions, area edges and demanding views; run the additional Golden Kilometer rider check; retain P1–P5 / R4C2 / R4C3 review locations | Saved/fresh-rendered whole-area technical evidence and an explicit defect queue are ready for assembly; this is not final owner signoff |
| #374 complete-route assembly | Reconcile the existing dependency/body mismatch with the already approved audit/benchmark order; verify sources outside the current Landscape; extend the accepted systems and inspect an end-to-end ride | The complete derived consumer is saved, freshly loaded/rendered and technically delivered; no fabricated FPS PASS |
| Final owner audit | Present the complete assembled M3 consumer; review the full area/route from the rider camera; fix and recapture the owner's concrete findings | The owner explicitly accepts that exact assembled visual candidate |
| #373 performance | Freeze the assembled/audited candidate; measure traversal and demanding whole-area views on the reference PC; diagnose/optimize and repeat only affected checks | Actual 1920×1080 / 60 FPS and applicable frame/GPU/memory/streaming budgets pass with exact-SHA evidence |

**Order after world dressing:** #372 technical review evidence → #374 assembly
→ final owner visual audit → #373 FPS. Existing #372/#374 issue text still
contains earlier intermediate-owner-signoff language, and the native graph
still needs the documented #373/#374 reconciliation. Synchronize that metadata
before #374 starts; this checklist does not edit GitHub dependencies or columns.
M3 implementation can retain benchmark debt at closeout, but performance
admission stays false until measurement passes. Preserve the accepted #363
checkpoint throughout.

### Official Unreal MCP adoption between materials and asphalt

Owner decision, 2026-10-05: [#384](https://github.com/karnalooch/YetAnotherCyclingSim/issues/384)
inserts a bounded adoption checkpoint between #363 and #364. The informal name
"step 2.5" does not create a new milestone or renumber the 13 delivery steps.
The order is **#363 fully accepted/merged → #384 → #364 → #365**; #364 retains
its original #363 dependency and additionally depends on #384.

#384's entry condition requires #363's whole-Landscape owner visual acceptance,
saved/fresh-rendered consumer evidence, required exact-SHA technical/review gates
and merged implementation. Performance measurement is deferred until after
assembled M3 closeout under the 2026-10-09 decision; it is not this entry gate.
That condition was satisfied by the accepted material closeout and protected
merge recorded above. Historical rejected candidates remain rejected; the
accepted whole-area baseline has its own evidence. A connection test or a
closed-as-not-planned state cannot satisfy adoption DoD. #384 implementation
in PR #467 has passed the fixed official native session in
[run 38027596123](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38027596123)
at runtime SHA `241104de320f8417c7abc4dd973ac148ed98a66d`. Its bounded verified
summary records one passing `CyclingPhysics.RoadPhysics.ProfileInterpolation`
test and complete BOB inspection with `REVIEW_REQUIRED` / `INSPECTOR_ONLY` and
all false authoring/admission flags. Authenticated original receipt readback
passed in [run 38029602978](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38029602978).
Separate `YacsBobInspection.InputBoundary` passed in
[run 38039426402](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38039426402)
at execution SHA `2016a91f03438f1d866be0eb26f3ae49fd43b803`, using the plugin
compiled at `0ee5eaf39e0d673fee061f7e33372710278d50be`. Original runtime
receipt admission flags remain false. Authenticated source-only
[receipt readback 38040872136](https://github.com/karnalooch/YetAnotherCyclingSim/actions/runs/38040872136)
passed at reader SHA `df80c44a027102560767d9aaa14edab12526fd6d`; it performed
no new native session or unit execution. Start #364 only after protected [PR #467](https://github.com/karnalooch/YetAnotherCyclingSim/pull/467)
is merged and #384 is closed as completed;
see the [MCP evidence and remaining gates](UE_MCP_WORLD_GENERATION.md#official-unreal-mcp-adoption).

The [MCP decision and DoD](UE_MCP_WORLD_GENERATION.md#official-unreal-mcp-adoption)
cap the spike at one map/scene, one Actor/UObject inspection, one existing
Automation Test and one real BOB inspection returning result/proof/receipt.
Prove the restricted surface and safety parity before cutover. After success,
**STOP infrastructure work and return to #364**. #376 performance tooling,
#377 buildings and #365 graph authoring remain separately gated work.
This fixed inspector does not admit stock `MaterialInstanceTools`; #364 needs
separate version-matched schemas, argument/resource restrictions and material-only
native authoring proof before using those tools.

The [#364 evidence record](evidence/ROAD_SURFACE_MATERIALS_364.md) retains the
installed material declaration audit and authenticated two-run 4 m asphalt
source replay. Stock mutation remains unadmitted; the existing fixed Material
Forge importer and scoped proof collectors remain available under the current
policy. The `396861de` asphalt baseline now has native assignment,
saved/fresh-rendered consumer proof and four final same-camera frames with full
mip warmup. The 436-triangle shoulder now has saved/fresh-load conservation
proof and four retained frames at `1ef46da`, including a clean GPU process
exit and independent proof review. Whole-area visual acceptance and complete
#364 delivery remain pending.

From step 3 onward, use official Epic MCP for supported generic editor control
within YACS constraints; do not add custom generic workarounds. Custom toolsets
carry only YACS domain knowledge. MCP stays an interface; BOB, World Authority,
route/physics contracts and tests/proofs keep authority. Native PCG is the
foundation, with pinned PCGEx extensions for named gaps. The existing Embark-first
evidence review, producer/consumer contracts and all governance gates remain.

### Deferred surface-review polish

Owner decision, 2026-10-04: retain the red surface problem-review overlay from
the merged [coverage audit](experiments/sa-calobra-surface-coverage-2026-10-04.md)
for the final polish/review pass tracked by #372. Defer loading that overlay
into the live editor and reviewing P1–P5 / R4C2 / R4C3 until that pass. Keep
the native overlay, flag raster, manifest and pinned source hashes available;
uncolored pixels are not independently validated. Unknowns and conservative
exclusions remain explicit when #363 consumes admitted inputs or documented
fallbacks. This decision does not promote RGB rock/soil candidates to truth.

On 2026-10-04 the owner authorized 2A baseline merge and progression to #363, and
requested that the 2A performance measurement be performed in 2B (#363), not at
2A closeout.
The frozen-baseline CI exception reports `DEFERRED_TO_2B`, never a performance
PASS. New material, mask, geometry, runtime configuration or producer changes
restore normal exact-SHA proof under that historical exception. The 2026-10-09
decision above supersedes its measurement deadline: the obligation now applies
to the assembled M3 consumer after closeout, not #363's intermediate handoff.
Required technical checks and protected CI admission must be resolved before
the predecessor is represented as completed. Deferred measurement is not PASS.

### M3 / M7 content boundary

M3 builds the **reproducible world factory and believable baseline**: authority inputs, materials, procedural domains, route exclusion, biome/foliage/rock foundations, structural roadside rules and their visual/performance proof.

M7 builds **richer authored content and life** on top of that foundation: stronger vegetation composition, selected buildings, hero roadside dressing and controlled lived-in scenes. M7 may extend and tune the accepted M3 systems, but it must not reinvent the terrain, road, World Authority, material or procedural-world architecture.

### M3 exit criteria

M3 is complete when:

- route/physics authority is stable and documented;
- macro terrain is reproducible from canonical source data;
- road alignment is real-data-first;
- road/terrain integration no longer depends on fragile exact seams;
- the Landscape workflow is non-destructive and reproducible;
- World Authority-backed masks/domains and generated presentation are reproducible, with route exclusion enforced;
- valley / forest / exposed limestone-upland material, biome, foliage and rock foundations are usable from the rider camera;
- the entire current Landscape has technical admission and retained saved/fresh-rendered review evidence before expansion beyond it; the Golden Kilometer is an additional detailed check;
- full-route world generation uses the accepted M3 systems rather than ad-hoc per-location reconstruction;
- rider-camera proof has no obvious grid, floating-road, black-wedge or major intersection failures;
- required exact-SHA Unreal proof passes;
- the owner completes the whole-area visual audit on the assembled M3 consumer before #373's FPS benchmark; intermediate technical completion does not count as that audit;
- the deferred reference-PC 1080p/60 benchmark is explicitly retained for the assembled world after M3 closeout; performance admission remains pending until it actually passes;
- documentation and provenance are current.

### Legacy prototype-world retirement gate

`AStage3PrototypeTerrainActor` / the HISM-heavy prototype world is frozen as a regression scaffold during M3. No new world feature may target it. After the real Landscape/Ma-2141/PCG path satisfies the M3 exit proof with equivalent fresh-load, rider-camera, performance and exact-SHA coverage, the legacy actor/path may be removed in a bounded housekeeping PR without preserving it as a second production architecture.

---

## 4. M4 — Cornering Technique

### Goal

Make cornering a real gameplay skill without adding crash simulation to MVP.

### Required outcome

- deterministic cornering state;
- power/cadence timing matters;
- line widening / controlled slip / speed or time loss can occur;
- technique score is understandable;
- assistance is configurable;
- road physics uses the canonical smooth physics profile, not noisy render geometry.

### Entry gate

M3 route/world foundation accepted.

---

## 5. M5 — HUD & Session

### Goal

A complete ride is understandable from start to finish.

### Required outcome

HUD exposes the MVP information defined in Product Requirements, including power, cadence, speed, grade, distance, time and route progress/profile.

Session flow has reliable start, run, finish and restart behavior.

---

## 6. M6 — Rider, Bike & Cameras

### Goal

Replace placeholders with one believable rider+bike presentation.

### Required outcome

- one production rider;
- one road bike;
- required camera modes;
- mocap/retargeting pipeline where appropriate;
- stable rider-bike contact;
- animation cost fits the performance budget.

Rider visual animation remains presentation; simulation physics stays deterministic and testable separately.

---

## 7. M7 — World Content & Life

### Goal

Turn the technically correct M3 world foundation into a coherent, lived-in Serra de Tramuntana route.

### Required outcome

- stronger vegetation composition;
- rocks/cliffs/scree polish;
- roadside props and selected buildings;
- a few controlled "life" scenes;
- no unnecessary full traffic or crowd system;
- world remains performant and reproducible.

M7 adds content. It must not reinvent the M3 terrain/road architecture.

---

## 8. M8 — Weather & Audio

### Goal

Dynamic weather changes both presentation and the already-defined simulation inputs.

### Required outcome

- dynamic weather states;
- wet-road presentation;
- wind/weather audio;
- drivetrain / tyre / braking feedback;
- weather VFX within measured budgets.

---

## 9. M9 — Save & FIT Export

### Goal

Finish the local session-data loop.

### Required outcome

- local session save;
- deterministic summary data;
- valid FIT export for the supported MVP fields;
- clear failure handling.

---

## 10. M10 — MVP Stabilization

### Goal

Create the releasable single-player MVP.

### Required outcome

- full-route packaged proof;
- final performance baseline;
- asset/license freeze;
- no known release-blocking errors;
- reproducible build;
- final user-facing flow from launch to exported ride.

---

## 11. Completed foundations

### M0 — Repository Foundation — DONE

Repository, Git/LFS, Unreal project, contributor policy and baseline infrastructure exist.

### M1 — Physics Core — DONE

Deterministic, fixed-step cycling physics exists in the reference implementation and Unreal C++ with automated coverage.

### M2 — Playable Runtime — DONE

The Unreal runtime connects test input, fixed-step simulation and movement with diagnostic controls.

Detailed historical tranche numbering remains available in the archived roadmap and merged PR history.

---

## 12. Cross-cutting contracts

These are not product milestones.

| Contract | SSOT |
|---|---|
| MVP scope | `PRODUCT_REQUIREMENTS.md` |
| World construction | `WORLD_BUILDING_BIBLE.md` |
| Road physics | `ROAD_PHYSICS_PROFILE.md` |
| Runtime | `STAGE_2_RUNTIME_CONTRACT.md` |
| Route context | `STAGE_3_ROUTE_CONTEXT_CONTRACT.md` |
| Route geometry | `STAGE_3_ROUTE_GEOMETRY_CONTRACT.md` |
| World authoring library | `YACS_WORLD_AUTHORING_LIBRARY.md` |
| Assets / provenance | `ASSET_PLAN.md` |
| Performance | `performance/PERFORMANCE_FRAMEWORK.md` and `performance/BUDGETS.md` |
| CI/proof cadence | `CI_VALIDATION_TIERS.md` |
| Engineering governance | `ENGINEERING_PLATFORM.md` |

A cross-cutting contract can evolve without inventing a new product milestone number.

---

## 13. Proof model

World/art work uses:

```text
cheap iteration
  -> human visual candidate
  -> exact-SHA performance checkpoint
  -> heavy closeout proof
```

See `CI_VALIDATION_TIERS.md`.

For current M3 world assembly, the 2026-10-09/10 owner decisions supersede the
intermediate owner-signoff and performance-before-closeout timing above:
scoped exact-SHA technical/protected delivery, saved/fresh-rendered proof and
retained review images continue with `DEFERRED_AFTER_M3`. The owner audits the
complete assembled M3 consumer at the end, then #373 measures FPS. No technical
handoff supplies owner visual PASS or performance PASS. Budgets and measured
admission remain unchanged. The legacy `L_CyclingTest` lane is regression-only unless
legacy authoring inputs change; it cannot admit the current Sa Calobra world.

A technical GREEN result and a visual PASS are independent decisions.

---

## 14. Legacy identifier mapping

| Legacy planning label | Active interpretation |
|---|---|
| Stage 0 | M0 |
| Stage 1 | M1 |
| Stage 2 | M2 |
| Stage 3 / 3G / 3H | M3 Route & World Foundation |
| Stage 3G R4 / R4.1 / R4.1B.* | historical M3 world-recovery work |
| Stage 3G R5 rendering tech | M3 proof/performance workstream unless/until renamed |
| Stage 3G R6 tooling | M3 tooling workstream |
| Stage 4 | M4 |
| Stage 5 | M5 |
| Stage 6 | M6 |
| Stage 7 | M7 |
| Stage 8 | M8 |
| Stage 9 | M9 |
| Stage 10 | M10 |

Do not rename old PRs, evidence artifacts or workflow runs merely to make history look tidy.

---

## 15. Work-item example

Good:

```text
M3
Workstream: Road & Earthworks
Issue: #253 — enable non-destructive road earthworks
PR: one scoped implementation
Proof: named exact-SHA evidence
```

Bad:

```text
Stage 3G R4.1B.4.3.2-a
```

The issue tracker is where task-level detail lives.

---

## 16. Parallel work

Parallel work is allowed only when workstreams are genuinely independent and respect the repository branch/validation rules in `AGENTS.md`.

Documentation-only branches do not consume the implementation-branch limit.

A later milestone must not silently pull product scope forward merely because a supporting technical spike is convenient.

---

## 17. Post-MVP

Post-MVP ideas remain outside the M0-M10 delivery chain until MVP is stable.

Examples already explored historically include multiplayer/pack dynamics, expanded technical rider profiles, additional guidance systems, larger content sets and deeper progression.

Historical detailed specifications remain in the archived roadmap until they are promoted into dedicated post-MVP design documents.

---

## 18. Rule for future roadmap edits

Before adding a new roadmap heading, ask:

> Is this a product outcome, or merely a task/experiment?

If it is a task, create/update an Issue.

If it is architecture, update its SSOT.

If it is proof history, update the evidence area.

Only product outcomes belong in this roadmap.
