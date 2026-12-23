#!/usr/bin/env python
"""Find outdated claims in status documents. Read-only, standard library only.

A finding is a hint for a person to look at, not a verdict: the rules compare
text with text and cannot know which side is right, or that two numbers describe
different things. Nothing is written, no network is used, and git is only read
(GIT_OPTIONAL_LOCKS=0).

Run:  python scripts/ops/check_state.py [options]     (see --help)
Exit: 0 no finding, 1 at least one finding, 2 an input could not be read.
Output: one line per finding, "RULE | A path:line text | B path:line text | why".
A "NOT RUN" line names a rule that had no input; it is never a pass.

Rules (general in form, with the hand-written part named):
  SHA-LINK    a repository link (blob|tree|commit/<40 hex>) or "current head <sha>"
              in the PR body differs from --pr-head. General.
  VERSION     "UE 5.x[.y]" / "Unreal [Engine] 5.x" in a status document or the PR
              body, on a line with no history marker, differs from Build.version
              under --engine-root. General; HIST is the marker list.
  CURRENT     two values for one "current" label in one text (CURRENT_LABELS), or
              two consumer-map SHAs across the status documents and ledger
              (MAP_CLAIM, LEDGER_CLAIM). Labels are hand-written.
  KEYNUM      one key with two different numbers inside one text (NUM_KEYS).
              Hand-written key list.
  CLAIM-PAIR  the same number with opposite verbs in the PR body and the record
              (VERB_PAIRS, "excluded" against "hit"), no history qualifier on the
              "excluded" side. Hand-written verb pairs.
  MAP-SHA     claimed map SHA against the file on disk, only with --hash-map
              (slow: reads the whole file).
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HIST = re.compile(
    r"removed|previous|earlier|formerly|former\b|histor|superseded|\bwas\b|\bwere\b|\bold\b|migrat|upgrade|retired|"
    r"→|->|\b20\d\d-\d\d-\d\d\b|\bon \d{1,2}\b",
    re.I,
)
VERSION_RE = re.compile(r"\b(?:UE|Unreal(?: Engine)?)[ _-]?(5\.\d+(?:\.\d+)?)")
SHA_LINK = re.compile(
    r"github\.com/[\w.-]+/[\w.-]+/(?:blob|tree|commit)/([0-9a-f]{40})"
)
HEAD_PHRASE = re.compile(r"(?:current|PR) head\s+`?([0-9a-f]{7,40})", re.I)
CURRENT_LABELS = [
    (
        "audit pin",
        re.compile(r"\bcurrent\s+pins?\b[^`]{0,6}?`?[^`]*?(audit_v\d+)", re.I),
    )
]
MAP_CLAIM = re.compile(
    r"\bmap\b[^\n`]{0,80}?\bSHA(?:-256)?\b[ :]+`?([0-9a-f]{8,64})", re.I
)
LEDGER_CLAIM = re.compile(
    r"\b(?:live|consumer)\b[^\n`]{0,60}?\bunchanged\b[^`0-9a-f\n]{0,10}`?([0-9a-f]{8,64})",
    re.I,
)
NUM_KEYS = [
    (
        "canonical-axis misses",
        re.compile(r"(\d[\d,]*)\s+(?:part-\d+\s+)?(?:canonical(?:-axis)?\s+)?misses\b"),
    )
]
VERB_PAIRS = [(re.compile(r"\bexcluded\b", re.I), re.compile(r"\bhit\b", re.I))]
PREVIOUS = re.compile(r"previous|formerly", re.I)
QUALIFIER = re.compile(
    r"formerly|earlier|previous|histor|superseded|\bwas\b|\bwere\b|\bprior\b|\bold\b",
    re.I,
)


class Src:
    def __init__(self, label, text):
        self.label, self.lines = label, text.splitlines()

    @classmethod
    def file(cls, label, path):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return cls(label, f.read())


def clip(s, n=110):
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def loc(src, i, col=None):
    return "%s:%d%s" % (src.label, i + 1, "@%d" % col if col is not None else "")


def find(rule, a, b, why):
    return dict(rule=rule, a=a, b=b, why=why)


def side(src, i, col=None):
    ln = src.lines[i]
    if col is not None and col > 40:
        ln = "…" + ln[col - 30 :]
    return "%s %s" % (loc(src, i, col), clip(ln))


def engine_version(root):
    with open(
        os.path.join(root, "Engine", "Build", "Build.version"), encoding="utf-8"
    ) as f:
        d = json.load(f)
    return "%d.%d.%d" % (
        d["MajorVersion"],
        d["MinorVersion"],
        d["PatchVersion"],
    ), d.get("Changelist")


def rule_sha_link(pr, head):
    out, seen = [], {}
    for i, ln in enumerate(pr.lines):
        for rx in (SHA_LINK, HEAD_PHRASE):
            for m in rx.finditer(ln):
                sha = m.group(1)
                if not (head.startswith(sha) or sha.startswith(head)):
                    seen.setdefault(sha[:8], []).append(i)
    for sha, rows in seen.items():
        out.append(
            find(
                "SHA-LINK",
                side(pr, rows[0]),
                "given PR head %s" % head[:8],
                "%s is named on %d line(s) %s, the head is %s"
                % (sha[:8], len(set(rows)), sorted(set(r + 1 for r in rows)), head[:8]),
            )
        )
    return out


def rule_version(srcs, disk, extra_hist=None):
    out = []
    for s in srcs:
        for i, ln in enumerate(s.lines):
            if HIST.search(ln) or (extra_hist and extra_hist.search(ln)):
                continue
            for m in VERSION_RE.finditer(ln):
                v = m.group(1)
                if not (disk == v or disk.startswith(v + ".")):
                    out.append(
                        find(
                            "VERSION",
                            side(s, i, m.start()),
                            "Build.version on disk %s" % disk,
                            "%s is stated without a history marker" % v,
                        )
                    )
    return out


def current_clauses(ln, rx, previous=PREVIOUS):
    """matches of rx whose sentence has no 'previous(ly)' before the match"""
    res = []
    for m in rx.finditer(ln):
        start = max([ln.rfind(". ", 0, m.start()), 0])
        before = ln[start : m.start()]
        if previous.search(before):
            continue
        res.append(m)
    return res


def rule_current(srcs, labels=None, previous=PREVIOUS):
    out = []
    for s in srcs:
        for name, rx in labels or CURRENT_LABELS:
            vals = {}
            for i, ln in enumerate(s.lines):
                for m in current_clauses(ln, rx, previous):
                    vals.setdefault(m.group(1), (i, m.start()))
            if len(vals) > 1:
                (v1, p1), (v2, p2) = list(vals.items())[:2]
                out.append(
                    find(
                        "CURRENT",
                        side(s, *p1),
                        side(s, *p2),
                        "two values for the current %s: %s and %s" % (name, v1, v2),
                    )
                )
    return out


def rule_map_keys(srcs, ledger, claim=MAP_CLAIM):
    vals = []
    for s in srcs:
        for i, ln in enumerate(s.lines):
            for m in claim.finditer(ln):
                vals.append((m.group(1), s, i, m.start()))
    if ledger:
        last = None
        for i, ln in enumerate(ledger.lines):
            for m in LEDGER_CLAIM.finditer(ln):
                last = (m.group(1), ledger, i, m.start())
        if last:
            vals.append(last)
    out, first = [], None
    for v in vals:
        if first is None:
            first = v
        elif not (first[0].startswith(v[0][:8]) or v[0].startswith(first[0][:8])):
            out.append(
                find(
                    "CURRENT",
                    side(first[1], first[2], first[3]),
                    side(v[1], v[2], v[3]),
                    "two consumer map SHAs: %s and %s" % (first[0][:8], v[0][:8]),
                )
            )
    return out, vals


def rule_keynum(srcs):
    out = []
    for (name, rx), s in [
        (k, s) for k in NUM_KEYS for s in srcs
    ]:  # one source at a time: PR text and record legitimately differ in stage
        seen = {}
        for i, ln in enumerate(s.lines):
            for m in rx.finditer(ln):
                seen.setdefault(m.group(1).replace(",", ""), (s, i, m.start()))
        if len(seen) > 1:
            (v1, p1), (v2, p2) = list(seen.items())[:2]
            allv = ", ".join("%s (%s)" % (v, loc(*p)) for v, p in seen.items())
            out.append(
                find(
                    "KEYNUM",
                    side(*p1),
                    side(*p2),
                    "%d values for '%s': %s" % (len(seen), name, allv),
                )
            )
    return out


def sentences(ln):
    return [x for x in re.split(r"(?<=[.;])\s+", ln) if x]


def rule_claim_pair(pr, doc):
    out = []
    for neg, pos in VERB_PAIRS:
        pos_hits = {}
        for i, ln in enumerate(doc.lines):
            for sn in sentences(ln):
                if pos.search(sn):
                    for n in re.findall(r"\b(\d{2,})\b", sn):
                        pos_hits.setdefault(n, i)
        for i, ln in enumerate(pr.lines):
            for sn in sentences(ln):
                if neg.search(sn) and not QUALIFIER.search(sn):
                    for n in re.findall(r"\b(\d{2,})\b", sn):
                        if n in pos_hits:
                            out.append(
                                find(
                                    "CLAIM-PAIR",
                                    side(pr, i),
                                    side(doc, pos_hits[n]),
                                    "%s is '%s' here and '%s' there"
                                    % (
                                        n,
                                        neg.pattern.strip("\\b"),
                                        pos.pattern.strip("\\b"),
                                    ),
                                )
                            )
    return out


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def git_show(repo, sha, path):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    r = subprocess.run(
        [
            "git",
            "-C",
            repo,
            "-c",
            "filter.lfs.process=",
            "-c",
            "filter.lfs.required=false",
            "show",
            "%s:%s" % (sha, path),
        ],
        capture_output=True,
        env=env,
        timeout=60,
    )
    if r.returncode:
        raise RuntimeError(
            "git show failed: " + r.stderr.decode("utf-8", "replace")[:200]
        )
    return r.stdout.decode("utf-8", "replace")


def run(a):
    """Return (findings, not_run); (None, None) when an input cannot be read."""
    F, NR = [], []
    try:
        status = [Src.file(p, p) for p in a.status_file]
        records = [Src.file(p, p) for p in a.record_file]
        ledger = Src.file(a.ledger, a.ledger) if a.ledger else None
        pr = Src.file(a.pr_body, a.pr_body) if a.pr_body else None
        doc = None
        if a.doc_sha:
            if not (a.repo and a.doc_path):
                raise ValueError("--doc-sha needs --repo and --doc-path")
            doc = Src("DOC@%s" % a.doc_sha[:8], git_show(a.repo, a.doc_sha, a.doc_path))
        elif a.doc:
            doc = Src.file(a.doc, a.doc)
        disk = engine_version(a.engine_root)[0] if a.engine_root else None
        extra_hist = (
            re.compile("|".join(a.history_marker), re.I) if a.history_marker else None
        )
        labels = list(CURRENT_LABELS) + [
            (n, re.compile(r, re.I))
            for n, r in (x.split("=", 1) for x in a.current_label)
        ]
        previous = (
            re.compile(a.previous_marker, re.I) if a.previous_marker else PREVIOUS
        )
        map_claim = re.compile(a.map_claim, re.I) if a.map_claim else MAP_CLAIM
    except (OSError, RuntimeError, KeyError, ValueError, re.error) as e:
        print("INPUT ERROR: %s" % e, file=sys.stderr)
        return None, None
    texts = status + records + ([pr] if pr else []) + ([doc] if doc else [])
    if pr and a.pr_head:
        F += rule_sha_link(pr, a.pr_head)
    else:
        NR.append("SHA-LINK (needs --pr-body and --pr-head)")
    if disk:
        F += rule_version(status + ([pr] if pr else []), disk, extra_hist)
    else:
        NR.append("VERSION (needs --engine-root)")
    F += rule_current(status + records, labels, previous)
    f2, mvals = rule_map_keys(status, ledger, map_claim)
    F += f2
    F += rule_keynum(texts)
    if pr and doc:
        F += rule_claim_pair(pr, doc)
    else:
        NR.append("CLAIM-PAIR (needs --pr-body and --doc or --doc-sha)")
    if a.hash_map and a.map_path:
        if not mvals:
            NR.append("MAP-SHA (no map SHA claim found)")
        else:
            real = sha256_file(a.map_path)
            for v, s, i, c in mvals:
                if not real.startswith(v[:8]):
                    F.append(
                        find(
                            "MAP-SHA",
                            side(s, i, c),
                            "map file %s sha256 %s" % (a.map_path, real[:8]),
                            "claimed %s differs from disk" % v[:8],
                        )
                    )
    else:
        NR.append("MAP-SHA (needs --hash-map and --map-path; slow)")
    return F, NR


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(
        description="Find outdated claims in status documents. A finding is a hint for a person to check, not a verdict.",
        epilog="Read-only: no writes, no network. Exit 0 no finding, 1 finding, 2 unreadable input. NOT RUN lines are not passes.",
    )
    p.add_argument("--pr-body", help="saved text of the pull request body")
    p.add_argument(
        "--pr-head", help="head commit SHA the body should name (full or prefix)"
    )
    p.add_argument("--doc", help="record document as a file")
    p.add_argument("--doc-sha", help="read --doc-path from this commit with git show")
    p.add_argument("--repo", help="repository for --doc-sha")
    p.add_argument("--doc-path", help="path of the record inside --repo")
    p.add_argument(
        "--status-file",
        action="append",
        default=[],
        help="present-tense status document (repeatable): all rules",
    )
    p.add_argument(
        "--record-file",
        action="append",
        default=[],
        help="historical record (repeatable): CURRENT and KEYNUM only",
    )
    p.add_argument(
        "--ledger",
        help="ledger file whose last 'live/consumer map ... unchanged <sha>' line is the map claim",
    )
    p.add_argument(
        "--engine-root", help="engine folder holding Engine/Build/Build.version"
    )
    p.add_argument(
        "--hash-map", action="store_true", help="hash the map file and compare (slow)"
    )
    p.add_argument("--map-path", help="map file for --hash-map")
    p.add_argument(
        "--history-marker",
        action="append",
        default=[],
        help="extra regex that marks a line as history (repeatable)",
    )
    p.add_argument(
        "--current-label",
        action="append",
        default=[],
        help="NAME=REGEX with one capture group: a 'current' value that must be unique (repeatable)",
    )
    p.add_argument(
        "--previous-marker",
        help="regex replacing the default words (previous|formerly) that start a history clause inside a sentence",
    )
    p.add_argument(
        "--map-claim",
        help="regex with one capture group replacing the default map SHA claim",
    )
    p.add_argument(
        "--json", action="store_true", help="also print the findings as one JSON line"
    )
    a = p.parse_args(argv)
    F, NR = run(a)
    if F is None:
        return 2
    for f in F:
        print("%s | A %s | B %s | %s" % (f["rule"], f["a"], f["b"], f["why"]))
    for n in NR:
        print("NOT RUN | %s" % n)
    if a.json:
        print(json.dumps(dict(findings=F, not_run=NR), ensure_ascii=False))
    print(
        "SUMMARY findings=%d not_run=%d (a finding is a hint, not a verdict)"
        % (len(F), len(NR))
    )
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
