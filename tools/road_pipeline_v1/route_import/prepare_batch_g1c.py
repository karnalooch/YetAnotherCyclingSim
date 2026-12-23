"""prepare_batch_g1c.py: batch G1c = P5-06 (NEW case) + P5-07 re-saved as v3d (edge-face mesh REPLACED, earthworks case REPLACED) -> ONE import request. OFFLINE ONLY.
Issue #365, M3. Scope (BINDING): sections/P5-06/DECISION_P5-06_v2_20261113.md.

  python -I -B prepare_batch_g1c.py --run-name run_g1c_v1 [--params g1c_params.json] [--skip-protected-sha] [--out-base <dir>]

Derived from prepare_batch_import_fixed.py (its pure checks and seam helpers are IMPORTED unchanged). Documented differences (DIFF/NOTES in NOTES_batch_g1c.txt):
  D1 two sections in apply order P5-07 (v3d, 1010/1011, REPLACE) then P5-06 (1012/1013, NEW); priorities {1010..1013} disjoint from the other map priorities {1000..1009}.
  D2 P5-07 imports ONLY the pavement (edge-face) mesh into the new folder Route_P5_07_v3d; every other P5-07 OBJ/post is proven byte-identical to the saved G1 request (scope proof, fail closed).
     The replacement actor keeps the OLD label, folder and tags of the saved actor; the 3 provenance tags (mesh sha, generator variant, generator sha) are updated and
     one tag yacs.import.replaced=<import tag> is added.
  D3 the earthworks case of P5-07 is replaced (adopt_existing, replaced_actors must be 2); P5-06 is new (replaced_actors must be 0).
  D4 pre-patch baseline for the replaced case (beyond_ramp, parapet_foot): pre_patch_baseline_v1.json (see g1c_params pre_patch_baseline).
  D6 seam_vertex_analysis_g1c (copy with one documented change: vertices that only P5-07 v3d governs, see its docstring).
  D5 seam planes 2120 (P5-06/P5-07) and 2640 (P5-07/P5-08); R-SEAM-3 vertices at 2120 (A = P5-06, B = P5-07 v3d).
"""
import argparse
import json
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import numpy as np  # noqa: E402

import g1_common as C  # noqa: E402
import prepare_batch_import_fixed as PB  # noqa: E402
import prepare_section_import_g1c as PS  # noqa: E402
from g1_common import Refusal, load_json, pin, refuse, sha, write_bytes_lf, write_json  # noqa: E402

STAGE_A_SCRIPT = H / 'stageA_batch_g1c_ue.py'
PRODUCERS = ('g1_common.py', 'prepare_section_import_g1c.py', 'prepare_batch_g1c.py', 'stageA_batch_g1c_ue.py', 'stageB_batch_g1c_mcp.py', 'post_save_check_batch_g1c.py',
             'rollback_batch_g1c.py', 'derive_seam_class_g1c.py', 'derive_seam_traces_g1c.py')
PROVENANCE_TAGS = ('yacs.mesh.sha256=', 'yacs.generator.variant=', 'yacs.generator.sha256=')


