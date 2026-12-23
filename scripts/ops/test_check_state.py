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
FILE_RULES = ("PATH-MISSING", "SHA-FILE", "LINK-BROKEN", "ENGINE-DUP", "PIN-DUP")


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
        found = [
            x.split(" | ")[0].split()[-1]
            for x in lines
            if x.split(" | ")[0].split()[-1] in RULES
        ]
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


class FileRulesTests(unittest.TestCase):
    """Each case plants one fault in a temporary tree and expects exactly that rule."""

    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="check_state_files_"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.base = self.dir / "root"
        (self.base / "work" / "run1").mkdir(parents=True)
        (self.base / "work" / "run1" / "a.txt").write_bytes(b"hello\n")
        (self.base / "work" / "doc.md").write_text("# d\n", encoding="utf-8")
        self.sha = hashlib.sha256(b"hello\n").hexdigest()

    def scan(self, text: str, extra=()):
        status = self.base / "STATUS.md"
        status.write_text(text, encoding="utf-8")
        out = io.StringIO()
        args = ["--status-file", str(status), "--base", str(self.base), *extra]
        with contextlib.redirect_stdout(out):
            code = cs.main(args)
        lines = [
            x
            for x in out.getvalue().splitlines()
            if x.split(" | ")[0].split()[-1] in FILE_RULES
        ]
        return code, lines

    def test_clean(self) -> None:
        text = (
            "# now\n- `work/run1/a.txt` sha256 `%s` and [d](work/doc.md)\n" % self.sha
        )
        self.assertEqual(self.scan(text), (0, []))

    def test_missing_path_is_fail(self) -> None:
        code, lines = self.scan("# now\n- see `work/run9/gone.txt`\n")
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("FAIL PATH-MISSING"), lines)

    def test_history_section_and_line_are_skipped(self) -> None:
        text = "# now\n- removed `work/x/gone.txt`\n## Done\n- `work/y/gone.txt`\n"
        self.assertEqual(self.scan(text)[1], [])

    def test_wrong_sha_next_to_existing_file_is_fail(self) -> None:
        bad = ("0" if self.sha[0] != "0" else "1") + self.sha[1:]
        _, lines = self.scan("# now\n- `work/run1/a.txt` SHA-256 `%s`\n" % bad)
        self.assertTrue(lines[0].startswith("FAIL SHA-FILE"), lines)
        _, lines = self.scan("# now\n- `work/run1/a.txt` sha `%s`\n" % bad[:12])
        self.assertTrue(lines[0].startswith("FAIL SHA-FILE"), lines)
        _, lines = self.scan("# now\n- `work/run1/a.txt` sha `%s`\n" % self.sha[:12])
        self.assertEqual(lines, [])

    def test_dates_and_git_commits_are_not_hashes(self) -> None:
        text = "# now\n- `work/run1/a.txt` sha 20261031 and commit `%s`\n" % ("ab" * 20)
        self.assertEqual(self.scan(text)[1], [])

    def test_short_path_relative_to_a_folder_named_earlier(self) -> None:
        text = "# now\n- `work/run1/a.txt` first\n- later `run1/a.txt` short form\n"
        self.assertEqual(self.scan(text)[1], [])

    def test_declared_path_base(self) -> None:
        text = "# now\nPath base: `work`\n- `run1/a.txt`\n"
        self.assertEqual(self.scan(text)[1], [])

    def test_broken_link_is_warn_only(self) -> None:
        text = "# now\n- [x](work/nope.md) [ok](work/doc.md) [web](https://example.org/a)\n"
        code, lines = self.scan(text)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("WARN LINK-BROKEN"), lines)

    def test_two_engine_versions_warn(self) -> None:
        _, lines = self.scan("# now\n- engine UE 5.8.2 here\n- engine UE 5.9 there\n")
        self.assertTrue(lines[0].startswith("WARN ENGINE-DUP"), lines)

    def test_two_pins_in_two_files_warn(self) -> None:
        other = self.base / "OTHER.md"
        other.write_text("current pins `audit_v71`\n", encoding="utf-8")
        _, lines = self.scan(
            "# now\n- current pins `audit_v70`\n", ["--file-scan", str(other)]
        )
        self.assertTrue(any(x.startswith("WARN PIN-DUP") for x in lines), lines)

    def test_big_file_needs_the_flag(self) -> None:
        old, cs.BIG = cs.BIG, 3
        self.addCleanup(setattr, cs, "BIG", old)
        text = "# now\n- `work/run1/a.txt` sha256 `%s`\n" % ("f" * 64)
        code, lines = self.scan(text)
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("INFO SHA-FILE"), lines)
        self.assertTrue(self.scan(text, ["--big"])[1][0].startswith("FAIL SHA-FILE"))

    def test_without_base_the_file_rules_are_not_run(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cs.main([])
        self.assertIn(
            "PATH-MISSING",
            [x for x in out.getvalue().splitlines() if x.startswith("NOT RUN")][-1],
        )


if __name__ == "__main__":
    unittest.main()
