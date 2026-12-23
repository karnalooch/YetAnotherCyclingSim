"""Tests of scripts/ops/check_state.py (stale-claim hints).

Every rule has a bad case and a good case. The cases use made-up SHAs, numbers
and wording, so a rule that only matches one real sentence would fail here.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import check_state as cs

HEAD = "a1b2c3d4" + "e5f6a7b8" * 4
OLD = "0123abcd" + "9999aaaa" * 4
RULES = ("SHA-LINK", "VERSION", "CURRENT", "KEYNUM", "CLAIM-PAIR", "MAP-SHA")


class Env:
    def __init__(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="check_state_test_"))
        version = self.dir / "UE" / "Engine" / "Build" / "Build.version"
        version.parent.mkdir(parents=True)
        version.write_text(
            json.dumps({"MajorVersion": 5, "MinorVersion": 4, "PatchVersion": 1}),
            encoding="utf-8",
        )

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, name: str, text: str) -> str:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def run(
        self,
        pr=None,
        doc=None,
        status=("# status\n",),
        records=(),
        ledger=None,
        head=HEAD,
        extra=(),
    ):
        args = ["--engine-root", str(self.dir / "UE")]
        for i, text in enumerate(status):
            args += ["--status-file", self.write(f"status{i}.md", text)]
        for i, text in enumerate(records):
            args += ["--record-file", self.write(f"record{i}.md", text)]
        if ledger is not None:
            args += ["--ledger", self.write("ledger.md", ledger)]
        if pr is not None:
            args += ["--pr-body", self.write("pr.md", pr), "--pr-head", head]
        if doc is not None:
            args += ["--doc", self.write("doc.md", doc)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cs.main(args + list(extra))
        lines = out.getvalue().splitlines()
        found = [x.split(" | ")[0] for x in lines if x.split(" | ")[0] in RULES]
        return code, sorted(found), [x for x in lines if x.startswith("NOT RUN")]


class CheckStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Env()
        self.addCleanup(self.env.close)

    def test_sha_link_and_current_head(self) -> None:
        bad = (
            f"see [a](https://github.com/o/r/blob/{OLD}/docs/a.md) and "
            f"[b](https://github.com/o/r/tree/{OLD}/docs)\n"
            f"the current head `{OLD[:10]}` is red\n"
        )
        self.assertEqual(self.env.run(pr=bad)[:2], (1, ["SHA-LINK"]))
        good = bad.replace(OLD, HEAD).replace(OLD[:10], HEAD[:10])
        self.assertEqual(self.env.run(pr=good)[0], 0)
        history = (
            f"Checkpoint `{OLD}` was published earlier.\nCI at `{OLD[:8]}` failed.\n"
        )
        self.assertEqual(self.env.run(pr=history)[0], 0)

    def test_version_against_build_version(self) -> None:
        self.assertEqual(
            self.env.run(status=("Engine: UE 5.3.2, plugin X\n",))[:2],
            (1, ["VERSION"]),
        )
        for good in (
            "Engine: UE 5.4.1 (folder UE_5.4)\n",
            "Engine: UE 5.4 now\n",
            "UE 5.3.2 removed on request\n",
            "2026-12-01 we moved from UE 5.3.2\n",
            "was UE 5.2 -> now 5.4\n",
        ):
            with self.subTest(text=good):
                self.assertEqual(self.env.run(status=(good,))[0], 0)
        self.assertEqual(self.env.run(pr="Unreal 5.2 is used\n")[1], ["VERSION"])
        records = self.env.run(records=("Unreal Engine 5.1 lesson recorded\n",))
        self.assertEqual(records[0], 0)  # records are not status documents

    def test_extra_history_marker(self) -> None:
        text = "Engine: UE 5.3.2 (retired 2026)\n"
        self.assertEqual(self.env.run(status=(text,))[0], 0)  # built-in 'retired'
        text = "Engine: UE 5.3.2, abandoned\n"
        self.assertEqual(self.env.run(status=(text,))[1], ["VERSION"])
        extra = ["--history-marker", "abandoned"]
        self.assertEqual(self.env.run(status=(text,), extra=extra)[0], 0)

    def test_two_current_values(self) -> None:
        bad = (
            "- map: current pins: `a/audit_v70/spec.json` (x); previous e1 "
            "(pins audit_v69) = y; previous e2: **current pins: "
            "`a/audit_v68/spec.json`**. Current pins: `a/audit_v60/spec.json` (z)\n"
        )
        self.assertEqual(self.env.run(status=(bad,))[:2], (1, ["CURRENT"]))
        good = bad.replace("Current pins:", "Previous pins:")
        self.assertEqual(self.env.run(status=(good,))[0], 0)

    def test_custom_current_label(self) -> None:
        text = "release candidate: build-41\nrelease candidate: build-42\n"
        self.assertEqual(self.env.run(status=(text,))[0], 0)
        extra = ["--current-label", r"release=release candidate:\s*(build-\d+)"]
        self.assertEqual(self.env.run(status=(text,), extra=extra)[1], ["CURRENT"])

    def test_previous_marker_option(self) -> None:
        text = "current pins: audit_v70; before that: current pins: audit_v60\n"
        self.assertEqual(self.env.run(status=(text,))[1], ["CURRENT"])
        extra = ["--previous-marker", "before that"]
        self.assertEqual(self.env.run(status=(text,), extra=extra)[0], 0)

    def test_map_sha_across_files(self) -> None:
        one = "- map: current SHA `deadbeef` (full below)\n"
        two = "Old map (SHA deadbeef) stays as an archive.\n"
        self.assertEqual(self.env.run(status=(one, two))[0], 0)
        other = two.replace("deadbeef", "cafe0123")
        self.assertEqual(self.env.run(status=(one, other))[:2], (1, ["CURRENT"]))
        ledger = "- 2026-01-01 adopt: live map unchanged cafe0123.\n"
        self.assertEqual(self.env.run(status=(one, two), ledger=ledger)[1], ["CURRENT"])

    def test_map_hash_against_disk(self) -> None:
        path = self.env.write("map.umap", "map-bytes")
        real = hashlib.sha256(b"map-bytes").hexdigest()
        extra = ["--hash-map", "--map-path", path]
        good = f"- map: current SHA `{real[:8]}`\n"
        self.assertEqual(self.env.run(status=(good,), extra=extra)[0], 0)
        bad = good.replace(real[:8], "11112222")
        self.assertEqual(self.env.run(status=(bad,), extra=extra)[1], ["MAP-SHA"])
        not_run = self.env.run(status=(good,))[2]  # no switch: reported, not passed
        self.assertTrue(any("MAP-SHA" in x for x in not_run))

    def test_keynum_two_values_in_one_text(self) -> None:
        bad = (
            "The axis has 41 misses.\nLater: the remaining 9 part-2 canonical misses.\n"
        )
        self.assertEqual(self.env.run(doc=bad)[1], ["KEYNUM"])
        same = "has 41 misses.\nAgain 41 misses of 900 (6,100 hits / 41 misses).\n"
        self.assertEqual(self.env.run(doc=same)[0], 0)
        two_sources = self.env.run(doc="has 41 misses.\n", pr="has 9 misses here.\n")
        self.assertEqual(two_sources[0], 0)  # different texts are not compared

    def test_claim_pair(self) -> None:
        doc = "All 55 formerly excluded gaps now hit the surface.\n"
        bad = "Gaps: 55 gap observations are excluded.\n"
        self.assertEqual(self.env.run(pr=bad, doc=doc)[1], ["CLAIM-PAIR"])
        earlier = "The 55 gaps that the earlier run excluded now hit the surface.\n"
        self.assertEqual(self.env.run(pr=earlier, doc=doc)[0], 0)
        other = "Gaps: 56 gap observations are excluded.\n"
        self.assertEqual(self.env.run(pr=other, doc=doc)[0], 0)
        past = "Gaps: 55 observations were excluded.\n"
        self.assertEqual(self.env.run(pr=past, doc=doc)[0], 0)

    def test_corrected_texts_have_no_finding(self) -> None:
        pr = (
            f"[doc](https://github.com/o/r/blob/{HEAD}/a.md) at the current head "
            f"`{HEAD}`. 55 gaps formerly excluded now hit. 41 misses of 900.\n"
        )
        doc = "All 55 formerly excluded gaps now hit.\nThe axis has 41 misses.\n"
        status = (
            "Engine UE 5.4.1 (5.3 removed).\n",
            "- map: current SHA `deadbeef`; current pins: `audit_v70/spec.json`; "
            "previous pins audit_v69.\n",
        )
        self.assertEqual(self.env.run(pr=pr, doc=doc, status=status)[:2], (0, []))

    def test_not_run_and_input_error(self) -> None:
        code, found, not_run = self.env.run()
        self.assertEqual((code, found), (0, []))
        self.assertTrue(any("SHA-LINK" in x for x in not_run))
        self.assertTrue(any("CLAIM-PAIR" in x for x in not_run))
        missing = str(self.env.dir / "missing.md")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cs.main(["--status-file", missing]), 2)
            self.assertEqual(cs.main(["--doc-sha", "abc"]), 2)


if __name__ == "__main__":
    unittest.main()
