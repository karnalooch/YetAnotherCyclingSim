"""G1c COPY of derive_seam_traces_v2.py (planes 2120 and 2640, OBJ table of P5-06 run_v2 / P5-07 run_v3d / P5-08 run_v4, ribbon probe for the NEW P5-06 ribbon only; logic unchanged).
derive_seam_traces_v2.py (batch G1 fix4, 2026-11-12): OFFLINE derivation of the seam-plane trace plan v2 and the ring proof from the generator OBJ data.
Accepted change (coordinator, after diag_traces_v1/REPORT_diag_traces.txt):
  (1) judged probes only |offset| >= 0.05 m (the existing -0.5 -0.1 +0.1 +0.5); the +0.0 samples stay as informational plane samples
  (2) where a probe xy lies inside an edge-line ribbon footprint (OBJ, 0.1 cm outward margin) the accepted expected z is EITHER the pavement z OR the ribbon top z at that xy
  (3) crack probes at +-0.002 m from the plane at every lateral (expected z interpolated from the generator expected z at 0.0 and +-0.1 m) and an offline ring proof
      (shared ring vertices of the two pavement OBJs: count, per-axis gap, float32 world mismatch bound)
  (+) one ribbon collision probe point per new section (for the non-gating ribbon collision verification)
Writes <run>/seam_traces_v2.json and <run>/ring_proof_v1.json (+ sha256 of every input). Read only on all inputs.
  python -I -B derive_seam_traces_v2.py <run_dir>
"""
import hashlib
import json
import re
import sys
from pathlib import Path
import numpy as np
import os
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence

R = WORK / 'road_template_v1'
OBJ = {
    'pave': {'P5-06': R / 'sections/P5-06/run_v2/edge_faces/p5_06.obj', 'P5-07': R / 'sections/P5-07/run_v3d/edge_faces/p5_07.obj', 'P5-08': R / 'sections/P5-08/run_v4/edge_faces/p5_08.obj'},
    'ribbon': {'P5-06': R / 'sections/P5-06/run_v2/edge_lines/edge_lines_p5_1760_2120.obj', 'P5-07': R / 'sections/P5-07/run_v3d/edge_lines/edge_lines_p5_2120_2640.obj',
               'P5-08': R / 'sections/P5-08/run_v4/edge_lines/edge_lines_p5_2640_3095.obj'},
}
RIBBONS_OF_PLANE = {'2120': ['P5-06', 'P5-07'], '2640': ['P5-07', 'P5-08']}
RING_PAIRS = {'2120': ('P5-06', 'P5-07'), '2640': ('P5-07', 'P5-08')}
FOOT_MARGIN_CM = 0.1
CRACK_M = 0.002
JUDGED_MIN_OFF_M = 0.05


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_obj(p):
    """-> (world vertices float64 [n,3] in UE cm, local float32 vertices, loc, faces[m,3]); UE world = actor location + (x, -y, z) (OBJ y is flipped)."""
    t = Path(p).read_text(encoding='utf-8').split('\n')
    loc = np.array([float(x) for x in re.search(r'\[([^\]]+)\]', t[0]).group(1).split(',')])
    v, f = [], []
    for ln in t:
        if ln.startswith('v '):
            v.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('f '):
            idx = [int(x.split('/')[0]) - 1 for x in ln.split()[1:]]
            for k in range(1, len(idx) - 1):
                f.append([idx[0], idx[k], idx[k + 1]])
    v = np.array(v)
    v[:, 1] *= -1
    return v + loc, v.astype(np.float32), loc, np.array(f)


def tri_hits(V, F, x, y, margin):
    """[(z, nz)] of the triangles whose 2D footprint contains (x, y) with an outward margin (cm)."""
    P = V[F]
    m = (P[:, :, 0].min(1) - 1 - margin <= x) & (P[:, :, 0].max(1) + 1 + margin >= x) & (P[:, :, 1].min(1) - 1 - margin <= y) & (P[:, :, 1].max(1) + 1 + margin >= y)
    out = []
    for i in np.nonzero(m)[0]:
        a, b, c = P[i]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        sgn = 1 if d > 0 else -1
        md = min(sgn * ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / max(np.hypot(q[0] - p[0], q[1] - p[1]), 1e-12) for p, q in ((a, b), (b, c), (c, a)))
        if md < -margin:
            continue
        l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        l3 = 1 - l1 - l2
        n = np.cross(b - a, c - a)
        out.append((float(l1 * a[2] + l2 * b[2] + l3 * c[2]), float(abs(n[2]) / np.linalg.norm(n))))
    return out


