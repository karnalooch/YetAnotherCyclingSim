# YACS — agent decision lifecycle

## Precedence and conflicts
1. System, tool/permission, security and protected branch boundaries cannot be overridden by an agent role or repository instructions.
2. Current [Product Requirements](../PRODUCT_REQUIREMENTS.md) own product scope; [Roadmap](../ROADMAP.md) owns the current milestone and dependency graph.
3. The domain SSOT from [documentation index](../README.md) owns implementation methodology; root AGENTS defines non-negotiable cross-domain engineering behavior.
4. Scoped policy documents clarify how to operate in a domain. They do not authorize changes contrary to the approved owner decisions or current SSOT.
5. A later explicit owner decision supersedes only its stated earlier decision and bounded scope; any permanent change must be recorded in its owning SSOT, not silently inferred from chronology.
6. Historical experiments, chat summaries and archived snapshots are evidence and may not become sole authority.

## Decision record
For disputes, record `decision_id`, `scope`, `status` (ACTIVE/SUPERSEDED/HISTORICAL), `source_issue_or_pr`, `authority_file`, `supersedes`, `effective_since` and `expiration_or_review_gate`. Ambiguity blocks the specific mutation; don't choose a convenient precedent.

## Active world executor decision (2026-10-16)

`MA2141_ROADS_CLIFFS_20261024` is ACTIVE from 2026-10-24, sourced from the owner's explicit local request to research and implement Pegasus cliffs/rock forms and real Ma-2141 roads, plus permission to revise earlier project safeguards when a better solution is established. Authority: [World Building Bible](../WORLD_BUILDING_BIBLE.md#current-executor-decision--houdini--sidefx-2026-10-16); delivery: [Roadmap](../ROADMAP.md). It supersedes the terrain-only boundary for #368/#337/#459-related M3 work and repeated approval for those actions. Review gate: source-mapped candidate, geometry/contact and consumer evidence, then assembled-M3 review. Current appearance is accepted; newly authored output is not implicitly accepted. Tool/security boundaries, factual geography and honest proof reporting are unchanged.

`HOUDINI_SIDEFX_PRIMARY_20261016` is ACTIVE, sourced from the owner's explicit local task instructions, with authority in the [World Building Bible](../WORLD_BUILDING_BIBLE.md) and [Houdini/SideFX workflow](../tooling/sidefx/README.md). It supersedes native-first producer selection and the blanket freeze only for the separate fresh terrain candidate. Its scope is Houdini-based source-traceable world authoring; the immediate deliverable is terrain only. Review gates remain recipe cook/reload, source-delta and eventual scoped consumer proof; it grants no production admission or scene deletion.

Working interpretation, to be confirmed by the owner (read together with the `HOUDINI_SIDEFX_PRIMARY_20261016` row above, which is not deleted): Houdini is the primary tool for procedural world geometry but does not block Unreal (owner, 2026-12-18; replaces the older "Houdini First" wording where they differ). Exception of 2026-12-23: sculpting existing walls and steep ground beside the route may be done in Unreal; no new generator and no change to the road, contact zone, old map or source data. See points 8-9 of [M3 world operations](policies/M3_WORLD_OPERATIONS.md).

## Guarded examples (2026-10-10; historical scope retained)
- #363 is accepted; #384 remains the bounded official Epic MCP spike before #364. It is not general permission to control/modify world truth.
- Performance is measured after assembled M3 under the 2026-10-09 directive: record `DEFERRED_AFTER_M3` / `performance_pass: false`. Whole-area visual, native, exact-SHA and protected CI gates still apply.
- Frozen Landscape directives have narrow later authorized local-correction exceptions, with fixed original data, bounded delta and rollback. See [M3 scoped decisions](policies/M3_WORLD_OPERATIONS.md) and current world SSOT before any editing.
- Future M4–M10 competencies in the role registry are plans, not permission to implement out-of-stage functionality.
