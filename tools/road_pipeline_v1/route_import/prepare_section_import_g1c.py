"""G1c COPY of prepare_section_import_fixed.py (DIFF_prepare_section_fixed_to_g1c.txt): (1) G-D may read EXCEEDED_EXPLAINED_CLASS2 (v7h rule, accepted by DECISION_P5-06_v2); (2) params section key only_items filters the items/posts AFTER the OBJ coverage check, and the unfiltered item pins are returned as all_item_pins; (3) the gates folder may be an absolute path; (4) a raster named outside the run folder is accepted when its SHA-256 equals the pin and the same-named file in the run folder has the same SHA-256.
prepare_section_import.py: ONE generator section run folder -> one section import description (batch G1, issue #365, M3). OFFLINE ONLY.

  python -I -B prepare_section_import.py --section P3-02 --ordinal 1 --out <dir> [--params g1_params.json]

Reads only: the generator run folder, its gates folder, the params file and (for the kerb frame sanity check) the pavement mesh JSON.
Writes only below --out: <out>/<key>/{section_request_v1.json, earthworks_spec_import_v1.json, gates_summary.json, derived/*.obj}.
Refuses to write into an existing <out>/<key>. No UE, MCP, Houdini, GPU, git or deletion.

What it derives (everything from the run folder, nothing hard-coded to P3-02 / P5-08 / P5-07):
  identity   case = resolved_spec earthworks.case, tag = earthworks.patch_tag, piece = earthworks.treated[0], section_id, generator variant (gen_v7e / gen_v7g
             from the mesh JSON producer path), run version (run_v6 -> v6), content folder Route_<SEC>_<ver> (e.g. Route_P3_02_v6 from params mesh_folder)
  items      pavement, edge_lines, parapet_<id>, kerb_<id>, logs_run<k>, post_L<nnn> (mesh asset only; the posts stay ACTORS), lip_<entry>
  posts      one actor per instance of rail_instances.json (location = post top centre, scale [sxy, sxy, 1], yaw 0 only)
  tags       yacs.route=<case>, yacs.section=<id>, yacs.import=<batch tag>, yacs.piece, yacs.kind, yacs.generator.variant/sha256, yacs.mesh.sha256,
             yacs.lip.entry, yacs.post=<Pnnn>:<item>
  earthworks spec of the run minus section_notes, texture_package_root, adopt_existing, 2 patches, priorities 1004 + 2*ordinal (+1), raster SHA on disk,
             expected texture package names T_RoadEarthworks_<patch>_<H|A>_<spec sha8>
  gates      gates.json copied; refuses on FAIL, on EXCEEDED_EXPLAINED outside accepted_exceptions, on a failing seam row

DEVIATION from the design (documented, not hidden): the kerb OBJs of gen_v7d/v7e (rt_kerb.py) are in METRES, frame-relative (x=E-E0, y=N-N0, z=up), with no
'actor location' header. Imported as they are they would be 100x too small. This script writes a converted COPY (cm, local to a UE actor location, same
convention as every other OBJ of the generators) under derived/ and pins both the source and the copy. The source file is never edited.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

import g1_common as C  # noqa: E402
from g1_common import Refusal, case_up, load_json, pin, read_obj, refuse, sec_up, sha, sha_bytes, write_bytes_lf, write_json  # noqa: E402

OK_STATUS = ('PASS', 'INFO')


def convert_kerb_obj(src, dst, source_sha, label):
    """Metres / frame-relative -> cm / local to a UE actor location. Faces, vt and usemtl lines are kept verbatim."""
    lines = Path(src).read_text(encoding='utf-8').splitlines()
    verts = [tuple(float(t) for t in ln.split()[1:4]) for ln in lines if ln.startswith('v ')]
    if not verts:
        refuse(f'{src}: no vertices')
    xs, ys, zs = zip(*verts)
    # UE position of a vertex: (100 x, -100 y, 100 z) (UE y = 100 (N0 - N) and OBJ y = N - N0); UE local y = -OBJ local y
    loc = [round(100.0 * min(xs), 2), round(-100.0 * max(ys), 2), round(100.0 * min(zs), 2)]
    out = [f'# YACS kerb {label}: import_batch_g1 conversion of {Path(src).name} (sha256 {source_sha}); metres frame-relative -> right-handed x=E y=N z=up, cm, '
           f'local to UE actor location {loc!r}; vt, faces and usemtl as in the source; no vn']
    for ln in lines:
        if ln.startswith('#'):
            continue
        if ln.startswith('o '):
            # FIX g1_fix1: UE's OBJ import makes ONE slot (defaultMat) from 'o' groups; 'g' groups + usemtl give one slot per usemtl (as the parapet OBJs do)
            out.append('g ' + ln[2:])
            continue
        if ln.startswith('v '):
            x, y, z = (float(t) for t in ln.split()[1:4])
            out.append('v %.4f %.4f %.4f' % (100.0 * x - loc[0], 100.0 * y + loc[1], 100.0 * z - loc[2]))
        else:
            out.append(ln)
    text = '\n'.join(out) + '\n'
    write_bytes_lf(dst, text)
    return loc


def kerb_frame_sanity(loc, converted_obj, pave_mesh_json):
    """Largest distance (m) from a converted kerb vertex (UE cm, xy) to the nearest pavement vertex: a kerb sits next to the road."""
    pm = load_json(pave_mesh_json)
    pv = np.asarray(pm['vertices_ue_cm'], float)[:, :2]
    kv = []
    for ln in Path(converted_obj).read_text(encoding='utf-8').splitlines():
        if ln.startswith('v '):
            x, y, _z = (float(t) for t in ln.split()[1:4])
            kv.append((x + loc[0], -y + loc[1]))
    kv = np.asarray(kv, float)
    worst = 0.0
    for i in range(0, len(kv), 256):
        d = np.sqrt(((kv[i:i + 256, None, :] - pv[None, :, :]) ** 2).sum(-1)).min(axis=1)
        worst = max(worst, float(d.max()))
    return worst / 100.0


def gather_gates(gates_dir, accepted):
    g = load_json(Path(gates_dir) / 'gates.json')
    rows, bad = {}, []
    for gid, row in g['gates'].items():
        st = str(row.get('status'))
        rows[gid] = st
        ok = st in OK_STATUS or st.startswith('NOT_APPLICABLE') or (st in ('EXCEEDED_EXPLAINED', 'EXCEEDED_EXPLAINED_CLASS2') and gid in accepted)
        if not ok:
            bad.append((gid, st))
    seam_rows = {k: v for k, v in rows.items() if k.startswith('SEAM') or k == 'G-B'}
    summ = g.get('summary', {})
    if summ.get('fail'):
        bad.append(('summary.fail', summ['fail']))
    if bad:
        refuse(f'gates not acceptable in {gates_dir}: {bad}')
    return dict(gates=pin(Path(gates_dir) / 'gates.json'), statuses=rows, seam_rows=seam_rows, summary=summ,
                accepted_exceptions=sorted(g_ for g_, s in rows.items() if s == 'EXCEEDED_EXPLAINED'))


def build_section(params, sec, out_root, ordinal=None, dry=False):
    """Return the section description dict; writes the section folder unless dry=True."""
    key = sec['key']
    ordinal = sec['ordinal'] if ordinal is None else ordinal
    run = Path(sec['dir']) / sec['run']
    gates_dir = Path(sec['dir']) / sec['gates']
    ver = sec['run'].split('_', 1)[1]
    rs = load_json(run / 'resolved_spec.json')
    ew = rs['earthworks']
    case, tag, piece, section_id = ew['case'], ew['patch_tag'], ew['treated'][0], rs['section_id']
    CASE = case_up(case)
    SEC = sec_up(key)
    mesh_folder = sec['mesh_folder']
    mesh_root = f'/Game/Generated/YACS/{mesh_folder}/Meshes'
    tex_root = f'/Game/Generated/YACS/{mesh_folder}/Earthworks'
    label_prefix = f'YACS_Route_{SEC}_{ver}_'
    actor_folder = f'YACS/Route_{SEC}_g1'
    route_tag = f'yacs.route={case}'
    import_tag = params['import_tag']
    new_folder = C.CONTENT / 'Generated' / 'YACS' / mesh_folder
    if not params.get('offline_replay', False) and new_folder.exists() and any(q.is_file() for q in new_folder.rglob('*')):
        refuse(f'{new_folder} already holds files (quarantine it with rollback_batch_g1.py first)')
    out = Path(out_root) / key
    if not dry and out.exists():
        refuse(f'{out} exists (numbered tries: use a new run name)')
    gr = load_json(run / 'generator_receipt.json')
    badst = {k: v.get('status') for k, v in gr.get('stages', {}).items() if v.get('status') != 'OK'}
    if badst:
        refuse(f'{key}: generator receipt stages not OK: {badst}')
    gen_sha = sha(run / 'generator_receipt.json')
    pave_json_path = run / 'edge_faces' / f'{piece}_mesh.json'
    pj = load_json(pave_json_path)
    m = re.search(r'gen_v\d+[a-z]?', pj['producer']['path'])
    gen_variant = m.group(0)[4:] if m else 'unknown'
    frame = rs['frame']
    gates = gather_gates(gates_dir, params['accepted_exceptions'])

    derived_dir = out / 'derived'
    items, posts, sources, obj_used = [], [], [], set()

    def add(item_id, kind, obj, materials, location=None, bounds=None, tris=None, obj_sha=None, extra=None, source_obj=None):
        loc, ob, otris, _nv, has_vn, _vt, mats = read_obj(obj)
        if kind == 'post':
            loc = [0.0, 0.0, 0.0]   # post meshes have no header: origin at the top centre, the instance location is the actor location
        if loc is None:
            refuse(f'{Path(obj).name}: no actor-location header')
        if location is not None and max(abs(a - b) for a, b in zip(loc, location)) > 0.01:
            refuse(f'{Path(obj).name}: header location differs from the manifest by > 0.01 cm')
        if bounds is not None and max(abs(a - b) for a, b in zip(ob['min'] + ob['max'], bounds['min'] + bounds['max'])) > 0.01:
            refuse(f'{Path(obj).name}: OBJ bounds differ from the mesh JSON by > 0.01 cm')
        if tris is not None and tris != otris:
            refuse(f'{Path(obj).name}: triangle count {otris} != manifest {tris}')
        if obj_sha is not None and sha(obj) != obj_sha:
            refuse(f'{Path(obj).name}: SHA differs from its manifest')
        name = f'SM_Route_{CASE}_{item_id}'
        label = label_prefix + item_id
        it = dict(section=key, id=item_id, kind=kind, obj=pin(obj), asset_name=name, asset_path=f'{mesh_root}/{name}',
                  object_path=f'{mesh_root}/{name}.{name}', actor_location_ue_cm=loc, expected_bounds_ue_cm=ob, expected_triangles=otris,
                  materials=materials, label=label, normals='import' if has_vn else 'default', usemtl=mats)
        if kind != 'post':
            tags = [route_tag, f'yacs.section={section_id}', import_tag, f'yacs.piece={item_id}', f'yacs.kind={kind}',
                    f'yacs.generator.variant={gen_variant}', f'yacs.generator.sha256={gen_sha}', f'yacs.mesh.sha256={it["obj"]["sha256"]}']
            if kind == 'lip':
                tags.append(f'yacs.lip.entry={(extra or {}).get("entry")}')
            it['tags'] = tags
        it.update(extra or {})
        items.append(it)
        obj_used.add(C.norm(source_obj or obj))
        sources.append(pin(source_obj or obj))
        return it

    add('pavement', 'pavement', run / 'edge_faces' / f'{piece}.obj', dict(mode='all', map='asphalt'),
        pj['actor_location_ue_cm'], pj['expected_import_bounds_ue_cm'], pj['triangle_count'], extra=dict(mesh_json=pin(pave_json_path)))
    lj_path = run / 'edge_lines' / f'edge_lines_{tag}_mesh.json'
    lj = load_json(lj_path)
    add('edge_lines', 'edge_lines', run / 'edge_lines' / f'edge_lines_{tag}.obj', dict(mode='all', map='edge_lines'),
        lj['actor_location_ue_cm'], lj['expected_import_bounds_ue_cm'], lj['triangle_count'], extra=dict(mesh_json=pin(lj_path)))
    pm_path = run / 'parapet' / 'parapet_manifest.json'
    pm = load_json(pm_path)
    sources.append(pin(pm_path))
    if pm.get('built') != len(pm['parapets']) or pm.get('not_built'):
        refuse(f'{key}: parapet manifest built/not_built inconsistent')
    for p in pm['parapets']:
        add('parapet_' + p['id'], 'parapet', run / 'parapet' / p['obj'], dict(mode='by_slot_hint', map={'body': 'parapet_body', 'cap': 'parapet_cap'}),
            p['actor_location_ue_cm'], None, p['obj_triangles'], obj_sha=p['obj_sha256'],
            extra=dict(generator_material_hint=p.get('materials'), side=p.get('side'), s_part_m=p.get('s_part_m')))
    kd = run / 'kerb' / 'kerb_manifest.json'
    if kd.is_file():
        km = load_json(kd)
        sources.append(pin(kd))
        if km['frame']['E0_m'] != frame['E0_m'] or km['frame']['N0_m'] != frame['N0_m']:
            refuse(f'{key}: kerb frame differs from the section frame')
        if km.get('built') != len(km['kerbs']) or km.get('not_built'):
            refuse(f'{key}: kerb manifest built/not_built inconsistent')
        ke = run / 'earthworks' / 'kerb_earthworks.json'
        if ke.is_file():
            sources.append(pin(ke))
        for k in km['kerbs']:
            src = run / 'kerb' / Path(k['obj']).name
            if sha(src) != k['obj_sha256']:
                refuse(f'{src.name}: SHA differs from the kerb manifest')
            if not dry:
                derived_dir.mkdir(parents=True, exist_ok=True)
            dst = (derived_dir if not dry else Path(out_root) / '_dry' / key) / Path(k['obj']).name
            if dry:
                dst.parent.mkdir(parents=True, exist_ok=True)
            loc = convert_kerb_obj(src, dst, k['obj_sha256'], f'{k["id"]} ({section_id})')
            far = kerb_frame_sanity(loc, dst, pave_json_path)
            if far > 25.0:
                refuse(f'{src.name}: converted kerb vertices lie up to {far:.1f} m from the pavement mesh (frame conversion suspect)')
            _l, _b, ktris, _nv, _vn, vt, mats = read_obj(dst)
            if ktris != k['triangles'] or vt != 3 * ktris:
                refuse(f'{src.name}: converted triangles {ktris} / vt {vt} differ from the manifest {k["triangles"]}')
            add('kerb_' + k['id'], 'kerb', dst, dict(mode='by_slot_hint', map=dict(params['kerb_materials']['map'])), loc, None, k['triangles'],
                extra=dict(source_obj=pin(src), conversion='metres frame-relative -> cm local (convert_kerb_obj)', frame_max_dist_to_pavement_m=round(far, 2),
                           side=k['side'], s_part_m=k['s_part_m'], face_runs_s_part_m=k['face_runs_s_part_m'], status=k['status']),
                source_obj=src)
    ri_path = run / 'rail' / 'rail_instances.json'
    ri = load_json(ri_path)
    sources.append(pin(ri_path))
    for n, log in enumerate(ri['logs']):
        add(f'logs_run{n}', 'logs', run / 'rail' / log['obj'], dict(mode='all', map='timber'), log['actor_location_ue_cm'], None, log['triangles'])
    for vkey, variant in sorted(ri['variants'].items(), key=lambda kv: float(kv[0])):
        item_id = 'post_L%03d' % round(float(vkey) * 100)
        it = add(item_id, 'post', run / 'rail' / variant['mesh'], dict(mode='all', map='timber'), None, None, variant['triangles'],
                 extra=dict(length_m=variant['length_m'], instances=len(variant['instances'])))
        it['actor_location_ue_cm'] = [0.0, 0.0, 0.0]
        for inst in variant['instances']:
            if inst['rotation_deg'] != [0.0, 0.0, 0.0]:
                refuse('a post has a non-zero rotation; the import places yaw 0 only')
            posts.append(dict(section=key, id=inst['id'], item=item_id, location_ue_cm=inst['location_ue_cm'], scale=inst['scale'],
                              label=f'{it["label"]}_{inst["id"]}',
                              tags=[route_tag, import_tag, f'yacs.piece={item_id}', f'yacs.post={inst["id"]}:{item_id}']))
    lm_path = run / 'earthworks' / f'crest_lip_manifest_{tag}.json'
    lm = load_json(lm_path)
    sources.append(pin(lm_path))
    for e in lm['entries']:
        add('lip_' + e['entry'].replace('-', '_'), 'lip', run / 'earthworks' / e['obj'], dict(mode='all', map='lip'), e['actor_location_ue_cm'], None,
            e['triangles'], obj_sha=e['obj_sha256'], extra=dict(entry=e['entry'], material_slot=lm['params']['material_slot']))
    # every generator OBJ must be imported or be the (non-imported) surfaces mesh
    all_objs = {C.norm(p) for p in run.rglob('*.obj')}
    left = sorted(all_objs - obj_used)
    if [Path(p).parent.name for p in left] != ['surfaces'] * len(left):
        refuse(f'{key}: OBJ files neither imported nor in surfaces/: {left}')
    all_item_pins = {i['id']: i['obj'] for i in items}
    all_posts = list(posts)
    if sec.get('only_items'):
        keep = set(sec['only_items'])
        if not keep <= set(all_item_pins):
            refuse(f'{key}: only_items {sorted(keep - set(all_item_pins))} are not items of the run')
        items = [i for i in items if i['id'] in keep]
        posts = [p for p in posts if p['item'] in keep]
    ids = [i['id'] for i in items]
    if len(set(ids)) != len(ids):
        refuse(f'{key}: duplicate item ids')
    labels = [i['label'] for i in items if i['kind'] != 'post'] + [p['label'] for p in posts]
    if len(set(labels)) != len(labels):
        refuse(f'{key}: duplicate actor labels')

    # ---- earthworks ----
    sp_path = run / 'earthworks' / f'spec_{tag}.json'
    src = load_json(sp_path)
    if src.get('case') != case:
        refuse(f'{key}: earthworks spec case {src.get("case")} != {case}')
    spec = {k: v for k, v in src.items() if k not in ('section_notes', 'provenance')}
    spec['texture_package_root'] = tex_root
    spec['adopt_existing'] = bool(params['earthworks']['adopt_existing'])
    spec['allow_full_update'] = False
    spec['provenance'] = (f'batch G1 import (create-only): generator spec {sp_path.name} sha256 {sha(sp_path)[:16]} without section_notes; '
                          f'adopt_existing={str(spec["adopt_existing"]).lower()}; textures under {tex_root}')
    if len(spec['patches']) != 2:
        refuse(f'{key}: expected 2 patches in the earthworks spec')
    base = 1004 + 2 * ordinal
    want_pri = [float(base), float(base + 1)]
    got_pri = [float(p['priority']) for p in spec['patches']]
    if got_pri != want_pri or float(ew.get('priority_base', base)) != float(base):
        refuse(f'{key}: priorities {got_pri} (priority_base {ew.get("priority_base")}) != {want_pri} for ordinal {ordinal}')
    if not re.fullmatch(r'ma2141_[a-z0-9_]*', case) or len(case) > 48:
        refuse(f'{key}: case id {case} not accepted by the toolset')
    modes = [p['blend_mode'] for p in spec['patches']]
    if modes != ['Max', 'Min']:
        refuse(f'{key}: patch blend modes {modes} != [Max, Min]')
    for patch in spec['patches']:
        if not (patch['width'] <= 4096 and patch['height'] <= 4096 and patch['width'] * patch['height'] <= 4194304):
            refuse(f'{key}: patch {patch["name"]} exceeds the toolset texel limits')
        for k2 in ('height_file', 'alpha_file'):
            f = Path(patch[k2]['path'])
            if not f.is_file() or sha(f) != patch[k2]['sha256']:
                refuse(f'{key}: earthworks raster {f.name} differs from the spec')
            if f.parent.resolve() != (run / 'earthworks').resolve():
                # G1c: the P5-06 run_v2 spec names the rasters in execute_section_v1/outputs/P5-06/candidate_v2b/run/earthworks (the runner output the run folder was copied from);
                # accepted only when the SHA-256 equals the spec pin AND the identically named file in the run folder has the same SHA-256
                twin = run / 'earthworks' / f.name
                if not twin.is_file() or sha(twin) != patch[k2]['sha256']:
                    refuse(f'{key}: earthworks raster {f} is not under the generator run and has no identical twin there')
            if f.stat().st_size != 4 * patch['width'] * patch['height']:
                refuse(f'{key}: raster {f.name} size != 4*W*H')
    spec_text = C.dump_text(spec, 1, True).replace('\r\n', '\n')
    if len(spec_text) > 65536:
        refuse(f'{key}: spec exceeds the toolset limit')
    spec_bytes = spec_text.encode('utf-8')
    spec_sha = sha_bytes(spec_bytes)
    textures = [f'{tex_root}/T_RoadEarthworks_{p["name"]}_{ch}_{spec_sha[:8]}' for p in spec['patches'] for ch in ('H', 'A')]
    reads = {}
    for f in sorted((run / 'earthworks').glob('readback_*.json')):
        n = f.stem[len('readback_'):]
        d = load_json(f)
        reads[n] = dict(pin(f), reference=d.get('reference'), points=len(d['points']), tolerance_cm=d['tolerance_cm'])
    if 'edges10' not in reads:
        refuse(f'{key}: no readback_edges10.json')
    ref_sets = rs.get('readback_reference', {})
    exp_pre_sets = set(ref_sets.get('sets', []))
    got_pre_sets = {n for n, v in reads.items() if v['reference'] == 'pre_patch_landscape'}
    if exp_pre_sets != got_pre_sets:
        refuse(f'{key}: pre_patch sets {sorted(got_pre_sets)} != resolved_spec readback_reference {sorted(exp_pre_sets)}')
    trace = dict(expected_z=pin(run / 'traces' / 'expected_z.json'), trace_samples=pin(run / 'traces' / 'trace_samples.json'))
    prediction = pin(run / 'earthworks' / 'prediction.json')

    n_mesh_actors = sum(1 for i in items if i['kind'] != 'post')
    expected = dict(mesh_assets=len(items), mesh_actors=n_mesh_actors, posts=len(posts), new_actors=n_mesh_actors + len(posts),
                    kinds={k: sum(1 for i in items if i['kind'] == k) for k in sorted({i['kind'] for i in items})})
    desc = dict(
        key=key, ordinal=ordinal, case=case, tag=tag, piece=piece, section_id=section_id, case_up=CASE, run_version=ver, generator_variant=gen_variant,
        generator_run=str(run), generator_receipt=pin(run / 'generator_receipt.json'), resolved_spec=pin(run / 'resolved_spec.json'),
        route_tag=route_tag, import_tag=import_tag, label_prefix=label_prefix, actor_folder=actor_folder,
        mesh_root=mesh_root, texture_root=tex_root, content_folder=str(new_folder), mesh_folder=mesh_folder,
        depends_on_case=list(sec.get('depends_on_case', [])), probe_item=sec.get('probe_item'),
        earthworks=dict(spec_source=pin(sp_path), spec_text=spec_text, spec_sha256=spec_sha, spec_sha8=spec_sha[:8], spec_bytes=len(spec_bytes),
                        priorities=want_pri, patches=[dict(name=p['name'], priority=p['priority'], blend_mode=p['blend_mode'],
                                                          width=p['width'], height=p['height'], texel_cm=p['texel_cm'], center_cm=p['center_cm']) for p in spec['patches']],
                        expected_texture_packages=textures, prediction=prediction,
                        existing_patches_spec=pin(Path(ew['existing_patches_spec']['path'])) if ew.get('existing_patches_spec') else None,
                        neighbour_meshes=ew.get('neighbour_meshes'), adopt_existing=spec['adopt_existing']),
        reads=reads, readback_reference=ref_sets, traces=trace, gates=gates, items=items, posts=posts, sources=sources, expected_counts=expected,
        all_item_pins=all_item_pins, all_posts=all_posts, frame=frame, neighbours={k: (v and v.get('piece')) for k, v in rs.get('neighbours', {}).items()})
    if not dry:
        out.mkdir(parents=True, exist_ok=True)
        write_bytes_lf(out / 'earthworks_spec_import_v1.json', spec_text)
        if sha(out / 'earthworks_spec_import_v1.json') != spec_sha:
            refuse('spec file bytes differ from the hashed text')
        desc['earthworks']['spec_file'] = pin(out / 'earthworks_spec_import_v1.json')
        write_json(out / 'gates_summary.json', gates)
        write_json(out / 'section_request_v1.json', {k: v for k, v in desc.items() if k != 'posts'} | {'posts_count': len(posts)})
        write_json(out / 'posts_v1.json', posts)
    return desc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--section', required=True, help='P3-02 | P5-08 | P5-07 (key in the params file)')
    ap.add_argument('--ordinal', type=int, default=None)
    ap.add_argument('--out', required=True)
    ap.add_argument('--params', default=str(Path(__file__).resolve().parent / 'g1_params.json'))
    ap.add_argument('--dry', action='store_true', help='derive and print, write nothing but the converted kerb copies under <out>/_dry')
    a = ap.parse_args()
    params = load_json(a.params)
    sec = next((s for s in params['sections'] if s['key'] == a.section), None)
    if sec is None:
        print('REFUSING: unknown section ' + a.section)
        sys.exit(1)
    try:
        d = build_section(params, sec, a.out, a.ordinal, a.dry)
    except Refusal as e:
        print('REFUSING: ' + str(e))
        sys.exit(1)
    print(C.dump_text(dict(section=d['key'], case=d['case'], items=d['expected_counts'], earthworks_priorities=d['earthworks']['priorities'],
                           spec_sha8=d['earthworks']['spec_sha8'], textures=d['earthworks']['expected_texture_packages'], gates=d['gates']['summary'])))


if __name__ == '__main__':
    main()
