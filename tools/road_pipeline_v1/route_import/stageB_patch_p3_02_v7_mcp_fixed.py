"""FIXED COPY (see DIFF_stageB_patch_v1_to_fixed.txt) of stageB_patch_p3_02_v7_mcp.py.
Stage B of the P3-02 run_v7 PATCH import: authoring MCP session. The script NEVER saves (the save is the proven import_v1/save_import_v1.py, started after the gates).

  YACS_MCP_RAW=<run>/mcp_raw MSYS_NO_PATHCONV=1 python -I -B stageB_patch_p3_02_v7_mcp_fixed.py <session_dir> <run_dir> <pre|patch|inventory>

Derived from stageB_batch_g1_mcp_fixed3.py (same must()/returnValue handling, configure_mesh, spawn, find/props helpers are IMPORTED from it unchanged) with these differences:
  D1 steps: pre | patch | inventory (no probe/scene/earthworks/final_reads/traces: nothing but the three logs and one post changes).
  D2 patch removes each OLD log actor (remove_from_scene, proven in build_scene_mcp_r4 step_remove) and respawns it with the NEW mesh, same label, same transform (the
     LIVE-read values of the old actor), same folder, same tags (3 provenance tags of the replaced mesh updated, see the prepare script), same override materials (the old
     list is read and must equal the timber MI; the new list is read back and must equal the old one), same collision profile / enabled state / mobility / cast shadow.
  D3 P001 post: set_actor_transform with the new location only (rotation and scale untouched); everything else about the actor is read before and after and must be equal.
  D4 the whole P3-02 folder (155 actors) is read back after the patch: every label present exactly once, every transform equal to the expected table (tolerance 0.001 cm /
     1e-6), only the 3 refs changed, total actor count and all tag counts unchanged, the 12 earthworks patch rows identical to the pre rows.
  D5 any mismatch => SystemExit; the caller closes the editor WITHOUT saving.
NOT RUN against UE at the time of writing (tested against mock_patch_p3_02_v7.py).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stageB_batch_g1_mcp_fixed3 as B  # noqa: E402
from stageB_batch_g1_mcp_fixed3 import SM, OB, AC, SC, AT, lower_keys, must, must_true, ref_of, sha, unwrap, coll_enabled, full  # noqa: E402

LOC_TOL = 0.001
SCALE_TOL = 1e-6
ROT_TOL = 1e-4
BODY = ('CollisionTraceFlag', 'bDoubleSidedGeometry')


def angle_diff(a, b):
    return abs((float(a) - float(b) + 180.0) % 360.0 - 180.0)


class Patch(B.Batch):
    def __init__(self, session, run, call_fn=None, sleep=time.sleep, argv=()):
        self.S, self.RUN = str(session), Path(run)
        self.call = call_fn or B.call
        self.sleep = sleep
        self.argv = list(argv)
        self.REQ = R = json.loads((self.RUN / 'import_request_v1.json').read_text(encoding='utf-8'))
        self.TS, self.LAND = R['toolset'], {'refPath': R['landscape_ref']}
        self.TOL = R['tolerances']
        self.SEC = R['sections'][0]
        self.ITEMS = {i['id']: i for i in R['items']}
        self.E = R['expected_scene']

    # ------------------------------------------------------------ helpers
    def latest(self, name):
        """stageB_<name>.json or the highest numbered stageB_<name>_N.json (a read-only step may be repeated; nothing is ever overwritten)."""
        n, best = 1, None
        while True:
            p = self.path(name if n == 1 else f'{name}_{n}')
            if not p.exists():
                return best, n
            best, n = p, n + 1

    def load(self, name, want=None):
        p, _n = self.latest(name)
        if p is None:
            raise SystemExit(f'stageB_{name}.json missing (run the earlier step first)')
        d = json.loads(p.read_text(encoding='utf-8'))
        if want and d.get('status') != want:
            raise SystemExit(f'{p.name} status {d.get("status")!r}, want {want!r}')
        return d

    def write_new(self, name, doc):
        _p, n = self.latest(name)
        self.write(name if n == 1 else f'{name}_{n}', doc)

    def folder_actors(self):
        refs = must(self.c(SC, 'get_actors_in_folder', {'folder_path': self.SEC['actor_folder'], 'recursive': False}), 'actors in folder') or []
        return sorted(ref_of(a) for a in refs)

    def actor_state(self, ref, deep=True):
        """label, tags, transform, (props of the static mesh component)."""
        a = {'refPath': ref}
        st = {'ref': ref, 'label': must(self.c(AC, 'get_label', {'actor': a}), 'label ' + ref)}
        x = must(self.c(AC, 'get_actor_transform', {'actor': a}), 'xform ' + st['label'])
        st['location'] = [float(x['location'][k]) for k in 'xyz']
        st['scale'] = [float(x['scale'][k]) for k in 'xyz']
        st['rotation'] = [float(x['rotation'][k]) for k in ('pitch', 'yaw', 'roll')]
        if deep:
            st['tags'] = sorted(str(t) for t in must(self.c(AC, 'get_tags', {'actor': a}), 'tags ' + st['label']))
            p = self.props(ref + '.StaticMeshComponent0', ['StaticMesh', 'OverrideMaterials', 'BodyInstance', 'Mobility', 'CastShadow'], 'props ' + st['label'])
            lp = lower_keys(p)
            st['mesh'] = ref_of(lp.get('staticmesh'))
            st['overrides'] = [ref_of(o) for o in (lp.get('overridematerials') or [])]
            bi = lower_keys(lp.get('bodyinstance'))
            st['collision_enabled'] = coll_enabled(lp.get('bodyinstance'))
            st['collision_profile'] = bi.get('collisionprofilename')
            st['mobility'] = lp.get('mobility')
            st['cast_shadow'] = lp.get('castshadow')
        return st

    def mesh_body(self, asset_path, asset_name):
        body = {'refPath': f'{asset_path}.{asset_name}:BodySetup_0'}
        return {p: must(self.c(OB, 'get_properties', {'instance': body, 'properties': [p]}), p) for p in BODY}

    def xform_diff(self, st, loc, scale, rot=(0.0, 0.0, 0.0)):
        dl = max(abs(a - b) for a, b in zip(st['location'], loc))
        ds = max(abs(a - b) for a, b in zip(st['scale'], scale))
        dr = max(angle_diff(a, b) for a, b in zip(st['rotation'], rot))
        return dict(dloc_cm=dl, dscale=ds, drot_deg=dr, ok=dl <= LOC_TOL and ds <= SCALE_TOL and dr <= ROT_TOL)

    def census(self):
        E = self.E
        c = {'all': len(self.all_actor_refs()), 'pilot': len(self.find_by_tag(E['pilot_route_tag'])), 'import': len(self.find_by_tag(E['import_tag'])),
             'sections': {t: len(self.find_by_tag(t)) for t in E['section_route_tags']}, 'look': self.look_counts()}
        bad = []
        if c['pilot'] != E['pilot_route_tagged']:
            bad.append(f'pilot {c["pilot"]}')
        if c['import'] != E['import_tagged']:
            bad.append(f'import tag {c["import"]}')
        if c['sections'] != E['section_route_tags']:
            bad.append(f'section tags {c["sections"]}')
        if c['look'] != E['look_census']:
            bad.append(f'look {c["look"]}')
        if c['all'] != E['all_actors_before']:
            bad.append(f'all actors {c["all"]}')
        c['problems'] = bad
        return c

    def patch_rows(self):
        _insp, rows = self.inspect_rows()
        return rows

    def check_rows(self, rows, ref_rows=None):
        E = self.E
        bad = []
        if len(rows) != E['patch_actor_rows'] or sorted(r['priority'] for r in rows) != E['patch_priorities']:
            bad.append(f'patch rows {len(rows)} priorities {sorted(r["priority"] for r in rows)}')
        if ref_rows is not None and rows != ref_rows:
            bad.append('patch rows differ from the pre rows')
        return bad

    # ------------------------------------------------------------ steps
    def step_pre(self):
        R, E = self.REQ, self.E
        self.map_guard()
        e = {'step': 'pre', 'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'map_sha256_disk': R['map']['sha256']}
        lvl = must(self.c(SC, 'get_current_level', {}), 'current level')
        e['current_level'] = lvl
        if R['map']['package'] not in json.dumps(lvl):
            raise SystemExit(f'current level is not the consumer map: {lvl}')
        e['map_dirty_before'] = must(self.c(AT, 'is_dirty', {'asset_path': R['map']['package']}), 'map dirty')
        problems = []
        if e['map_dirty_before'] is not False:
            problems.append('map package is already dirty before authoring')
        e['census'] = self.census()
        problems += e['census']['problems']
        e['all_actor_refs'] = self.all_actor_refs()
        e['t04_actor_refs'] = sorted({ref_of(a) for a in self.c_find_label(E['t04_label_substring'])})
        e['patch_rows'] = self.patch_rows()
        problems += self.check_rows(e['patch_rows'])
        # new packages (stage A) and old v6f packages
        e['new_meshes'], e['old_meshes'] = {}, {}
        for iid, item in self.ITEMS.items():
            t = self.c(SM, 'get_triangle_count', {'mesh': {'refPath': item['object_path']}})
            d = must(self.c(AT, 'is_dirty', {'asset_path': item['asset_path']}), 'dirty ' + iid)
            e['new_meshes'][iid] = {'triangles': unwrap(t[1]) if t[0] else None, 'expected': item['expected_triangles'], 'dirty': d}
            if not t[0] or unwrap(t[1]) != item['expected_triangles'] or d is not False:
                problems.append(f'new mesh {iid}: {e["new_meshes"][iid]}')
            ot = self.c(SM, 'get_triangle_count', {'mesh': {'refPath': item['old_object_path']}})
            e['old_meshes'][iid] = {'triangles': unwrap(ot[1]) if ot[0] else None, 'expected': item['old_triangles'], 'body': self.mesh_body(item['old_asset_path'], item['asset_name'])}
            if not ot[0] or unwrap(ot[1]) != item['old_triangles']:
                problems.append(f'old mesh {iid}: {e["old_meshes"][iid]}')
            if BODY[0] not in json.dumps(e['old_meshes'][iid]['body']) or R['collision']['logs']['trace_flag'] not in json.dumps(e['old_meshes'][iid]['body']):
                problems.append(f'old mesh {iid} body setup differs from the policy: {e["old_meshes"][iid]["body"]}')
        # the 155 actors of the folder
        refs = self.folder_actors()
        e['folder_actor_count'] = len(refs)
        states = {}
        for ref in refs:
            st = self.actor_state(ref, deep=False)
            states[st['label']] = st
        if len(states) != len(refs):
            problems.append('duplicate labels in the folder')
        exp_t = R['expected_transforms']
        e['folder_label_set_ok'] = sorted(states) == sorted(exp_t)
        if not e['folder_label_set_ok']:
            problems.append(f'folder labels differ from the expected 155: missing {sorted(set(exp_t) - set(states))[:5]} extra {sorted(set(states) - set(exp_t))[:5]}')
        # the transforms BEFORE the patch must equal the batch values (P001 old z), so the post-patch comparison is meaningful
        pc = R['post_change']
        e['pre_transform_mismatches'] = []
        for lab, st in states.items():
            if lab not in exp_t:
                continue
            loc = list(exp_t[lab]['location'])
            if lab == pc['label']:
                loc = list(pc['old_location_ue_cm'])
            d = self.xform_diff(st, loc, exp_t[lab]['scale'])
            if not d['ok']:
                e['pre_transform_mismatches'].append(dict(label=lab, **d))
        if e['pre_transform_mismatches']:
            problems.append(f'{len(e["pre_transform_mismatches"])} actors differ from the batch transforms before the patch')
        # old log actors, deep
        e['old_actors'] = {}
        mats = [full(R['materials']['timber']['object_path'])]
        pol = R['collision']['logs']
        for iid, item in self.ITEMS.items():
            ref = states[item['label']]['ref'] if item['label'] in states else None
            if ref is None:
                problems.append(f'old log actor {item["label"]} not found')
                continue
            st = self.actor_state(ref)
            e['old_actors'][iid] = st
            ok = (st['mesh'] == item['old_object_path'] and st['tags'] == sorted(item['old_tags']) and st['overrides'] == mats and st['collision_profile'] == pol['profile']
                  and st['collision_enabled'] == pol['enabled'] and str(st['mobility']).endswith('Static') and self.xform_diff(st, item['actor_location_ue_cm'], [1.0, 1.0, 1.0])['ok'])
            if not ok:
                problems.append(f'old log actor {iid} differs from the batch record: {json.dumps(st, default=str)[:600]}')
        p001 = states.get(pc['label'])
        if p001:
            e['old_post'] = self.actor_state(p001['ref'])
            if sorted(pc['tags']) != [t for t in e['old_post']['tags'] if t in pc['tags']] or e['old_post']['overrides'] != mats:
                problems.append('P001 tags / overrides differ from the batch record')
        else:
            problems.append('P001 actor not found')
        e['problems'] = problems
        e['status'] = 'PRE_FAILED' if problems else 'PRE_OK'
        self.write_new('pre', e)
        if problems:
            raise SystemExit('pre failed: ' + '; '.join(problems[:6]))
        print('PRE_OK actors', e['census']['all'], 'folder', e['folder_actor_count'], 'logs', sorted(e['old_actors']), 'P001 z', e['old_post']['location'][2], 'patch rows', len(e['patch_rows']))

    def step_patch(self):
        pre = self.load('pre', 'PRE_OK')
        self.once('patch')
        self.map_guard()
        R = self.REQ
        pol = R['collision']['logs']
        pc = R['post_change']
        rec = {'step': 'patch', 'status': 'PATCH_INCOMPLETE', 'logs': {}, 'post': {}}
        self.write('patch', rec)
        cfg = {iid: self.configure_mesh(item) for iid, item in self.ITEMS.items()}      # raises BEFORE any actor changes (mesh mismatch / unexpected slot names)
        rec['configure'] = {iid: info for iid, (_p, info) in cfg.items()}
        self.write('patch', rec)
        for iid, item in self.ITEMS.items():
            old = pre['old_actors'][iid]
            if rec['configure'][iid]['slots'] != ['timberLogMat']:
                raise SystemExit(f'{iid}: unexpected slot names {rec["configure"][iid]["slots"]}')
            must_true(self.c(SC, 'remove_from_scene', {'actor': {'refPath': old['ref']}}), 'remove ' + old['ref'])
            row = {'removed': old['ref'], 'old': old}
            rec['logs'][iid] = row
            self.write('patch', rec)
            pol_i, info = cfg[iid]
            new = self.spawn(item, pol_i, info, old['location'], old['scale'], old['label'], item['tags'], self.SEC['actor_folder'], True)
            row['new'] = new
            st = self.actor_state(new['actor'])
            row['new_state'] = st
            row['xform_vs_old'] = self.xform_diff(st, old['location'], old['scale'], old['rotation'])
            row['tags_ok'] = st['tags'] == sorted(item['tags'])
            row['overrides_equal_old'] = st['overrides'] == old['overrides']
            row['mesh_ok'] = st['mesh'] == item['object_path']
            row['coll_equal_old'] = (st['collision_profile'], st['collision_enabled'], st['mobility'], st['cast_shadow']) == (old['collision_profile'], old['collision_enabled'], old['mobility'], old['cast_shadow'])
            row['body_setup'] = self.mesh_body(item['asset_path'], item['asset_name'])
            row['body_ok'] = pol['trace_flag'] in json.dumps(row['body_setup'])
            row['ok'] = bool(row['xform_vs_old']['ok'] and row['tags_ok'] and row['overrides_equal_old'] and row['mesh_ok'] and row['coll_equal_old'] and row['body_ok'])
            self.write('patch', rec)
            if not row['ok']:
                raise SystemExit(f'{iid}: respawn readback mismatch: {json.dumps({k: v for k, v in row.items() if k not in ("old", "new", "new_state")}, default=str)[:900]}')
            print('patch', iid, 'dloc', row['xform_vs_old']['dloc_cm'], 'mesh', st['mesh'].rsplit('/', 1)[-1])
        # --- P001
        ps = pre['old_post']
        new_loc = pc['new_location_ue_cm']
        # FIX (run_p3_02_v7_v1 live failure): set_actor_transform with a location only RESET the scale to 1.0 (P001 read back 1.0 instead of 1.0093). Location, scale and
        # rotation are now passed explicitly (scale / rotation = the values read before the move).
        xf = {'location': dict(zip('xyz', new_loc)), 'scale': dict(zip('xyz', ps['scale'])), 'rotation': dict(zip(('pitch', 'yaw', 'roll'), ps['rotation']))}
        must_true(self.c(AC, 'set_actor_transform', {'actor': {'refPath': ps['ref']}, 'xform': xf, 'worldspace': True}), 'move P001')
        st = self.actor_state(ps['ref'])
        prow = {'ref': ps['ref'], 'old': ps, 'new_state': st, 'xform_vs_new': self.xform_diff(st, new_loc, ps['scale'], ps['rotation'])}
        for k in ('label', 'tags', 'mesh', 'overrides', 'collision_enabled', 'collision_profile', 'mobility', 'cast_shadow'):
            prow[k + '_equal'] = st[k] == ps[k]
        prow['dz_cm'] = st['location'][2] - ps['location'][2]
        prow['dxy_cm'] = max(abs(st['location'][0] - ps['location'][0]), abs(st['location'][1] - ps['location'][1]))
        prow['ok'] = bool(prow['xform_vs_new']['ok'] and all(v for k, v in prow.items() if k.endswith('_equal')) and prow['dxy_cm'] <= LOC_TOL
                          and abs(prow['dz_cm'] - pc['dz_cm']) <= 0.01)
        rec['post'] = prow
        self.write('patch', rec)
        if not prow['ok']:
            raise SystemExit('P001 readback mismatch: ' + json.dumps({k: v for k, v in prow.items() if k not in ('old', 'new_state')}, default=str)[:900])
        print('patch P001 dz_cm', round(prow['dz_cm'], 4))
        # --- everything else
        rec['verify'] = self.verify_scene(pre, rec)
        rec['status'] = 'PATCH_OK' if not rec['verify']['problems'] else 'PATCH_FAILED'
        self.write('patch', rec)
        if rec['verify']['problems']:
            raise SystemExit('patch verification failed: ' + '; '.join(rec['verify']['problems'][:6]))
        print('PATCH_OK actors', rec['verify']['census']['all'], 'folder', rec['verify']['folder_actor_count'], 'transform mismatches 0, changed refs 3 (+P001 moved)')

    def verify_scene(self, pre, rec):
        """Full readback after the patch (also reused by the post-save check with the refs recorded in the patch record)."""
        R = self.REQ
        v = {'problems': []}
        v['census'] = self.census()
        v['problems'] += v['census']['problems']
        refs = self.folder_actors()
        v['folder_actor_count'] = len(refs)
        old_log_refs = {r['removed'] for r in rec['logs'].values()}
        new_log_refs = {r['new']['actor'] for r in rec['logs'].values()}
        allrefs = set(self.all_actor_refs())
        v['lost'] = sorted(set(pre['all_actor_refs']) - allrefs)
        v['added'] = sorted(allrefs - set(pre['all_actor_refs']))
        if set(v['lost']) != old_log_refs or set(v['added']) != new_log_refs:
            v['problems'].append(f'actor identity: lost {len(v["lost"])} (want {len(old_log_refs)}), added {len(v["added"])} (want {len(new_log_refs)})')
        exp_t = R['expected_transforms']
        states = {}
        for ref in refs:
            st = self.actor_state(ref, deep=False)
            states[st['label']] = st
        if len(states) != len(refs) or sorted(states) != sorted(exp_t):
            v['problems'].append('folder label set differs from the expected 155')
        v['transform_mismatches'] = []
        for lab, want in exp_t.items():
            st = states.get(lab)
            if st is None:
                continue
            d = self.xform_diff(st, want['location'], want['scale'])
            if not d['ok']:
                v['transform_mismatches'].append(dict(label=lab, **d))
        if v['transform_mismatches']:
            v['problems'].append(f'{len(v["transform_mismatches"])} actors differ from the expected transforms')
        v['t04_unchanged'] = sorted({ref_of(a) for a in self.c_find_label(self.E['t04_label_substring'])}) == pre['t04_actor_refs']
        if not v['t04_unchanged']:
            v['problems'].append('T04 Corbata actor set changed')
        rows = self.patch_rows()
        v['patch_rows_equal_pre'] = rows == pre['patch_rows']
        v['problems'] += self.check_rows(rows, pre['patch_rows'])
        v['untouched_actor_refs'] = len(set(pre['all_actor_refs']) & allrefs)
        return v

    def step_inventory(self):
        pat = self.load('patch', 'PATCH_OK')
        pre = self.load('pre', 'PRE_OK')
        R = self.REQ
        doc = {'step': 'inventory', 'status': 'INVENTORY_INCOMPLETE'}
        problems = []
        doc['verify'] = self.verify_scene(pre, pat)
        problems += doc['verify']['problems']
        pkgs = [i['asset_path'] for i in self.ITEMS.values()]
        doc['dirty'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in [R['map']['package']] + pkgs}
        doc['known_clean'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in R['known_clean_packages']}
        doc['not_clean'] = sorted(p for p, d in doc['known_clean'].items() if d)
        doc['save_list'] = sorted(p for p, d in doc['dirty'].items() if d)
        doc['save_list_equals_expected'] = doc['save_list'] == R['expected_save_list']
        doc['expected_save_list'] = R['expected_save_list']
        if doc['not_clean'] or not doc['save_list_equals_expected']:
            problems.append(f'dirty list: not clean {doc["not_clean"][:3]}, save list equals expected {doc["save_list_equals_expected"]} ({doc["save_list"]})')
        doc['problems'] = problems
        doc['status'] = 'INVENTORY_OK' if not problems else 'INVENTORY_FAILED'
        self.write('inventory', doc)
        if problems:
            raise SystemExit('inventory mismatch: ' + '; '.join(problems[:6]))
        print('INVENTORY_OK save_list', len(doc['save_list']), 'known clean checked', len(doc['known_clean']))


STEPS = ('pre', 'patch', 'inventory')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 3 or argv[2] not in STEPS:
        raise SystemExit('usage: stageB_patch_p3_02_v7_mcp_fixed.py <session_dir> <run_dir> <' + '|'.join(STEPS) + '>')
    getattr(Patch(argv[0], argv[1], argv=argv), 'step_' + argv[2])()


if __name__ == '__main__':
    main()
