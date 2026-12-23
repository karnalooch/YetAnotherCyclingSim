"""Fail-closed Pegasus Lesson07 closeout contract.

This is a structural proof about the tracked execution plan, not a native
Houdini/UE execution or permission to claim visual completion.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
GATES = REPO / "docs/tooling/sidefx/PEGASUS_L07_GATES_20261022.json"
PLAN = REPO / "docs/tooling/sidefx/PEGASUS_L07_FINALE_20261022.md"
RUN_URL = re.compile(
    r"https://github\.com/karnalooch/YetAnotherCyclingSim/actions/runs/[0-9]+"
)
VALID_STATUS = {"PASS_BOUNDED", "PASS_DIAGNOSTIC", "PASS_FULL", "BLOCKED", "DEFERRED"}
# The one reviewed packing statement. Any other wording needs a new review here.
APPROVED_ORDP_CLAIM = (
    "YACS_ADAPTATION: replacement CC0 maps packed R=AO, G=Roughness, "
    "B=Displacement, A=AO (G08 receipt f6-ordp-slice-manifest.json, local only). "
    "The original engine ORDp swizzle is UNKNOWN: "
    "docs/assets/lesson07-sidefx-source-20261021/one-to-one-material-contract.json "
    "holds no sampler swizzle."
)
# The document words two open gates differently from the JSON status.
DOCUMENT_STATUS = {
    ("G11", "PENDING OWNER REVIEW"): "BLOCKED",
    ("G12", "DEFERRED AFTER M3"): "DEFERRED",
}


def load_plan() -> dict:
    result = json.loads(GATES.read_text(encoding="utf-8"))
    assert result["schema_version"] == 1
    assert result["program"] == "YACS-M3-PEG-02-07"
    assert result["document"] == str(PLAN.relative_to(REPO)).replace("\\", "/")
    assert PLAN.is_file() and len(PLAN.read_text(encoding="utf-8")) > 15000
    return result


class Lesson07PlanTests(unittest.TestCase):
    def test_all_gates_in_expected_order_with_bounded_labels(self) -> None:
        plan = load_plan()
        gates = plan["gates"]
        self.assertEqual([row["id"] for row in gates], [f"G{i:02}" for i in range(13)])
        self.assertTrue(all(row["status"] in VALID_STATUS for row in gates))
        self.assertEqual(
            plan["acceptance"]["only_complete_if_all_required"], "PASS_FULL"
        )
        all_ids = {row["id"] for row in gates}
        self.assertTrue(all(set(row["depends_on"]) <= all_ids for row in gates))
        self.assertFalse(any(row["id"] in row["depends_on"] for row in gates))
        for row in gates:
            self.assertTrue(row["title"].strip())
            self.assertTrue(row["not_proven"].strip())
            # verified_runs are CI runs that anyone can open; a local path is not evidence
            # a reviewer can check, so it lives in local_receipts_not_in_repo instead.
            self.assertTrue(
                all(RUN_URL.fullmatch(url) for url in row["verified_runs"]),
                row["id"],
            )
            self.assertTrue(
                all(
                    url.startswith("local://")
                    for url in row.get("local_receipts_not_in_repo", [])
                ),
                row["id"],
            )
            hashes = row.get("local_receipt_sha256", {})
            self.assertEqual(
                set(hashes), set(row.get("local_receipts_not_in_repo", [])), row["id"]
            )
            self.assertTrue(
                all(
                    value == "NOT_FOUND" or re.fullmatch(r"[a-f0-9]{64}", value)
                    for value in hashes.values()
                ),
                row["id"],
            )
            if row["status"] == "PASS_FULL":
                self.assertTrue(
                    row["verified_runs"],
                    f"{row['id']}: PASS_FULL needs at least one verified CI run",
                )

    def test_phase_order_and_dag_acyclic(self) -> None:
        plan = load_plan()
        phases = plan["phases"]
        self.assertEqual([p["phase"] for p in phases], [f"F{i}" for i in range(10)])
        done = set()
        for phase in phases:
            with self.subTest(phase=phase["phase"]):
                self.assertTrue(set(phase["depends_on"]) <= done)
                self.assertTrue(phase["must_prove"])
                self.assertTrue(phase["expected_outputs"])
                self.assertTrue(phase["forbidden"])
                done.add(phase["phase"])

    def test_physical_terrain_identity_is_fixed(self) -> None:
        plan = load_plan()
        sha = plan["accepted_source_sha256"]
        self.assertEqual(
            set(sha),
            {
                "stage1_base",
                "stage2_masks",
                "stage3_historical_scree",
                "material_hda",
                "tint_hda",
            },
        )
        for key, value in sha.items():
            with self.subTest(key=key):
                self.assertTrue(re.fullmatch(r"[a-f0-9]{64}", value))
        self.assertEqual(
            sha["stage1_base"],
            "08586f0e1aa6aa033cf7364a929d2c260c87c41d6dc11445c981e10ec6ba2952",
        )
        self.assertEqual(
            sha["stage2_masks"],
            "203d46ea79a0a697d46256f631271135a0cd8766ba8768f7432ea315512c16a8",
        )

    def test_exact_cc0_roles_and_no_assumed_ordp_channels(self) -> None:
        plan = load_plan()
        cc0 = plan["source_adaptations"]
        self.assertEqual(len(cc0["all_eight_vendor_source_names"]), 8)
        self.assertEqual(len(set(cc0["all_eight_vendor_source_names"])), 8)
        self.assertEqual(
            cc0["ue_five_slice_order"],
            [
                "mossy_rock",
                "sparse_grass",
                "gravel_floor_02",
                "dark_rock_02",
                "coast_sand_rocks_02",
            ],
        )
        self.assertEqual(cc0["ue_ordp_packing_until_resolved"], APPROVED_ORDP_CLAIM)
        self.assertIs(cc0["demo_terrain_resolution_2016_applies_to_real_16000"], False)
        self.assertIs(
            cc0["nonzero_demo_displacement_may_modify_accepted_height"], False
        )

    def test_ordp_claim_accepts_only_the_approved_sentence(self) -> None:
        contract = "docs/assets/lesson07-sidefx-source-20261021/one-to-one-material-contract.json"
        document = "docs/tooling/sidefx/PEGASUS_L07_FINALE_20261022.md"
        packing = "R=AO, G=Roughness, B=Displacement"
        for claim in (
            f"SOURCE_VERIFIED: {packing} ({contract})",
            "R=AO, G=Roughness",
            "YACS_ADAPTATION: R=AO, G=Roughness",
            f"SOURCE_VERIFIED: {packing} ({document})",
            f"SOURCE_VERIFIED: ({contract}) {packing}",
            f"NATIVE_VERIFIED: original engine swizzle is {packing}; nothing UNKNOWN",
            "INFERRED: A=AO, not UNKNOWN",
        ):
            with self.subTest(claim=claim):
                plan = load_plan()
                plan["source_adaptations"]["ue_ordp_packing_until_resolved"] = claim
                with patch.dict(globals(), load_plan=lambda plan=plan: plan):
                    with self.assertRaises(AssertionError):
                        self.test_exact_cc0_roles_and_no_assumed_ordp_channels()

    def test_document_shows_the_same_gate_status(self) -> None:
        rows = re.findall(
            r"(?m)^\| (G\d\d) \| ([^|]+?) \|", PLAN.read_text(encoding="utf-8")
        )
        shown = {gate: DOCUMENT_STATUS.get((gate, text), text) for gate, text in rows}
        self.assertEqual(len(rows), 13)
        self.assertEqual(
            shown, {row["id"]: row["status"] for row in load_plan()["gates"]}
        )

    def test_technical_pass_requires_every_verified_gate_and_visual_approval(
        self,
    ) -> None:
        plan = load_plan()
        states = {row["id"]: row["status"] for row in plan["gates"]}
        admission = plan["acceptance"]
        required = admission["required_for_technical_visual_closeout"]
        self.assertEqual(required, [f"G{i:02}" for i in range(12)])
        complete = all(states[name] == "PASS_FULL" for name in required)
        if admission["lesson07_technical_pass"]:
            self.assertTrue(
                complete, "Never claim full Lesson07 on a crop, proxy or metadata read."
            )
            self.assertTrue(admission["owner_visual_accepted"])
        if admission["owner_visual_accepted"]:
            self.assertEqual(states["G10"], "PASS_FULL")
            self.assertEqual(states["G11"], "PASS_FULL")
        self.assertEqual(admission["pr_must_remain_draft"], True)
        if not admission["performance_pass"]:
            self.assertIn(states["G12"], {"DEFERRED", "BLOCKED"})
        self.assertFalse(admission["lesson07_technical_pass"] and not complete)

    def test_preserve_native_evidence_and_owner_single_editor(self) -> None:
        plan = load_plan()
        self.assertIn("do not bypass LOCAL_BUSY", plan["safety"])
        self.assertIn("never overwrite original 16k caches", plan["safety"])
        required = plan["evidence_freshness_contract"]["each_native_receipt_requires"]
        self.assertTrue(any("fresh-process" in field for field in required))
        self.assertTrue(any("height/masks" in field for field in required))
        self.assertTrue(plan["render_constraints"]["real_screenshots_required"])
        self.assertEqual(len(plan["render_constraints"]["landscape_sites"]), 8)


if __name__ == "__main__":
    unittest.main()