def ring_proof(a_name, b_name, loaded):
    Va, La, loca, _ = loaded['pave'][a_name]
    Vb, Lb, locb, _ = loaded['pave'][b_name]
    pairs = []
    for i, p in enumerate(Va):
        d = np.abs(Vb - p).max(axis=1)           # per-axis max (x, y, z) in cm
        j = int(d.argmin())
        if d[j] <= 1.0:                          # top-with-top or skirt-with-skirt within 1 cm; a vertex 20 cm apart (skirt vs top) never pairs
            pairs.append((i, j, [float(abs(Va[i][k] - Vb[j][k])) for k in range(3)]))
    # float32 world mismatch: each mesh stores float32 local coordinates; world = float64 actor location + float32 local (y flipped back)
    def world32(L, loc, k):
        return L[k].astype(np.float64) + loc      # L already holds the y-flipped float32 local vertex
    f32 = [float(np.abs(world32(La, loca, i) - world32(Lb, locb, j)).max()) for i, j, _ in pairs]
    gaps = np.array([g for _, _, g in pairs]) if pairs else np.zeros((0, 3))
    return {'a': a_name, 'b': b_name, 'shared_vertex_pairs': len(pairs), 'max_gap_cm_per_axis': [float(x) for x in gaps.max(axis=0)] if len(pairs) else None,
            'max_xy_gap_mm': float(gaps[:, :2].max() * 10) if len(pairs) else None, 'max_z_gap_mm': float(gaps[:, 2].max() * 10) if len(pairs) else None,
            'float32_world_mismatch_cm_max': max(f32) if f32 else None}


