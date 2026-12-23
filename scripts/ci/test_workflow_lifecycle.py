from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
POLICY = ROOT / ".gumball" / "workflow-lifecycle.json"

ACTIVE_STATES = {"CURRENT", "BROKER-MANAGED", "UNKNOWN"}
RETIRED_STATES = {"HISTORICAL/RETIRED", "ONE-SHOT/DEAD"}
ALL_STATES = ACTIVE_STATES | RETIRED_STATES


FORBIDDEN_IN_RETIRED = (
    "remove-item",
    "rm ",
    "rmdir",
    "del ",
    "erase",
    "unlink",
    "shutil",
    "git clean",
    "-x delete",
    "--method delete",
    "delete ",
    "format-volume",
    "robocopy",
)


def retired_recovery_violations(text: str) -> list[str]:
    """Why a retired runner-space-recovery workflow could still delete (empty = cannot)."""
    found: list[str] = []
    lines = text.splitlines()
    if re.findall(r"(?m)^on:\s*$", text) != ["on:"]:
        found.append("missing on: block")
    triggers = re.findall(r"(?m)^  ([a-z_]+):", text.split("permissions:")[0])
    if triggers != ["workflow_dispatch"]:
        found.append(f"triggers are {triggers}, only workflow_dispatch is allowed")
    perms = re.search(r"(?m)^permissions:\n((?:  .+\n)+)", text)
    if not perms or perms.group(1).strip() != "contents: read":
        found.append("permissions must be exactly contents: read")
    if len(re.findall(r"(?m)^  [A-Za-z0-9_-]+:\s*$", text.split("jobs:")[-1])) != 1:
        found.append("exactly one job is allowed")
    runs_on = re.findall(r"(?m)^\s+runs-on:\s*(.+)$", text)
    if runs_on != ["ubuntu-latest"]:
        found.append(f"runs-on is {runs_on}, only ubuntu-latest is allowed")
    if (
        re.search(r"(?m)^\s*-?\s*uses:", text)
        or "secrets." in text
        or "GITHUB_TOKEN" in text
    ):
        found.append("no uses:, secrets or token are allowed")
    in_run = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("run:"):
            in_run = True
            command = stripped[4:].strip().lstrip("|>-").strip()
            body = [command] if command else []
        elif in_run and line.startswith("          "):
            body = [stripped]
        else:
            in_run = False
            body = [stripped[2:].strip()] if stripped.startswith("- run:") else []
        for command in body:
            if command and not command.startswith("echo "):
                found.append(f"run line is not an echo: {command[:60]}")
            lowered = command.lower()
            found += [
                f"forbidden word {w!r}" for w in FORBIDDEN_IN_RETIRED if w in lowered
            ]
    if not any(row.strip().startswith("echo ") for row in lines):
        found.append("no notice is printed")
    return found


class WorkflowLifecycleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = json.loads(POLICY.read_text(encoding="utf-8"))
        cls.rows = cls.policy["workflows"]
        cls.by_file = {row["file"]: row for row in cls.rows}

    def test_policy_has_unique_complete_state_vocabulary(self) -> None:
        self.assertEqual(set(self.policy["states"]), ALL_STATES)
        self.assertEqual(len(self.by_file), len(self.rows))
        for row in self.rows:
            self.assertIn(row["state"], ALL_STATES)
            self.assertTrue(row["reason"].strip())

    def test_every_executable_workflow_is_registered(self) -> None:
        actual = {
            path.name
            for path in WORKFLOWS.iterdir()
            if path.suffix in {".yml", ".yaml"}
        }
        expected = {row["file"] for row in self.rows if row["state"] in ACTIVE_STATES}
        self.assertEqual(actual, expected)

    def test_retired_workflows_are_not_executable(self) -> None:
        for row in self.rows:
            if row["state"] not in RETIRED_STATES:
                continue
            with self.subTest(workflow=row["file"]):
                self.assertFalse((WORKFLOWS / row["file"]).exists())

    def test_no_live_workflow_contains_permanent_false_job(self) -> None:
        pattern = re.compile(r"(?m)^\s*if:\s*\$\{\{\s*false\s*\}\}\s*$")
        for path in sorted(WORKFLOWS.glob("*.y*ml")):
            with self.subTest(workflow=path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))

    def test_no_live_workflow_hardcodes_historical_run_cancellation(self) -> None:
        pattern = re.compile(r"actions/runs/\d+/cancel")
        for path in sorted(WORKFLOWS.glob("*.y*ml")):
            with self.subTest(workflow=path.name):
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")))

    def test_runner_space_recovery_is_retired_guidance_that_cannot_delete(self) -> None:
        text = (WORKFLOWS / "runner-space-recovery.yml").read_text(encoding="utf-8")
        self.assertEqual(
            retired_recovery_violations(text), [], "runner-space-recovery.yml"
        )

    def test_retired_recovery_checker_rejects_ways_to_delete_again(self) -> None:
        good = (WORKFLOWS / "runner-space-recovery.yml").read_text(encoding="utf-8")
        bad_cases = {
            "deleting step": good + "      - run: Remove-Item -Recurse -Force C:/x\n",
            "rm command": good.replace("echo 'Use", "rm -rf /tmp/x; echo 'Use"),
            "uses an action": good.replace(
                "    steps:\n", "    steps:\n      - uses: actions/checkout@v4\n"
            ),
            "push trigger": good.replace(
                "workflow_dispatch:", "push:\n  workflow_dispatch:"
            ),
            "schedule trigger": good.replace(
                "workflow_dispatch:", "schedule:\n    - cron: '0 * * * *'"
            ),
            "write permission": good.replace("contents: read", "contents: write"),
            "extra permission": good.replace(
                "contents: read", "contents: read\n  actions: write"
            ),
            "self-hosted runner": good.replace("ubuntu-latest", "self-hosted"),
            "second job": good
            + "  other:\n    runs-on: ubuntu-latest\n    steps: []\n",
        }
        for name, text in bad_cases.items():
            with self.subTest(case=name):
                self.assertTrue(retired_recovery_violations(text), name)

    def test_unknown_workflows_are_bounded_to_active_m3_transition(self) -> None:
        unknown = {row["file"] for row in self.rows if row["state"] == "UNKNOWN"}
        self.assertEqual(
            unknown,
            {
                "passo-giau-r4-1-landscape-author.yml",
                "passo-giau-r4-1-road-author.yml",
            },
        )


if __name__ == "__main__":
    unittest.main()
