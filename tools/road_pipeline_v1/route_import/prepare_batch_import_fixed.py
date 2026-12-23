"""prepare_batch_import.py: P3-02 + P5-08 + P5-07 section descriptions -> ONE batch import request (batch G1, issue #365, M3). OFFLINE ONLY.

  python -I -B prepare_batch_import.py [--run-name run_g1_v1] [--params g1_params.json] [--skip-map-sha] [--skip-protected-sha] [--out-base <dir>]

Reads: the three generator run folders (via prepare_section_import.build_section), the audit base spec (925 pins), the live consumer map (SHA-256 against the pin),
the pilot generator rail instances (shared-post rule), the pilot / teeth import evidence (disk ratios). Writes only <out-base>/<run-name> (default import_batch_g1/<run>).
Refuses to reuse a run folder. No UE, Houdini, GPU, MCP, git write or deletion.

Apply order (CLOSURE DECISION condition 1): P3-02 (1006/1007), P5-08 (1008/1009), P5-07 (1010/1011), a merge wait between the cases.
Checks across sections (all fail closed unless marked REPORT):
  - live map == pin; audit base protected files unchanged (size, mtime, SHA-256 unless --skip-protected-sha) and its map pin == the live map
  - priorities unique, = {1006..1011}, disjoint from the map inventory (Corbata 1000-1003, pilot 1004/1005)
  - earthworks windows (UE cm boxes) overlap only between pinned neighbours (params allowed_window_overlaps)
  - R-SEAM-3 on the P5-07/P5-08 overlap: |predicted_landscape(P5-07) - predicted_landscape(P5-08)| = 0 at every vertex inside either pavement footprint, <= 1 height step
    elsewhere; the vertices that differ by one step are listed (decision: 12) and get a tolerance of one step in the readback
  - REPORT: vertices with alpha > 0 in both cases (the design asked for 0; the data has some, all agreeing)
  - depends_on_case edges point backwards in the apply order; labels and asset paths unique across the batch
  - shared post at the pilot seam: no P3-02 post within 0.5 m of a pilot post (REPORT: P000 vs pilot P141 distance and dz)
  - seam trace samples (500, 2640, 3094.75) from the generators' expected_z SEAM rows; the 2640 twin rows of both sections must be identical
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

import g1_common as C  # noqa: E402
import prepare_section_import_fixed as PS  # noqa: E402
from g1_common import Refusal, load_json, pin, refuse, sha, write_bytes_lf, write_json  # noqa: E402

H = Path(__file__).resolve().parent
STAGE_A_SCRIPT = H / 'stageA_batch_g1_ue.py'
LSB_CM = 4.164398670196533


# ---------------------------------------------------------------- pure checks (unit-tested)
def check_priorities(sections, inventory_priorities):
    """sections: [(key, [p_fill, p_cut])] in apply order. Returns the sorted list; refuses on duplicates / clashes."""
    flat = [p for _k, ps in sections for p in ps]
    if len(set(flat)) != len(flat):
        refuse(f'duplicate priorities in the batch: {sorted(flat)}')
    clash = sorted(set(flat) & set(float(x) for x in inventory_priorities))
    if clash:
        refuse(f'priorities {clash} clash with the map inventory')
    if flat != sorted(flat):
        refuse(f'priorities are not increasing in apply order: {flat}')
    return flat


def window_box(patch):
    cx, cy = patch['center_cm']
    w, h = patch['width'] * patch['texel_cm'], patch['height'] * patch['texel_cm']
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def boxes_overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def window_overlaps(named_boxes, allowed, only_with=None):
    """named_boxes {name: box}; allowed [[a, b], ...]; only_with = names of the NEW windows (pairs between two map cases are not judged here).
    Returns (overlapping pairs, refused pairs)."""
    names = list(named_boxes)
    allowed_set = {frozenset(p) for p in allowed}
    over, bad = [], []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if only_with is not None and a not in only_with and b not in only_with:
                continue
            if boxes_overlap(named_boxes[a], named_boxes[b]):
                over.append([a, b])
                if frozenset((a, b)) not in allowed_set:
                    bad.append([a, b])
    return over, bad


def classify_diffs(d, in_fp, lsb=LSB_CM, step_tol_lsb=1.01):
    """d: difference array of the two predictions at the overlap vertices; in_fp: bool array (inside either pavement footprint).
    Returns the counts and the index arrays; refuses when a footprint vertex differs or any vertex differs by more than step_tol_lsb steps."""
    ad = np.abs(d)
    nz = ad > 1e-6
    if (nz & in_fp).any():
        refuse(f'R-SEAM-3 violated: {(nz & in_fp).sum()} vertices inside a pavement footprint differ between the two predictions')
    if (ad > step_tol_lsb * lsb).any():
        refuse(f'predictions differ by more than {step_tol_lsb} height steps (max {ad.max() / lsb:.3f}) at {(ad > step_tol_lsb * lsb).sum()} vertices')
    return nz


def tolerant_deviation(z_read, z_a, z_b, tol_cm):
    """Readback rule for the one-step vertices: pass when the read value is within tol of EITHER prediction. Returns (ok, min deviation)."""
    dev = min(abs(z_read - z_a), abs(z_read - z_b))
    return dev <= tol_cm, dev


# ---------------------------------------------------------------- geometry helpers
def load_pred(section_desc):
    run = Path(section_desc['generator_run'])
    pr = load_json(run / 'earthworks' / 'prediction.json')
    ps = pr['manual_earthworks']['predicted_surface']
    rp = ps['rasters']['predicted_landscape']
    raw = Path(rp['path']).read_bytes()
    if C.sha_bytes(raw) != rp['sha256']:
        refuse(f'{run}: predicted_landscape raster differs from prediction.json')
    Z = np.frombuffer(raw, dtype='<f4').astype(np.float64).reshape(*ps['shape_rows_cols'])
    return ps, Z


def patch_alpha_rasters(section_desc):
    out = {}
    for p in load_json(Path(section_desc['earthworks']['spec_source']['path']))['patches']:
        w, h, t = p['width'], p['height'], p['texel_cm']
        x0 = p['center_cm'][0] - (w - 1) * t / 2.0
        y0 = p['center_cm'][1] - (h - 1) * t / 2.0
        a = np.frombuffer(Path(p['alpha_file']['path']).read_bytes(), dtype='<f4').reshape(h, w)
        out[p['name']] = (a, x0, y0, t)
    return out


def alpha_at(pat, X, Y):
    out = np.zeros(X.shape)
    for _n, (a, x0, y0, t) in pat.items():
        fc, fr = (X - x0) / t, (Y - y0) / t
        c, r = np.rint(fc).astype(int), np.rint(fr).astype(int)
        ok = (c >= 0) & (c < a.shape[1]) & (r >= 0) & (r < a.shape[0]) & (np.abs(fc - c) < 0.05) & (np.abs(fr - r) < 0.05)
        v = np.zeros(X.shape)
        v[ok] = a[r[ok], c[ok]]
        out = np.maximum(out, v)
    return out


def footprint_polygon(section_desc):
    import shapely
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    run = Path(section_desc['generator_run'])
    m = load_json(run / 'edge_faces' / f"{section_desc['piece']}_mesh.json")
    v = np.asarray(m['vertices_ue_cm'], float)
    t = np.asarray(m['triangles'], int)[:int(m['edge_face']['top_triangles'])]
    poly = unary_union([Polygon(v[tri][:, :2]) for tri in t])
    return poly, shapely


def route_s_function(section_desc):
    import shapely
    from shapely.geometry import LineString
    rs = load_json(Path(section_desc['resolved_spec']['path']))
    route = load_json(rs['inputs']['route']['path'])
    line = LineString(route['parts_epsg25831_m'][rs['part']])
    e0, n0 = rs['frame']['E0_m'], rs['frame']['N0_m']

    def s_of(x_cm, y_cm):
        return np.asarray(shapely.line_locate_point(line, shapely.points(e0 + np.asarray(x_cm) / 100.0, n0 - np.asarray(y_cm) / 100.0)), float)
    return s_of


def seam_vertex_analysis(sec_a, sec_b, cfg):
    """sec_a = P5-07 (lower s), sec_b = P5-08. Vertex grid overlap of the two predicted_landscape rasters."""
    psa, za = load_pred(sec_a)
    psb, zb = load_pred(sec_b)
    t0, t1 = psa['grid_translation_cm']
    if [t0, t1] != list(psb['grid_translation_cm']) or psa['grid_cm'] != psb['grid_cm']:
        refuse('the two predictions use different vertex grids')
    g = psa['grid_cm']
    lsb = psa['lsb_cm']
    gy = np.arange(max(psa['gy'][0], psb['gy'][0]), min(psa['gy'][1], psb['gy'][1]) + 1)
    gx = np.arange(max(psa['gx'][0], psb['gx'][0]), min(psa['gx'][1], psb['gx'][1]) + 1)
    if len(gy) == 0 or len(gx) == 0:
        refuse('no vertex overlap between the two predictions')
    A = za[gy[0] - psa['gy'][0]:gy[-1] - psa['gy'][0] + 1, gx[0] - psa['gx'][0]:gx[-1] - psa['gx'][0] + 1]
    B = zb[gy[0] - psb['gy'][0]:gy[-1] - psb['gy'][0] + 1, gx[0] - psb['gx'][0]:gx[-1] - psb['gx'][0] + 1]
    VX = np.repeat((t0 + g * gy)[:, None], len(gx), axis=1)
    VY = np.repeat((t1 - g * gx)[None, :], len(gy), axis=0)
    # footprints (pavement top polygons) and alpha
    pa, shp = footprint_polygon(sec_a)
    pb, _ = footprint_polygon(sec_b)
    in_a = np.zeros(A.shape, bool)
    in_b = np.zeros(A.shape, bool)
    for poly, arr in ((pa, in_a), (pb, in_b)):
        b = poly.bounds
        sel = (VX > b[0] - 1) & (VX < b[2] + 1) & (VY > b[1] - 1) & (VY < b[3] + 1)
        arr[sel] = shp.contains_xy(poly, VX[sel], VY[sel])
    d = A - B
    nz = classify_diffs(d, in_a | in_b, lsb, cfg['one_step_tolerance_lsb'])
    al_a, al_b = alpha_at(patch_alpha_rasters(sec_a), VX, VY), alpha_at(patch_alpha_rasters(sec_b), VX, VY)
    shared = (al_a > 0) & (al_b > 0)
    shared1 = (al_a >= 0.999) & (al_b >= 0.999)
    s_of = route_s_function(sec_a)
    s_all = s_of(VX.ravel(), VY.ravel()).reshape(VX.shape)
    near = np.abs(s_all - cfg['plane_s_m']) <= cfg['near_plane_m']
    sel = near | nz
    idx = np.argwhere(sel)
    pts = [[float(VX[i, j]), float(VY[i, j])] for i, j in idx]
    doc = dict(
        pair=cfg['pair'], plane_s_m=cfg['plane_s_m'], lsb_cm=lsb, overlap_rows=[int(gy[0]), int(gy[-1])], overlap_cols=[int(gx[0]), int(gx[-1])], overlap_vertices=int(A.size),
        nonzero_diff_vertices=int(nz.sum()), nonzero_diff_in_lsb=sorted(round(float(abs(d[nz][k]) / lsb), 4) for k in range(int(nz.sum()))),
        one_step_expected=cfg['one_step_expected_count'], one_step_matches_decision=int(nz.sum()) == cfg['one_step_expected_count'],
        vertices_in_footprint_a=int(in_a.sum()), vertices_in_footprint_b=int(in_b.sum()),
        alpha_shared_vertices=int(shared.sum()), alpha1_shared_vertices=int(shared1.sum()),
        alpha_shared_max_abs_diff_cm=float(np.abs(d[shared]).max()) if shared.any() else 0.0,
        near_plane_vertices=int(near.sum()), selected_vertices=len(pts),
        points=pts, z_a=[float(A[i, j]) for i, j in idx], z_b=[float(B[i, j]) for i, j in idx],
        s_m=[round(float(s_all[i, j]), 4) for i, j in idx], one_step=[bool(nz[i, j]) for i, j in idx],
        in_fp_a=[bool(in_a[i, j]) for i, j in idx], in_fp_b=[bool(in_b[i, j]) for i, j in idx],
        query_json=C.json.dumps({'schema': 'yacs.road-earthworks.read.v1', 'points': pts}, separators=(',', ':')))
    # REPORT (decision condition 3 covers it): vertices where BOTH cases write alpha 1 and the two quantised targets differ by one step; the order of application
    # (P5-08 then P5-07) decides which one is in the map, the readback accepts either within one step.
    doc['alpha1_shared_with_one_step_diff'] = int((shared1 & nz).sum())
    return doc


def shared_post_check(p302_posts, params):
    pilot = load_json(Path(params['pilot_gen_run']) / 'rail' / 'rail_instances.json')
    pp = [i for v in pilot['variants'].values() for i in v['instances']]
    pxy = np.asarray([i['location_ue_cm'][:2] for i in pp], float)
    mxy = np.asarray([p['location_ue_cm'][:2] for p in p302_posts], float)
    dmin = float(np.sqrt(((mxy[:, None, :] - pxy[None, :, :]) ** 2).sum(-1)).min())
    need = params['shared_post']['min_distance_cm']
    if dmin < need:
        refuse(f'a P3-02 post lies {dmin:.1f} cm from a pilot post (< {need} cm)')
    return dict(min_distance_cm=round(dmin, 2), pilot_posts=len(pp), rule_cm=need)


def shared_post_report(sec302):
    """REPORT only: the generator's own shared post P000 (excluded from rail_instances) against the pilot's last post."""
    run = Path(sec302['generator_run'])
    gm = load_json(run / 'rail' / 'guardrail_placement_manifest.json')
    sh = [p for p in gm['posts'] if p.get('kind') == 'seam_shared']
    pil = load_json(Path(sec302['_pilot_gen_run']) / 'rail' / 'rail_instances.json')
    last = sorted((i for v in pil['variants'].values() for i in v['instances']), key=lambda i: i['id'])[-1]
    if len(sh) != 1:
        return dict(shared_posts=len(sh), note='not exactly one seam_shared post')
    top = sh[0]['ue_cm_top']
    return dict(generator_shared_post=sh[0]['id'], pilot_last_post=last['id'], dxy_cm=round(float(np.hypot(top[0] - last['location_ue_cm'][0], top[1] - last['location_ue_cm'][1])), 3),
                dz_cm=round(float(top[2] - last['location_ue_cm'][2]), 2), generator_top_z_cm=top[2], pilot_top_z_cm=last['location_ue_cm'][2],
                scale_generator=sh[0].get('scale_xy'), scale_pilot=last['scale'][0],
                finding='same XY, different top Z: the P3-02 logs start on a post top that is dz_cm away from the pilot post top; the pilot logs end on the pilot post (butt at the post, not rebuilt here)' if abs(top[2] - last['location_ue_cm'][2]) > 1.0 else 'consistent')


def seam_trace_samples(by_key, cfg):
    sec = by_key[cfg['samples_from']]
    run = Path(sec['generator_run'])
    ex = load_json(run / 'traces' / 'expected_z.json')['samples']
    ts = load_json(run / 'traces' / 'trace_samples.json')['samples']
    rows = []
    for s in ts:
        if s.get('role') != cfg['role']:
            continue
        e = ex.get(s['id'], {}).get('expected', [])
        rows.append(dict(id=s['id'], lateral=s['id'].split('_')[2], off_m=s['off_along_road_m'], xy=s['ue_cm_xy'],
                         z_expected_cm=max((x['z_cm'] for x in e), default=None), pieces=sorted({x['piece'] for x in e})))
    if not rows:
        refuse(f'no {cfg["role"]} trace samples in {sec["key"]}')
    twin_ok = None
    if cfg.get('twin'):
        t = by_key[cfg['twin']['section']]
        tex = load_json(Path(t['generator_run']) / 'traces' / 'expected_z.json')['samples']
        tts = [s for s in load_json(Path(t['generator_run']) / 'traces' / 'trace_samples.json')['samples'] if s.get('role') == cfg['twin']['role']]
        key_t = lambda i, off: (i.split('_')[2], round(float(off), 6))   # the ids differ only in S0 / S1
        mine = {key_t(r['id'], r['off_m']): r['xy'] for r in rows}
        twin_ok = len(tts) == len(rows) and all(key_t(a['id'], a['off_along_road_m']) in mine and
                                                 abs(a['ue_cm_xy'][0] - mine[key_t(a['id'], a['off_along_road_m'])][0]) < 1e-6 and
                                                 abs(a['ue_cm_xy'][1] - mine[key_t(a['id'], a['off_along_road_m'])][1]) < 1e-6 for a in tts)
        if not twin_ok:
            refuse(f'seam {cfg["name"]}: the twin rows of {t["key"]} are not identical to those of {sec["key"]}')
    return dict(name=cfg['name'], plane_s_m=cfg['plane_s_m'], pair=cfg['pair'], source=sec['key'], role=cfg['role'], twin_identical=twin_ok,
                samples=rows, with_expected=sum(r['z_expected_cm'] is not None for r in rows))


def verify_protected(audit, params, skip_sha):
    prot = audit['protected']
    if len(prot) != params['audit_base_protected']:
        refuse(f'audit base protected set is {len(prot)} files, expected {params["audit_base_protected"]}')
    if audit.get('map_sha256') != params['map_pin_full']:
        refuse('audit base map pin differs from the map pin in the params')
    bad = []
    for _k, v in prot.items():
        p = Path(v['path'])
        if not p.exists():
            bad.append(('missing', str(p)))
            continue
        st = p.stat()
        if st.st_size != v['bytes'] or (v.get('mtime_ns') is not None and st.st_mtime_ns != v['mtime_ns']):
            bad.append(('size/mtime', str(p)))
        elif not skip_sha and sha(p) != v['sha256']:
            bad.append(('sha', str(p)))
    if bad:
        refuse(f'protected files differ: {bad[:5]} ({len(bad)})')
    return len(prot)


def disk_estimate(sections):
    """New packages: ratio of the pilot (obj bytes -> .uasset bytes) and of the teeth textures (raster texels -> .uasset bytes)."""
    r3 = load_json(C.ROAD / 'import_v3' / 'run_r3' / 'import_request_v1.json')
    obj_b = sum(i['obj']['bytes'] for i in r3['items'])
    pkg_dir = C.CONTENT / 'Generated/YACS/Route_P3_063_500_v7a/Meshes'
    pkg_b = sum(f.stat().st_size for f in pkg_dir.glob('*.uasset'))
    ratio_mesh = pkg_b / obj_b
    r4spec = load_json(C.ROAD / 'import_v3' / 'run_r4' / 'earthworks_spec_import_v1.json')
    tex_dir = C.CONTENT / 'Generated/YACS/Route_P3_063_500_v7f/Earthworks'
    tex_b = sum(f.stat().st_size for f in tex_dir.glob('*.uasset'))
    ratio_tex = tex_b / (2 * sum(p['width'] * p['height'] for p in r4spec['patches']))
    new_obj = sum(i['obj']['bytes'] for s in sections for i in s['items'])
    new_tex_texels = sum(2 * p['width'] * p['height'] for s in sections for p in s['earthworks']['patches'])
    est_mesh, est_tex = ratio_mesh * new_obj, ratio_tex * new_tex_texels
    return dict(pilot_obj_bytes=obj_b, pilot_pkg_bytes=pkg_b, ratio_pkg_per_obj=round(ratio_mesh, 4), teeth_tex_bytes=tex_b, ratio_tex_bytes_per_texel=round(ratio_tex, 4),
                new_obj_bytes=new_obj, new_texels=new_tex_texels, est_mesh_bytes=int(est_mesh), est_tex_bytes=int(est_tex),
                est_total_bytes_with_30pct=int(1.3 * (est_mesh + est_tex)), note='estimate from the pilot / teeth packages; the real numbers come from the tree diff')


# ---------------------------------------------------------------- the batch
def build_batch(params, out_base, run_name, skip_map_sha=False, skip_protected_sha=False):
    run = Path(out_base) / run_name
    if run.exists():
        refuse(f'{run} exists (numbered tries: use a new --run-name)')
    pin_map = params['map_pin_full']
    if not skip_map_sha and sha(C.MAP) != pin_map:
        refuse('live consumer map differs from the pin (check work/consumer-map-ledger.md)')
    audit_path = Path(params['audit_base_spec'])
    audit = load_json(audit_path)
    n_prot = verify_protected(audit, params, skip_protected_sha)

    run.mkdir(parents=True)
    (run / 'stage_a' / 'guard').mkdir(parents=True)
    (run / 'frames').mkdir()
    secs = []
    try:
        for s in sorted(params['sections'], key=lambda x: x['ordinal']):
            secs.append(PS.build_section(params, s, run / 'sections'))
    except Refusal:
        raise
    by_key = {s['key']: s for s in secs}
    order = [s['key'] for s in secs]
    if order != ['P3-02', 'P5-08', 'P5-07']:
        refuse(f'apply order {order} != [P3-02, P5-08, P5-07] (closure decision condition 1)')

    # priorities
    exp = params['expected_scene']
    inventory = exp['corbata_patch_priorities'] + exp['pilot_patch_priorities']
    flat = check_priorities([(s['key'], s['earthworks']['priorities']) for s in secs], inventory)
    if sorted(int(p) for p in flat) != list(range(1006, 1012)):
        refuse(f'priorities {flat} != 1006..1011')

    # windows
    boxes = {s['key']: None for s in secs}
    for s in secs:
        bs = [window_box(p) for p in s['earthworks']['patches']]
        if len(set(bs)) != 1:
            refuse(f'{s["key"]}: fill and cut windows differ')
        boxes[s['key']] = bs[0]
    p302_exist = load_json(Path(by_key['P3-02']['earthworks']['existing_patches_spec']['path']))
    map_patches = p302_exist['patches']
    if len(map_patches) != exp['corbata_patch_actors'] + exp['pilot_patch_actors']:
        refuse(f'P3-02 existing_patches_spec holds {len(map_patches)} patches, expected 6 (Corbata 4 + pilot 2)')
    # union box per map case
    for case in (exp['corbata_case'], exp['pilot_case']):
        bs = [window_box(p) for p in map_patches if (p['name'] in ('fill_p3_063_500', 'cut_p3_063_500')) == (case == exp['pilot_case'])]
        boxes[case] = (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
    over, bad = window_overlaps(boxes, params['allowed_window_overlaps'], only_with=set(order))
    if bad:
        refuse(f'earthworks windows overlap outside the allowed pinned pairs: {bad}')

    # depends_on edges
    for i, s in enumerate(secs):
        earlier = [t['case'] for t in secs[:i]]
        for dcase in s['depends_on_case']:
            if dcase not in earlier:
                refuse(f'{s["key"]}: depends_on_case {dcase} does not point backwards in the apply order')

    # global uniqueness
    labels = [i['label'] for s in secs for i in s['items'] if i['kind'] != 'post'] + [p['label'] for s in secs for p in s['posts']]
    assets = [i['asset_path'] for s in secs for i in s['items']]
    if len(set(labels)) != len(labels) or len(set(assets)) != len(assets):
        refuse('actor labels or asset paths are not unique across the batch')
    tags_cases = [s['route_tag'] for s in secs]
    if len(set(tags_cases)) != 3 or exp['pilot_route_tag'] in tags_cases:
        refuse('route tags are not distinct from each other and from the pilot')

    # post rule (pilot seam)
    p302 = by_key['P3-02']
    p302['_pilot_gen_run'] = params['pilot_gen_run']
    post_rule = shared_post_check(p302['posts'], params)
    post_report = shared_post_report(p302)

    # seam vertices (R-SEAM-3) and traces
    sv_cfg = params['seam_vertices']
    sv = seam_vertex_analysis(by_key[sv_cfg['pair'][0]], by_key[sv_cfg['pair'][1]], sv_cfg)
    sv_path = run / 'seam_vertices_2640.json'
    write_json(sv_path, sv)
    seams = [seam_trace_samples(by_key, c) for c in params['seam_pairs']]
    write_json(run / 'seam_traces.json', seams)

    # totals
    new_actors = sum(s['expected_counts']['new_actors'] for s in secs)
    totals = dict(sections=len(secs), mesh_assets=sum(s['expected_counts']['mesh_assets'] for s in secs), mesh_actors=sum(s['expected_counts']['mesh_actors'] for s in secs),
                  posts=sum(s['expected_counts']['posts'] for s in secs), new_actors=new_actors, patch_actors_new=2 * len(secs),
                  all_actors_before=exp['all_actors_before'], all_actors_after=exp['all_actors_before'] + new_actors + 2 * len(secs),
                  patch_actors_after=exp['corbata_patch_actors'] + exp['pilot_patch_actors'] + 2 * len(secs), pilot_route_tagged=exp['pilot_route_tagged'],
                  textures=sum(len(s['earthworks']['expected_texture_packages']) for s in secs),
                  triangles=sum(i['expected_triangles'] for s in secs for i in s['items']),
                  obj_files=sum(len(s['items']) for s in secs), obj_bytes=sum(i['obj']['bytes'] for s in secs for i in s['items']))
    all_items = [i for s in secs for i in s['items']]
    save_expected = sorted({i['asset_path'] for i in all_items} | {t for s in secs for t in s['earthworks']['expected_texture_packages']} | {C.MAP_PACKAGE})

    materials = {}
    for k, m in params['materials'].items():
        f = C.CONTENT / (m['object_path'].split('.')[0][len('/Game/'):] + '.uasset')
        if not f.is_file():
            refuse(f'material {k} has no .uasset at {f}')
        materials[k] = dict(object_path=m['object_path'], uasset=pin(f), note=m.get('note'))
    used = {m for i in all_items for m in ([i['materials']['map']] if i['materials']['mode'] == 'all' else list(i['materials']['map'].values()))}
    if not used <= set(materials):
        refuse(f'items use materials missing from the table: {sorted(used - set(materials))}')

    sec_out = []
    for s in secs:
        d = {k: v for k, v in s.items() if k not in ('items', 'posts', 'sources', '_pilot_gen_run')}
        d['items'] = [i['id'] for i in s['items']]
        d['earthworks'] = {k: v for k, v in s['earthworks'].items() if k != 'spec_text'}
        sec_out.append(d)
    probes = {s['key']: s['probe_item'] for s in secs}
    for s in secs:
        if s['probe_item'] not in [i['id'] for i in s['items']]:
            refuse(f'{s["key"]}: probe item {s["probe_item"]} is not an item of the section')

    guard = audit['guard']
    request = dict(
        schema='yacs.import_request.batch_g1.v1', issue=365, milestone='M3', runnable=True, variant='batch_g1_create_only', post_mode='actors',
        run_name=run_name, params=pin(Path(params['_path'])), producers=[pin(H / n) for n in ('g1_common.py', 'prepare_section_import_fixed.py', 'prepare_batch_import_fixed.py',
                                                                                                'stageA_batch_g1_ue.py', 'stageB_batch_g1_mcp.py', 'post_save_check_batch_g1.py')
                                                                          if (H / n).is_file()],
        import_tag=params['import_tag'], container=params['container'],
        map=dict(path=str(C.MAP), sha256=pin_map, bytes=C.MAP.stat().st_size, package=C.MAP_PACKAGE),
        landscape_ref=C.LANDSCAPE_REF, toolset=C.TOOLSET, compare_module=pin(C.COMPARE),
        apply_order=[s['case'] for s in secs], sections=sec_out, items=all_items, post_instances=[p for s in secs for p in s['posts']],
        probe_items=probes, materials=materials, kerb_materials=params['kerb_materials'], collision=params['collision'], tolerances=params['tolerances'],
        earthworks_params=params['earthworks'], readback_gates=params['readback_gates'], trace=params['trace'],
        expected_scene=exp, expected_counts=totals, expected_save_list=save_expected,
        seam_vertices=dict(file=pin(sv_path), query_json=sv['query_json'], points=len(sv['points']), one_step=sum(sv['one_step']),
                           pair=sv['pair'], tolerance_lsb=sv_cfg['one_step_tolerance_lsb'], summary={k: v for k, v in sv.items() if k not in ('points', 'z_a', 'z_b', 's_m', 'one_step', 'in_fp_a', 'in_fp_b', 'query_json')}),
        seam_traces=dict(file=pin(run / 'seam_traces.json'), planes=[{k: v for k, v in sd.items() if k != 'samples'} | {'samples': len(sd['samples'])} for sd in seams]),
        checks=dict(priorities=flat, window_overlaps=over, shared_post_rule=post_rule, shared_post_report=post_report, protected_checked=n_prot,
                    protected_sha_checked=not skip_protected_sha, map_sha_checked=not skip_map_sha),
        gates={s['key']: s['gates']['statuses'] for s in secs}, accepted_exceptions=params['accepted_exceptions'],
        audit_base=pin(audit_path), guard=guard, disk=disk_estimate(secs),
        quality_reduction=False, computer_use=False)
    write_json(run / 'import_request_v1.json', request)

    created = [s['content_folder'] for s in secs]
    mesh_files = [str(C.CONTENT / (i['asset_path'][len('/Game/'):] + '.uasset')) for i in all_items]
    exp_changes = dict(
        schema='yacs.expected_changes.v1', changed_files=[str(C.MAP)], changed_allowed=mesh_files,
        created_folder_prefixes=created, created_package_prefixes=[s['mesh_root'].rsplit('/', 1)[0] for s in secs],
        optional_created=[str(C.CONTENT / '__ExternalActors__'), str(C.CONTENT / '__ExternalObjects__')],
        expected_added_counts={'mesh_packages': len(all_items), 'earthworks_textures': totals['textures']},
        note='Baseline = tree_before_stage_a.json. Stage A creates the mesh packages (3 new folders); stage B re-saves them (collision) and creates the 12 earthworks '
             'textures; the map changes. NOTHING is removed. Everything else (including the pilot folders Route_P3_063_500_v7a / v7f) must stay byte-identical.',
        protected=dict(spec=str(audit_path), count=n_prot, map_expected_sha_before=pin_map))
    write_json(run / 'expected_changes_v1.json', exp_changes)

    # stage A
    template = STAGE_A_SCRIPT.read_text(encoding='utf-8')
    script = run / 'stage_a' / 'stageA_batch_g1_ue_run.py'
    write_bytes_lf(script, template.replace('__RUN_DIR__', str(run).replace('\\', '/')))
    stage = {k: audit[k] for k in ('project', 'consumer', 'level', 'external_plugin', 'plugin_files', 'quality_reference', 'quality_cvars', 'protected')}
    stage.update(purpose='Stage A of the batch G1 create-only import: import the generator OBJs of P3-02, P5-08 and P5-07 (%d meshes) with the preview_v1 import options and '
                         'save them as NEW mesh packages under the three Route_* folders. The consumer map is never loaded and never written.' % len(all_items),
                 issue=365, milestone='M3', inherited_from=pin(audit_path), frame_plan=[], abort_flag_path=str(run / 'stage_a/guard/ABORT_RESERVE.json'),
                 producers=[pin(script), pin(C.ONESHOT), pin(Path(__file__)), pin(STAGE_A_SCRIPT)] + [pin(C.GUARD_DIR / n) for n in ('yacs_memory_guard.py', 'Invoke-YacsMemoryGuard.ps1', 'YacsMemoryGuard.psm1')],
                 guard=guard, meshes={f'{i["section"]}:{i["id"]}': i['obj'] for i in all_items}, save_authorized=False, computer_use=False, quality_reduction=False,
                 stage_a_writes='new asset packages only (see expected_changes_v1.json); the MAP is not saved', performance_status='DEFERRED_AFTER_M3', performance_pass=False)
    write_json(run / 'stage_a' / 'spec.json', stage, indent=2)
    return request, secs, sv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-name', default='run_g1_v1')
    ap.add_argument('--params', default=str(H / 'g1_params.json'))
    ap.add_argument('--out-base', default=str(H))
    ap.add_argument('--skip-map-sha', action='store_true', help='offline draft only')
    ap.add_argument('--skip-protected-sha', action='store_true', help='size+mtime only (offline draft); the real run must not use it')
    a = ap.parse_args()
    params = load_json(a.params)
    params['_path'] = a.params
    try:
        req, secs, sv = build_batch(params, a.out_base, a.run_name, a.skip_map_sha, a.skip_protected_sha)
    except Refusal as e:
        print('REFUSING: ' + str(e))
        sys.exit(1)
    print(C.dump_text(dict(run=str(Path(a.out_base) / a.run_name), totals=req['expected_counts'], priorities=req['checks']['priorities'], overlaps=req['checks']['window_overlaps'],
                           seam_vertices=req['seam_vertices']['summary'], shared_post=req['checks']['shared_post_rule'], shared_post_report=req['checks']['shared_post_report'],
                           disk=req['disk'], protected_sha_checked=req['checks']['protected_sha_checked'], map_sha_checked=req['checks']['map_sha_checked'])))


if __name__ == '__main__':
    main()