def main(run):
    run = Path(run)
    req = json.loads((run / 'import_request_v1.json').read_text(encoding='utf-8'))
    planes = json.loads(Path(req['seam_traces']['file']['path']).read_text(encoding='utf-8'))
    loaded = {k: {n: read_obj(p) for n, p in d.items()} for k, d in OBJ.items()}
    inputs = {k: {n: {'path': str(p), 'sha256': sha(p)} for n, p in d.items()} for k, d in OBJ.items()}
    out_planes, counts = [], {}
    for pl in planes:
        name = pl['name']
        by_lat = {}
        for s in pl['samples']:
            by_lat.setdefault(s['lateral'], {})[s['off_m']] = s
        rib = [(r,) + loaded['ribbon'][r][:1] + (loaded['ribbon'][r][3],) for r in RIBBONS_OF_PLANE[name]]

        def ribbon_alt(x, y):
            zs = []
            for _r, V, F in rib:
                zs += [z for z, nz in tri_hits(V, F, x, y, FOOT_MARGIN_CM) if nz > 0.5]      # ribbon top faces only
            return max(zs) if zs else None

        samples, n_alt = [], 0
        for s in pl['samples']:
            judged = abs(s['off_m']) >= JUDGED_MIN_OFF_M and s['z_expected_cm'] is not None
            alt = ribbon_alt(*s['xy']) if s['z_expected_cm'] is not None else None
            n_alt += alt is not None and judged
            samples.append({'id': s['id'], 'lateral': s['lateral'], 'off_m': s['off_m'], 'xy': s['xy'], 'z_expected_cm': s['z_expected_cm'], 'pieces': s['pieces'],
                            'kind': 'probe' if judged else 'plane_info', 'alt_ribbon_z_cm': alt})
        ncrack = 0
        for lat, g in sorted(by_lat.items()):
            if not all(o in g and g[o]['z_expected_cm'] is not None for o in (-0.1, 0.0, 0.1)):
                continue
            x0, y0 = g[0.0]['xy']
            ux, uy = g[0.1]['xy'][0] - g[-0.1]['xy'][0], g[0.1]['xy'][1] - g[-0.1]['xy'][1]
            ln = float(np.hypot(ux, uy))
            ux, uy = ux / ln, uy / ln
            z0 = g[0.0]['z_expected_cm']
            for sgn in (-1, 1):
                off = sgn * CRACK_M
                xy = [x0 + sgn * CRACK_M * 100.0 * ux, y0 + sgn * CRACK_M * 100.0 * uy]
                zside = g[0.1 * sgn]['z_expected_cm']
                z = z0 + (zside - z0) * (CRACK_M / 0.1)
                samples.append({'id': f'{pl["role"]}_{lat}_{off:+.3f}', 'lateral': lat, 'off_m': off, 'xy': xy, 'z_expected_cm': z, 'pieces': ['crack_probe'],
                                'kind': 'crack', 'alt_ribbon_z_cm': ribbon_alt(*xy)})
                ncrack += 1
        out_planes.append({'name': name, 'plane_s_m': pl['plane_s_m'], 'pair': pl['pair'], 'source': pl['source'], 'role': pl['role'], 'samples': samples})
        counts[name] = {'samples': len(samples), 'judged_probes': sum(x['kind'] == 'probe' for x in samples), 'plane_info': sum(x['kind'] == 'plane_info' for x in samples),
                        'crack_probes': ncrack, 'ribbon_alt_probes': n_alt, 'ribbon_alt_crack': sum(x['kind'] == 'crack' and x['alt_ribbon_z_cm'] is not None for x in samples)}
    # ribbon collision probe points: one top-face triangle centroid nearest to the middle of each new section's ribbon
    ribbon_probe = {}
    for sec in ('P5-06',):
        V, _L, _loc, F = loaded['ribbon'][sec]
        top = [i for i, t in enumerate(F) if abs(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])[2]) / max(np.linalg.norm(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])), 1e-12) > 0.9]
        cen = np.array([V[F[i]].mean(axis=0) for i in top])
        mid = cen.mean(axis=0)
        k = int(np.argmin(((cen[:, :2] - mid[:2]) ** 2).sum(axis=1)))
        x, y, zr = cen[k]
        Vp, _Lp, _lp, Fp = loaded['pave'][sec]
        zp = [z for z, nz in tri_hits(Vp, Fp, x, y, 0.0) if nz > 0.5]
        ribbon_probe[sec] = {'xy': [float(x), float(y)], 'z_ribbon_cm': float(zr), 'z_pavement_cm': float(max(zp)) if zp else None}
    proof = {'schema': 'yacs.ring_proof.g1c.v1', 'rule': {'xy_gap_mm_max': 0.001 * 10, 'z_gap_mm_max': 0.001 * 10, 'float32_world_mismatch_cm_max': 0.002},
             'note': 'gap thresholds unchanged from derive_seam_traces_v2 (xy and z gap at most 0.001 mm = 1e-4 cm per axis, plus the OBJ 4-decimal rounding of two files = 1e-4 cm per axis)',
             'planes': {n: ring_proof(*RING_PAIRS[n], loaded) for n in RING_PAIRS}}
    for n, p in proof['planes'].items():
        p['ok'] = bool(p['shared_vertex_pairs'] >= 6 and p['max_xy_gap_mm'] <= 0.0011 * 10 and p['max_z_gap_mm'] <= 0.0011 * 10 and p['float32_world_mismatch_cm_max'] <= 0.002)
    doc = {'schema': 'yacs.seam_traces.g1.v2', 'judged_min_off_m': JUDGED_MIN_OFF_M, 'crack_m': CRACK_M, 'footprint_margin_cm': FOOT_MARGIN_CM,
           'tolerance_cm': req['trace']['tolerance_cm'], 'seam_step_tolerance_cm': req['trace']['seam_step_tolerance_cm'], 'inputs': inputs,
           'source_seam_traces': req['seam_traces']['file'], 'counts': counts, 'ribbon_probe': ribbon_probe, 'planes': out_planes}
    (run / 'seam_traces_v2.json').write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
    proof['inputs_sha256'] = {k: {n: v['sha256'] for n, v in d.items()} for k, d in inputs.items()}
    (run / 'ring_proof_v1.json').write_text(json.dumps(proof, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(counts))
    print(json.dumps(proof['planes']))
    print(json.dumps(ribbon_probe))


if __name__ == '__main__':
    main(sys.argv[1])
