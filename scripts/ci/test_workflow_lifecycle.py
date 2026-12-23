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


# The one reviewed text of the retired runner-space-recovery workflow. The test does
# not judge what a changed workflow would do: every change needs a new review here.
APPROVED_RETIRED_RECOVERY = """\
name: YACS runner space recovery (deprecated, no deletion)

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  guidance:
    runs-on: ubuntu-latest
    timeout-minutes: 1
    steps:
      - name: Safe migration notice
        run: |
          echo 'This workflow intentionally performs NO deletion.'
          echo 'The old version deleted entire workspace roots and is deprecated.'
          echo 'Use docs/tooling/YACS_STORAGE_AUTOCLEAN.md and the owner desktop task.'
"""


def is_approved_retired_recovery(raw: bytes) -> bool:
    """True only for the reviewed text; CRLF and LF count as the same line ending."""
    return raw.replace(b"\r\n", b"\n") == APPROVED_RETIRED_RECOVERY.encode("utf-8")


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

    def test_retired_recovery_workflow_is_exactly_the_approved_text(self) -> None:
        raw = (WORKFLOWS / "runner-space-recovery.yml").read_bytes()
        self.assertTrue(
            is_approved_retired_recovery(raw),
            "runner-space-recovery.yml differs from its reviewed text",
        )

    def test_approved_recovery_text_ignores_only_line_endings(self) -> None:
        good = APPROVED_RETIRED_RECOVERY
        self.assertTrue(is_approved_retired_recovery(good.encode()))
        self.assertTrue(
            is_approved_retired_recovery(good.replace("\n", "\r\n").encode())
        )
        self.assertFalse(is_approved_retired_recovery(good.encode() + b"\n"))
        self.assertFalse(is_approved_retired_recovery(b"\xef\xbb\xbf" + good.encode()))

    def test_any_other_recovery_text_is_rejected(self) -> None:
        good = APPROVED_RETIRED_RECOVERY
        last = "          echo 'Use docs"
        find = "find /srv -mindepth 1 -delete"
        job = "    runs-on: ubuntu-latest\n"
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
            "command after an empty line": good + "\n          rm -rf /srv/x\n",
            "command after an echo": good.replace(
                last, f"          echo x; {find}\n{last}"
            ),
            "command substitution": good.replace(
                last, f"          echo $({find})\n{last}"
            ),
            "quoted runs-on key": good.replace(
                job,
                "    'runs-on': self-hosted\n    env:\n      runs-on: ubuntu-latest\n",
            ),
            "command in the shell key": good.replace(
                "        run: |\n",
                "        shell: bash -c 'rm -rf /srv/x' {0}\n        run: |\n",
            ),
            "quoted push trigger": good.replace(
                "  workflow_dispatch:\n", "  'push':\n  workflow_dispatch:\n"
            ),
            "quoted uses key": good.replace(
                "    steps:\n", "    steps:\n      - 'uses': actions/checkout@v4\n"
            ),
            "job permissions and an API call": good.replace(
                job, job + "    permissions: write-all\n"
            )
            + "          curl -X DELETE -H 'Authorization: Bearer ${{ github.token }}' \"$URL\"\n",
        }
        self.assertEqual(len(bad_cases), 17)
        for name, text in bad_cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(text, good, "the planted change did nothing")
                self.assertFalse(is_approved_retired_recovery(text.encode()), name)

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
