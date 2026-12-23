"""Pure, fail-closed checks used by the import CLI and offline replays.

The tolerances are read from pinned batch/run data; this module never substitutes
a looser value. Sources: G1 fixed3, G1c, trace v2 and P3-02 v7 receipts.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite


class GateError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise GateError(message)


def priorities(sections, occupied):
    """Every patch priority must be unique, including already applied cases."""
    seen = {}
    for case, values in list(occupied) + list(sections):
        for value in values:
            p = float(value)
            require(isfinite(p), f"{case}: non-finite priority {value}")
            require(p not in seen, f"duplicate priority {p}: {seen.get(p)} / {case}")
            seen[p] = case
    return seen


def check_dirty(actual, expected):
    actual = {k for k, v in actual.items() if v}
    expected = set(expected)
    require(actual == expected, f"dirty package mismatch: extra={sorted(actual-expected)}, missing={sorted(expected-actual)}")
    return len(actual)


def check_transform(actual, expected, location_tol=0.001, scale_tol=1e-6, rotation_tol=1e-3):
    for field, tol in (("location", location_tol), ("scale", scale_tol), ("rotation", rotation_tol)):
        a, e = actual.get(field), expected.get(field)
        require(isinstance(a, (list, tuple)) and isinstance(e, (list, tuple)) and len(a) == len(e) == 3,
                f"{field}: missing three-component transform")
        if field == "rotation":
            err = max(abs((float(x)-float(y)+180.0) % 360.0 - 180.0) for x, y in zip(a, e))
        else:
            err = max(abs(float(x)-float(y)) for x, y in zip(a, e))
        require(err <= tol, f"{field} error {err:.9f} > {tol:.9f}")
    return True


def check_actor_set(found, expected):
    got, want = set(found), set(expected)
    require(got == want, f"actor set mismatch: missing={sorted(want-got)}, extra={sorted(got-want)}")
    return len(got)


def compare_read(doc, after, before=None):
    """Exact gate reference of gen_v5/readback_compare_v5c.py."""
    expected = doc["expected_z_cm"]
    tol = float(doc["tolerance_cm"])
    require(len(after) == len(expected), f"read length {len(after)} != {len(expected)}")
    require(all(z is not None for z in after), f"read has {sum(z is None for z in after)} missing values")
    if doc.get("reference") == "pre_patch_landscape":
        require(before is not None and len(before) == len(after), "pre-patch reference lacks matching z_before")
        require(all(z is not None for z in before), "z_before has missing values")
        delta = doc["expected_delta_vs_pre_cm"]
        require(len(delta) == len(after), "expected delta length mismatch")
        dev = [abs((z-b)-d) for z, b, d in zip(after, before, delta)]
    else:
        dev = [abs(z-e) for z, e in zip(after, expected)]
    over = sum(d > tol for d in dev)
    return {"pass": over == 0 and bool(dev), "n": len(dev), "max_dev_cm": round(max(dev), 3) if dev else None,
            "over_tolerance": over, "tolerance_cm": tol}


def seam_vertex(z, i, sv, cls, before, *, allow_invalid_old_baseline=False):
    """G1 fixed3 class rule, with the G1c only-b and invalid-old-baseline clauses."""
    require(z is not None and before is not None, f"seam vertex {i}: missing z")
    row = cls["rows"][i]
    lsb = float(sv["lsb_cm"])
    tol = lsb * float(sv.get("tolerance_lsb", 1.01)) + 0.5
    za, zb = sv["z_a"][i], sv["z_b"][i]
    if sv.get("only_b", [False]*len(sv["z_a"]))[i]:
        dev, rule, limit = abs(z-zb), "only_later_neighbour_governs", tol
    elif allow_invalid_old_baseline and not row.get("baseline_valid", True) and row["class"] in ("partial", "untouched") and not sv["one_step"][i]:
        return {"pass": True, "dev_cm": None, "rule": "recorded_baseline_invalid_old_patch_touched", "judged": False}
    elif sv["one_step"][i]:
        dev, rule, limit = min(abs(z-za), abs(z-zb)), "one_step_either_prediction", tol
    elif row["class"] == "alpha1":
        dev, rule, limit = min(abs(z-za), abs(z-zb)), "alpha1_composite", tol
    elif row["class"] == "untouched":
        dev, rule, limit = abs(z-before), "untouched_equals_z_before", 0.01
    else:
        cur = float(before)
        order = cls["order"]
        require(len(order) == 4, f"seam vertex {i}: unexpected patch order {order}")
        for op in order:
            key, mode = op.split(":")
            h, a = row[key+"H"], row[key+"A"]
            a = 0.0 if a is None else float(a)
            t = cur if h is None else float(h)
            lerp = cur + a * (t-cur)
            cur = min(cur, lerp) if mode == "Min" else max(cur, lerp)
            cur = round(cur/lsb)*lsb
        dev, rule, limit = abs(z-cur), "partial_composite_from_z_before", tol
    return {"pass": dev <= limit, "dev_cm": dev, "limit_cm": limit, "rule": rule, "judged": True}


def seam_vertices(z_values, sv, cls, before, *, allow_invalid_old_baseline=False):
    n = len(sv["points"])
    require(len(z_values) == len(before) == len(cls["rows"]) == n, "seam vertex count mismatch")
    rows = [seam_vertex(z, i, sv, cls, b, allow_invalid_old_baseline=allow_invalid_old_baseline)
            for i, (z, b) in enumerate(zip(z_values, before))]
    bad = [i for i, r in enumerate(rows) if not r["pass"]]
    return {"pass": not bad, "n": n, "fails": bad, "one_step": sum(bool(x) for x in sv["one_step"]),
            "recorded_not_judged": sum(not x["judged"] for x in rows),
            "max_dev_cm": max((r["dev_cm"] for r in rows if r["dev_cm"] is not None), default=None), "rows": rows}


def seam_plane(samples, hits, *, tolerance_cm, step_tolerance_cm, ring_ok, require_crack=True):
    """G1 trace v2: ignore the plane, judge >=5 cm and +/-2 mm crack probes."""
    require(len(samples) == len(hits), f"trace count {len(hits)} != {len(samples)}")
    require(ring_ok, "offline ring proof failed")
    groups = defaultdict(list)
    out = {"judged": 0, "crack": 0, "missing": [], "over": [], "step_over": [], "plane_info": 0, "ribbon_accepted": 0, "residual_max_cm": 0.0}
    for s, hit in zip(samples, hits):
        expected = s.get("z_expected_cm")
        kind = s.get("kind", "probe" if abs(s["off_m"]) >= 0.05 else "plane_info")
        if expected is None or kind == "plane_info":
            out["plane_info"] += 1
            continue
        require(kind == "crack" or abs(s["off_m"]) >= 0.05, f"on-plane sample improperly judged: {s['id']}")
        if hit is None:
            out["missing"].append(s["id"])
            continue
        residual = hit-expected
        alt = s.get("alt_ribbon_z_cm")
        if alt is not None and abs(hit-alt) < abs(residual):
            residual = hit-alt
            out["ribbon_accepted"] += 1
        out["judged"] += 1
        out["crack"] += kind == "crack"
        out["residual_max_cm"] = max(out["residual_max_cm"], abs(residual))
        if abs(residual) > tolerance_cm:
            out["over"].append((s["id"], residual))
        groups[s["lateral"]].append((s["off_m"], residual, s["id"]))
    for group in groups.values():
        group.sort()
        for (_, a, aid), (_, b, bid) in zip(group, group[1:]):
            if abs(b-a) > step_tolerance_cm:
                out["step_over"].append((aid, bid, b-a))
    out["pass"] = bool(out["judged"] and (out["crack"] or not require_crack) and not out["missing"] and not out["over"] and not out["step_over"])
    return out