def window_boxes_of_specs(params):
    out = {}
    for name, p in params['window_specs'].items():
        sp = load_json(p)
        bs = [PB.window_box(x) for x in sp['patches']]
        out[name] = (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
    return out


def scope_proof_p5_07(sec, g1):
    """D2: every P5-07 OBJ of the v3d run except the pavement equals the saved G1 request; every post instance equals."""
    facts = {'same': [], 'differs': []}
    g1_items = {i['id']: i for i in g1['items'] if i['section'] == 'P5-07'}
    new_pins = sec['all_item_pins']
    if sorted(new_pins) != sorted(g1_items):
        refuse(f'P5-07 v3d item ids {sorted(new_pins)} differ from the saved G1 ids {sorted(g1_items)}')
    for iid, pn in new_pins.items():
        (facts['same'] if pn['sha256'] == g1_items[iid]['obj']['sha256'] else facts['differs']).append(iid)
    if facts['differs'] != ['pavement']:
        refuse(f'P5-07 v3d OBJs that differ from the saved G1 request: {facts["differs"]} (expected exactly [pavement])')
    g1_posts = {p['id']: p for p in g1['post_instances'] if p['section'] == 'P5-07'}
    new_posts = {p['id']: p for p in sec['all_posts']}
    if sorted(g1_posts) != sorted(new_posts):
        refuse('P5-07 v3d post instance ids differ from the saved G1 request')
    for pid, p in new_posts.items():
        q = g1_posts[pid]
        if p['location_ue_cm'] != q['location_ue_cm'] or p['scale'] != q['scale'] or p['item'] != q['item']:
            refuse(f'P5-07 post {pid} differs from the saved G1 request')
    facts['posts_equal'] = len(new_posts)
    # the surfaces mesh (p5_07.obj, not imported) must be byte identical to run_v2 (decision)
    s_new = Path(sec['generator_run']) / 'surfaces' / 'p5_07.obj'
    s_old = C.ROAD / 'sections/P5-07/run_v2/surfaces/p5_07.obj'
    facts['surfaces_obj_identical_to_run_v2'] = sha(s_new) == sha(s_old)
    if not facts['surfaces_obj_identical_to_run_v2']:
        refuse('surfaces/p5_07.obj of run_v3d differs from run_v2 (the decision says byte-identical)')
    return facts, g1_items['pavement']


def pre_patch_baseline(sec, params, g1_ew):
    """D4. For every pre_patch set of the replaced case: pre-patch z at the v3d points by XY match to the run_v2 points of the G1 pre-apply read."""
    cfg = params['pre_patch_baseline']
    out = {'source': pin(Path(cfg['source'])), 'sets': {}}
    for n in cfg['sets']:
        new = load_json(Path(sec['reads'][n]['path']))
        old = load_json(cfg['old_readbacks'].format(set=n).replace('{set}', n))
        zb = g1_ew['z_before'][n]
        if len(zb) != len(old['points']):
            refuse(f'G1 z_before[{n}] has {len(zb)} values for {len(old["points"])} run_v2 points')
        idx = {(round(p[0], 4), round(p[1], 4)): i for i, p in enumerate(old['points'])}
        z, unmatched = [], []
        for k, p in enumerate(new['points']):
            j = idx.get((round(p[0], 4), round(p[1], 4)))
            if j is None:
                unmatched.append(k)
                z.append(None)
            else:
                z.append(zb[j])
        out['sets'][n] = dict(n=len(z), matched=len(z) - len(unmatched), unmatched=unmatched, z_cm=z)
    return out


def seam_vertex_analysis_g1c(sec_a, sec_b, cfg):
    """COPY of prepare_batch_import_fixed.seam_vertex_analysis with ONE documented change (D6): a vertex whose two predictions differ by more than the one-step tolerance is accepted
    when the LATER-applied case (A = P5-06, 1012/1013) writes nothing there (alpha 0: the map value is governed by P5-07 v3d alone, z_b) or only a partial alpha (< 1: the applied
    composite decides, judged by the class recipe of fixed3 where a valid baseline exists, otherwise recorded); alpha 1 of the later case with a larger difference is refused. These are the 27 fill-A / 15 fill-H
    cells outside P5-06's patch coverage that the review (REVIEW_coordinator_P5-06_v2.md section 5) lists as the map-visible change of the P5-07 re-save. Such vertices are
    listed (only_b) and judged strictly against z_b. Everything else (footprint agreement, one-step tolerance) is unchanged."""
    np_ = np
    psa, za = PB.load_pred(sec_a)
    psb, zb = PB.load_pred(sec_b)
    t0, t1 = psa['grid_translation_cm']
    if [t0, t1] != list(psb['grid_translation_cm']) or psa['grid_cm'] != psb['grid_cm']:
        refuse('the two predictions use different vertex grids')
    g, lsb = psa['grid_cm'], psa['lsb_cm']
    gy = np_.arange(max(psa['gy'][0], psb['gy'][0]), min(psa['gy'][1], psb['gy'][1]) + 1)
    gx = np_.arange(max(psa['gx'][0], psb['gx'][0]), min(psa['gx'][1], psb['gx'][1]) + 1)
    if len(gy) == 0 or len(gx) == 0:
        refuse('no vertex overlap between the two predictions')
    A = za[gy[0] - psa['gy'][0]:gy[-1] - psa['gy'][0] + 1, gx[0] - psa['gx'][0]:gx[-1] - psa['gx'][0] + 1]
    Bz = zb[gy[0] - psb['gy'][0]:gy[-1] - psb['gy'][0] + 1, gx[0] - psb['gx'][0]:gx[-1] - psb['gx'][0] + 1]
    VX = np_.repeat((t0 + g * gy)[:, None], len(gx), axis=1)
    VY = np_.repeat((t1 - g * gx)[None, :], len(gy), axis=0)
    pa, shp = PB.footprint_polygon(sec_a)
    pb, _ = PB.footprint_polygon(sec_b)
    in_a = np_.zeros(A.shape, bool)
    in_b = np_.zeros(A.shape, bool)
    for poly, arr in ((pa, in_a), (pb, in_b)):
        bnd = poly.bounds
        sel = (VX > bnd[0] - 1) & (VX < bnd[2] + 1) & (VY > bnd[1] - 1) & (VY < bnd[3] + 1)
        arr[sel] = shp.contains_xy(poly, VX[sel], VY[sel])
    d = A - Bz
    ad = np_.abs(d)
    nz = ad > 1e-6
    if (nz & (in_a | in_b)).any():
        refuse(f'R-SEAM-3 violated: {(nz & (in_a | in_b)).sum()} vertices inside a pavement footprint differ between the two predictions')
    al_a, al_b = PB.alpha_at(PB.patch_alpha_rasters(sec_a), VX, VY), PB.alpha_at(PB.patch_alpha_rasters(sec_b), VX, VY)
    big = ad > cfg['one_step_tolerance_lsb'] * lsb
    only_b = big & (al_a == 0)
    partial_big = big & (al_a > 0) & (al_a < 0.999)
    if (big & (al_a >= 0.999)).any():
        refuse(f'predictions differ by more than {cfg["one_step_tolerance_lsb"]} height steps at {(big & (al_a >= 0.999)).sum()} vertices where the later-applied case writes alpha 1')
    shared = (al_a > 0) & (al_b > 0)
    shared1 = (al_a >= 0.999) & (al_b >= 0.999)
    s_of = PB.route_s_function(sec_a)
    s_all = s_of(VX.ravel(), VY.ravel()).reshape(VX.shape)
    near = np_.abs(s_all - cfg['plane_s_m']) <= cfg['near_plane_m']
    sel = near | nz
    idx = np_.argwhere(sel)
    pts = [[float(VX[i, j]), float(VY[i, j])] for i, j in idx]
    doc = dict(
        pair=cfg['pair'], plane_s_m=cfg['plane_s_m'], lsb_cm=lsb, overlap_rows=[int(gy[0]), int(gy[-1])], overlap_cols=[int(gx[0]), int(gx[-1])], overlap_vertices=int(A.size),
        nonzero_diff_vertices=int(nz.sum()), nonzero_diff_in_lsb=sorted(round(float(ad[nz][k] / lsb), 4) for k in range(int(nz.sum()))),
        only_b_vertices=int(only_b.sum()), only_b_diff_in_lsb=sorted(round(float(ad[only_b][k] / lsb), 4) for k in range(int(only_b.sum()))),
        partial_big_vertices=int(partial_big.sum()), partial_big_diff_in_lsb=sorted(round(float(ad[partial_big][k] / lsb), 4) for k in range(int(partial_big.sum()))),
        vertices_in_footprint_a=int(in_a.sum()), vertices_in_footprint_b=int(in_b.sum()), alpha_shared_vertices=int(shared.sum()), alpha1_shared_vertices=int(shared1.sum()),
        alpha_shared_max_abs_diff_cm=float(ad[shared].max()) if shared.any() else 0.0, near_plane_vertices=int(near.sum()), selected_vertices=len(pts),
        points=pts, z_a=[float(A[i, j]) for i, j in idx], z_b=[float(Bz[i, j]) for i, j in idx], s_m=[round(float(s_all[i, j]), 4) for i, j in idx],
        one_step=[bool(nz[i, j] and not only_b[i, j] and not partial_big[i, j]) for i, j in idx], partial_big=[bool(partial_big[i, j]) for i, j in idx], only_b=[bool(only_b[i, j]) for i, j in idx],
        in_fp_a=[bool(in_a[i, j]) for i, j in idx], in_fp_b=[bool(in_b[i, j]) for i, j in idx],
        query_json=C.json.dumps({'schema': 'yacs.road-earthworks.read.v1', 'points': pts}, separators=(',', ':')))
    doc['alpha1_shared_with_one_step_diff'] = int((shared1 & nz).sum())
    return doc


def build(params, out_base, run_name, skip_protected_sha=False, skip_map_sha=False):
    run = Path(out_base) / run_name
    if run.exists():
        refuse(f'{run} exists (numbered tries: use a new --run-name)')
    pin_map = params['map_pin_full']
    if not skip_map_sha and sha(C.MAP) != pin_map:
        refuse('live consumer map differs from the pin (check work/consumer-map-ledger.md)')
    audit_path = Path(params['audit_base_spec'])
    audit = load_json(audit_path)
    n_prot = PB.verify_protected(audit, params, skip_protected_sha)
    g1 = load_json(params['g1_request'])
    if g1['map']['sha256'] == pin_map:
        refuse('the G1 request already carries the new map pin')
    run.mkdir(parents=True)
    (run / 'stage_a' / 'guard').mkdir(parents=True)
    (run / 'frames').mkdir()
    secs = [PS.build_section(params, s, run / 'sections') for s in sorted(params['sections'], key=lambda x: x['ordinal'])]
    by_key = {s['key']: s for s in secs}
    if [s['key'] for s in secs] != ['P5-07', 'P5-06']:
        refuse('apply order must be [P5-07, P5-06]')
    exp = params['expected_scene']
    s07, s06 = by_key['P5-07'], by_key['P5-06']
    s07['replace'] = True
    s06['replace'] = False
    # ---- scope proof P5-07 and the replacement item
    facts, old_item = scope_proof_p5_07(s07, g1)
    if s07['expected_counts']['mesh_assets'] != 1 or s07['expected_counts']['posts'] != 0:
        refuse('P5-07 must import exactly one mesh asset and no post')
    new_item = s07['items'][0]
    if new_item['id'] != 'pavement' or new_item['kind'] != 'pavement':
        refuse('P5-07 replacement item is not the pavement')
    tags = []
    for t in old_item['tags']:
        for pre in PROVENANCE_TAGS:
            if t.startswith(pre):
                t = next(x for x in new_item['tags'] if x.startswith(pre))
        tags.append(t)
    tags.append('yacs.import.replaced=' + params['import_tag'].split('=', 1)[1])
    new_item.update(label=old_item['label'], tags=tags, old_tags=old_item['tags'], old_asset_path=old_item['asset_path'], old_object_path=old_item['object_path'],
                    old_obj=old_item['obj'], old_triangles=old_item['expected_triangles'], old_actor_location_ue_cm=old_item['actor_location_ue_cm'], replaces_actor=True)
    if max(abs(a - b) for a, b in zip(new_item['actor_location_ue_cm'], old_item['actor_location_ue_cm'])) > 0.01:
        refuse('the v3d pavement actor location differs from the saved actor location (a transform change is out of scope)')
    s07['old_mesh_actor_label'] = old_item['label']
    # ---- priorities / windows
    flat = PB.check_priorities([(s['key'], s['earthworks']['priorities']) for s in secs], params['inventory_priorities_other'])
    if sorted(int(p) for p in flat) != [1010, 1011, 1012, 1013]:
        refuse(f'priorities {flat} != 1010..1013')
    boxes = {}
    for s in secs:
        bs = [PB.window_box(p) for p in s['earthworks']['patches']]
        if len(set(bs)) != 1:
            refuse(f'{s["key"]}: fill and cut windows differ')
        boxes[s['key']] = bs[0]
    others = window_boxes_of_specs(params)
    boxes.update(others)
    over, bad = PB.window_overlaps(boxes, params['allowed_window_overlaps'], only_with={'P5-06', 'P5-07'})
    if bad:
        refuse(f'earthworks windows overlap outside the allowed pairs: {bad}')
    # ---- global uniqueness (new labels only; the replaced label is the old one of a removed actor)
    labels = [i['label'] for s in secs for i in s['items'] if i['kind'] != 'post'] + [p['label'] for s in secs for p in s['posts']]
    if len(set(labels)) != len(labels):
        refuse('actor labels are not unique across the batch')
    live_labels = {i['label'] for i in g1['items'] if i['section'] != 'P5-07' or i['id'] != 'pavement'} | {p['label'] for p in g1['post_instances']}
    if set(labels) & live_labels:
        refuse(f'new labels clash with live G1 labels: {sorted(set(labels) & live_labels)[:3]}')
    assets = [i['asset_path'] for s in secs for i in s['items']]
    if len(set(assets)) != len(assets):
        refuse('asset paths are not unique')
    if s06['route_tag'] in (exp['pilot_route_tag'],) or s06['route_tag'] in exp['section_route_tags_before']:
        refuse('the P5-06 route tag clashes with a tag already in the map')
    # ---- seam vertices 2120 (R-SEAM-3) and traces
    sv_cfg = params['seam_vertices']
    sv = seam_vertex_analysis_g1c(by_key[sv_cfg['pair'][0]], by_key[sv_cfg['pair'][1]], sv_cfg)
    sv_path = run / 'seam_vertices_2120.json'
    write_json(sv_path, sv)
    seams = []
    for cfg in params['seam_pairs']:
        cfg = dict(cfg)
        by = dict(by_key)
        if cfg.get('twin_external'):
            ext = cfg['twin_external']
            by['_ext'] = {'generator_run': ext['run'], 'key': 'P5-08'}
            cfg['twin'] = {'section': '_ext', 'role': ext['role']}
        seams.append(PB.seam_trace_samples(by, cfg))
    write_json(run / 'seam_traces.json', seams)
    # ---- pre-patch baseline for the replaced case
    g1_ew = load_json(params['pre_patch_baseline']['source'])
    base = pre_patch_baseline(s07, params, g1_ew)
    write_json(run / 'pre_patch_baseline_v1.json', base)
    # ---- totals
    new_actors = s06['expected_counts']['new_actors']
    totals = dict(sections=2, mesh_assets=sum(s['expected_counts']['mesh_assets'] for s in secs), mesh_actors_new=s06['expected_counts']['mesh_actors'], mesh_actors_replaced=1,
                  posts=s06['expected_counts']['posts'], new_actors=new_actors, patch_actors_new=2, patch_actors_replaced=2,
                  all_actors_before=exp['all_actors_before'], all_actors_after=exp['all_actors_before'] + new_actors + 2,
                  patch_actors_after=exp['patch_actor_rows_before'] + 2, pilot_route_tagged=exp['pilot_route_tagged'],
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
        d = {k: v for k, v in s.items() if k not in ('items', 'posts', 'sources', 'all_posts', 'all_item_pins')}
        d['items'] = [i['id'] for i in s['items']]
        d['earthworks'] = {k: v for k, v in s['earthworks'].items() if k != 'spec_text'}
        d['expected_tagged_after'] = (exp['section_route_tags_before'][s['route_tag']] if s['replace'] else s['expected_counts']['new_actors'])
        sec_out.append(d)
    probes = {s['key']: s['probe_item'] for s in secs}
    request = dict(
        schema='yacs.import_request.batch_g1c.v1', issue=365, milestone='M3', runnable=True, variant='batch_g1c_new_case_plus_replace', post_mode='actors', run_name=run_name,
        decision=pin(C.ROAD / 'sections/P5-06/DECISION_P5-06_v2_20261113.md'), g1_request=pin(Path(params['g1_request'])),
        params=pin(Path(params['_path'])), producers=[pin(H / n) for n in PRODUCERS if (H / n).is_file()],
        import_tag=params['import_tag'], container=params['container'],
        map=dict(path=str(C.MAP), sha256=pin_map, bytes=C.MAP.stat().st_size, package=C.MAP_PACKAGE),
        landscape_ref=C.LANDSCAPE_REF, toolset=C.TOOLSET, compare_module=pin(C.COMPARE),
        apply_order=[s['case'] for s in secs], replace_cases=[s['case'] for s in secs if s['replace']], sections=sec_out, items=all_items,
        post_instances=[p for s in secs for p in s['posts']], probe_items=probes, materials=materials, kerb_materials=params['kerb_materials'], collision=params['collision'],
        tolerances=params['tolerances'], earthworks_params=params['earthworks'], readback_gates=params['readback_gates'], trace=params['trace'],
        expected_scene=exp, expected_counts=totals, expected_save_list=save_expected,
        seam_vertices=dict(file=pin(sv_path), query_json=sv['query_json'], points=len(sv['points']), one_step=sum(sv['one_step']), pair=sv['pair'], plane_s_m=sv['plane_s_m'],
                           tolerance_lsb=sv_cfg['one_step_tolerance_lsb'],
                           summary={k: v for k, v in sv.items() if k not in ('points', 'z_a', 'z_b', 's_m', 'one_step', 'partial_big', 'only_b', 'in_fp_a', 'in_fp_b', 'query_json')}),
        seam_traces=dict(file=pin(run / 'seam_traces.json'), planes=[{k: v for k, v in sd.items() if k != 'samples'} | {'samples': len(sd['samples'])} for sd in seams]),
        pre_patch_baseline=dict(file=pin(run / 'pre_patch_baseline_v1.json'), sets={n: {k: v for k, v in b.items() if k != 'z_cm'} for n, b in base['sets'].items()}),
        checks=dict(priorities=flat, window_overlaps=over, protected_checked=n_prot, protected_sha_checked=not skip_protected_sha, p5_07_scope_proof=facts),
        gates={s['key']: s['gates']['statuses'] for s in secs}, accepted_exceptions=params['accepted_exceptions'],
        audit_base=pin(audit_path), guard=audit['guard'], disk=PB.disk_estimate(secs), quality_reduction=False, computer_use=False)
    write_json(run / 'import_request_v1.json', request)
    mesh_files = [str(C.CONTENT / (i['asset_path'][len('/Game/'):] + '.uasset')) for i in all_items]
    exp_changes = dict(
        schema='yacs.expected_changes.v1', changed_files=[str(C.MAP)], changed_allowed=mesh_files, created_folder_prefixes=[s['content_folder'] for s in secs],
        created_package_prefixes=[s['mesh_root'].rsplit('/', 1)[0] for s in secs], optional_created=[str(C.CONTENT / '__ExternalActors__'), str(C.CONTENT / '__ExternalObjects__')],
        expected_added_counts={'mesh_packages': len(all_items), 'earthworks_textures': totals['textures']},
        note='Baseline = tree_before_stage_a.json. Stage A creates the mesh packages (2 new folders Route_P5_07_v3d, Route_P5_06_v2); stage B re-saves them (collision) and creates the '
             '8 earthworks textures; the map changes. NOTHING is removed; the saved P5-07 v2f packages and everything else must stay byte-identical.',
        protected=dict(spec=str(audit_path), count=n_prot, map_expected_sha_before=pin_map))
    write_json(run / 'expected_changes_v1.json', exp_changes)
    template = STAGE_A_SCRIPT.read_text(encoding='utf-8')
    script = run / 'stage_a' / 'stageA_batch_g1c_ue_run.py'
    write_bytes_lf(script, template.replace('__RUN_DIR__', str(run).replace('\\', '/')))
    stage = {k: audit[k] for k in ('project', 'consumer', 'level', 'external_plugin', 'plugin_files', 'quality_reference', 'quality_cvars', 'protected')}
    stage.update(purpose='Stage A of the batch G1c import: import the generator OBJs of P5-06 (new) and the P5-07 v3d pavement (%d meshes) with the batch G1 import options, apply the ribbon '
                         'no-collision fix to the new edge-line mesh, and save them as NEW mesh packages. The consumer map is never loaded and never written.' % len(all_items),
                 issue=365, milestone='M3', inherited_from=pin(audit_path), frame_plan=[], abort_flag_path=str(run / 'stage_a/guard/ABORT_RESERVE.json'),
                 producers=[pin(script), pin(C.ONESHOT), pin(Path(__file__)), pin(STAGE_A_SCRIPT)] + [pin(C.GUARD_DIR / n) for n in ('yacs_memory_guard.py', 'Invoke-YacsMemoryGuard.ps1', 'YacsMemoryGuard.psm1')],
                 guard=audit['guard'], meshes={f'{i["section"]}:{i["id"]}': i['obj'] for i in all_items}, save_authorized=False, computer_use=False, quality_reduction=False,
                 stage_a_writes='new asset packages only (see expected_changes_v1.json); the MAP is not saved', performance_status='DEFERRED_AFTER_M3', performance_pass=False)
    write_json(run / 'stage_a' / 'spec.json', stage, indent=2)
    return request, secs, sv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-name', default='run_g1c_v1')
    ap.add_argument('--params', default=str(H / 'g1c_params.json'))
    ap.add_argument('--out-base', default=str(H))
    ap.add_argument('--skip-protected-sha', action='store_true', help='offline draft only')
    a = ap.parse_args()
    params = load_json(a.params)
    params['_path'] = a.params
    try:
        req, secs, sv = build(params, a.out_base, a.run_name, a.skip_protected_sha)
    except Refusal as e:
        print('REFUSING: ' + str(e))
        sys.exit(1)
    print(C.dump_text(dict(run=str(Path(a.out_base) / a.run_name), totals=req['expected_counts'], priorities=req['checks']['priorities'], overlaps=req['checks']['window_overlaps'],
                           seam_vertices=req['seam_vertices']['summary'], scope=req['checks']['p5_07_scope_proof'], baseline=req['pre_patch_baseline']['sets'], disk=req['disk'],
                           protected_sha_checked=req['checks']['protected_sha_checked'])))


if __name__ == '__main__':
    main()
