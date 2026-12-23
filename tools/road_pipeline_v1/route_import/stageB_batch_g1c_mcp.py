"""Stage B of the batch G1c import (P5-06 NEW + P5-07 v3d REPLACE): authoring MCP session. The script NEVER saves and NEVER calls RemoveConformPatch.
The save is the proven import_v1/save_import_v1.py (explicit list = stageB_inventory.json save_list, ONE save_assets call), started after the gates.

  YACS_MCP_RAW=<run>/mcp_raw MSYS_NO_PATHCONV=1 python -I -B stageB_batch_g1c_mcp.py <session_dir> <run_dir> <step> [--confirm-probe] [--resume-after-apply <case>] [--seams-only]

Subclass of stageB_batch_g1_mcp_fixed3.Batch (helpers, configure_mesh, spawn, trace_z, trace_seams are inherited UNCHANGED). Steps and documented differences:
  pre          waits until the actor count is stable at 1112 (the editor loads actors lazily), map pin / not dirty, census (395 pilot, 155/140/94 section tags, 389 G1 import tag, look
               0/121/119, 0 actors with a G1c tag), the OLD P5-07 pavement actor (identified by its yacs.mesh.sha256 tag, deep state), the new assets, the 12 patch rows
  probe        ONE actor per section: P5-07 = the REPLACEMENT of the pavement actor (old actor removed with remove_from_scene, new actor spawned with the old label / folder / transform /
               tags + provenance updates, overrides and collision equal to the old actor), P5-06 = edge_lines (the new ribbon). STOPS.
  scene        (--confirm-probe) the other P5-06 meshes and the post actors; census after
  earthworks   P5-07 case REPLACED first (adopt_existing, replaced_actors must be 2, old spec sha before, new spec sha after), then P5-06 (new, replaced_actors 0); merge wait; reads;
               InspectEarthworks rows; the pre_patch sets of the replaced case use pre_patch_baseline_v1.json (the live pre-apply state holds the OLD patch)
  final_reads  every read set again (gate-reference compare, as the accepted fixed3 design) + the 2120 seam vertices (class rules of fixed3; where the class needs a pre-patch baseline
               and the vertex was touched by the OLD P5-07 patch the vertex is RECORDED, not judged: baseline_valid false, counted in the output)
  traces       centreline traces of both sections (expected_z of run_v2 / run_v3d) + seam planes 2120 and 2640 (fixed3 trace_seams unchanged)
  ribbon       the new P5-06 ribbon: mesh body setup trace flag read back, one trace on the ribbon top must read the PAVEMENT (the ribbon does not block); recorded actor collision state
  inventory    census, identity (lost = the old pavement actor + the old P5-07 patch actors that were replaced), dirty list = map + new packages only
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stageB_batch_g1_mcp_fixed3 as B  # noqa: E402
import stageB_patch_p3_02_v7_mcp_fixed as PM  # noqa: E402
from stageB_batch_g1_mcp_fixed3 import SM, OB, AC, SC, AT, BLEND_ENUM, C_sha, lower_keys, must, must_true, ref_of, sha, unwrap, full  # noqa: E402
import os


class G1c(B.Batch):
    # borrowed unchanged from the proven P3-02 v7 patch script (they use only self.c / self.props / the module constants)
    actor_state = PM.Patch.actor_state
    mesh_body = PM.Patch.mesh_body
    xform_diff = PM.Patch.xform_diff

    def __init__(self, session, run, call_fn=None, sleep=time.sleep, argv=()):
        super().__init__(session, run, call_fn=call_fn, sleep=sleep, argv=argv)
        self.E = self.REQ['expected_scene']
        self.NEW = self.SEC['P5-06']
        self.REP = self.SEC['P5-07']
        self.REPITEM = self.ITEMS[('P5-07', 'pavement')]

    # ------------------------------------------------------------ helpers
    def old_actor_refs(self):
        return sorted(ref_of(a) for a in self.find_by_tag('yacs.mesh.sha256=' + self.REPITEM['old_obj']['sha256']))

    def census(self, expect_new_actors):
        E, R = self.E, self.REQ
        c = {'all': len(self.all_actor_refs()), 'pilot': len(self.find_by_tag(E['pilot_route_tag'])), 'g1_import': len(self.find_by_tag(E['g1_import_tag'])),
             'g1c_import': len(self.find_by_tag(R['import_tag'])), 'section_tags': {t: len(self.find_by_tag(t)) for t in E['section_route_tags_before']},
             'p5_06_route': len(self.find_by_tag(self.NEW['route_tag'])), 'look': self.look_counts()}
        bad = []
        if c['pilot'] != E['pilot_route_tagged']:
            bad.append(f'pilot {c["pilot"]}')
        if c['g1_import'] != E['g1_import_tagged']:
            bad.append(f'G1 import tag {c["g1_import"]}')
        if c['section_tags'] != E['section_route_tags_before']:
            bad.append(f'section tags {c["section_tags"]}')
        if c['look'] != E['look_census']:
            bad.append(f'look {c["look"]}')
        if c['all'] != E['all_actors_before'] + expect_new_actors:
            bad.append(f'all actors {c["all"]} != {E["all_actors_before"] + expect_new_actors}')
        if c['g1c_import'] != expect_new_actors or c['p5_06_route'] != expect_new_actors:
            bad.append(f'G1c tags: import {c["g1c_import"]}, p5_06 route {c["p5_06_route"]} (want {expect_new_actors})')
        c['problems'] = bad
        return c

    def rows_ok_before(self, rows):
        E = self.E
        bad = []
        if len(rows) != E['patch_actor_rows_before'] or sorted(r['priority'] for r in rows) != E['patch_priorities_before']:
            bad.append(f'patch rows {len(rows)} priorities {sorted(r["priority"] for r in rows)}')
        mine = self.case_rows(rows, self.REP['case'])
        old_sha = self.old_spec_sha()
        if len(mine) != 2 or sorted(r['priority'] for r in mine) != [1010.0, 1011.0] or any(r['spec_sha256'] != old_sha for r in mine):
            bad.append(f'P5-07 case rows: {[(r["priority"], r["spec_sha256"][:8]) for r in mine]} (want 1010/1011 and the saved spec sha {old_sha[:8]})')
        if self.case_rows(rows, self.NEW['case']):
            bad.append('the P5-06 case already has patch actors')
        return bad

    def old_spec_sha(self):
        g1 = json.loads(Path(self.REQ['g1_request']['path']).read_text(encoding='utf-8'))
        s = next(x for x in g1['sections'] if x['key'] == 'P5-07')
        return s['earthworks']['spec_sha256']

    def in_folder(self, folder, ref):
        refs = must(self.c(SC, 'get_actors_in_folder', {'folder_path': folder, 'recursive': False}), 'actors in folder') or []
        return ref in {ref_of(a) for a in refs}

    def wait_actors(self, want, polls=20, gap=15):
        seen = []
        for _ in range(polls):
            n = len(self.all_actor_refs())
            seen.append(n)
            if n == want and len(seen) >= 2 and seen[-2] == want:
                return seen
            self.sleep(gap)
        return seen

    # ------------------------------------------------------------ pre
    def step_pre(self):
        self.once('pre')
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
        e['actor_count_polls'] = self.wait_actors(E['all_actors_before'])
        e['census'] = self.census(0)
        problems += e['census']['problems']
        e['all_actor_refs'] = self.all_actor_refs()
        e['t04_actor_refs'] = sorted({ref_of(a) for a in self.c_find_label(E['t04_label_substring'])})
        # the OLD P5-07 pavement actor
        refs = self.old_actor_refs()
        e['old_pavement_refs'] = refs
        mats = [full(R['materials']['asphalt']['object_path'])]
        pol = R['collision']['pavement']
        if len(refs) != 1:
            problems.append(f'old P5-07 pavement actor: {len(refs)} actors carry the old mesh sha tag')
        else:
            st = self.actor_state(refs[0])
            e['old_pavement'] = st
            it = self.REPITEM
            ok = (st['label'] == it['label'] and st['mesh'] == it['old_object_path'] and st['tags'] == sorted(it['old_tags']) and st['overrides'] == mats
                  and st['collision_profile'] == pol['profile'] and st['collision_enabled'] == pol['enabled'] and str(st['mobility']).endswith('Static')
                  and self.xform_diff(st, it['actor_location_ue_cm'], [1.0, 1.0, 1.0])['ok'])
            if not ok:
                problems.append(f'old pavement actor differs from the saved record: {json.dumps(st, default=str)[:700]}')
            fol = self.c(OB, 'get_properties', {'instance': {'refPath': refs[0]}, 'properties': ['FolderPath']})
            e['old_pavement_folder'] = unwrap(fol[1]) if fol[0] else None
            e['old_pavement_in_folder_listing'] = self.in_folder(self.REP['actor_folder'], refs[0])
        e['assets'] = {}
        for item in R['items']:
            tris = self.c(SM, 'get_triangle_count', {'mesh': {'refPath': item['object_path']}})
            k = f'{item["section"]}:{item["id"]}'
            e['assets'][k] = {'ok': tris[0], 'triangles': unwrap(tris[1]) if tris[0] else None, 'expected': item['expected_triangles']}
            if not tris[0] or unwrap(tris[1]) != item['expected_triangles']:
                problems.append(f'asset {k}: {e["assets"][k]}')
            d = must(self.c(AT, 'is_dirty', {'asset_path': item['asset_path']}), 'dirty ' + k)
            if d is not False:
                problems.append(f'asset {k} is dirty before authoring')
        old = self.c(SM, 'get_triangle_count', {'mesh': {'refPath': self.REPITEM['old_object_path']}})
        e['old_pavement_mesh_triangles'] = unwrap(old[1]) if old[0] else None
        if not old[0] or unwrap(old[1]) != self.REPITEM['old_triangles']:
            problems.append(f'old pavement mesh triangles {e["old_pavement_mesh_triangles"]} != {self.REPITEM["old_triangles"]}')
        e['materials'] = {}
        for key, m in R['materials'].items():
            pkg = m['object_path'].split('.')[0]
            ex = must(self.c(AT, 'exists', {'path': pkg}), 'exists ' + key)
            d = must(self.c(AT, 'is_dirty', {'asset_path': pkg}), 'dirty ' + key)
            e['materials'][key] = {'exists': ex, 'dirty': d}
            if ex is not True or d is not False:
                problems.append(f'material {key}: exists {ex} dirty {d}')
        insp, rows = self.inspect_rows()
        e['inspect_before_rows'] = rows
        e['road_earthworks_guid'] = insp.get('road_earthworks_guid')
        problems += self.rows_ok_before(rows)
        e['problems'] = problems
        e['status'] = 'PRE_FAILED' if problems else 'PRE_OK'
        self.write('pre', e)
        if problems:
            raise SystemExit('pre failed: ' + '; '.join(problems[:6]))
        print('PRE_OK actors', e['census']['all'], 'pilot', e['census']['pilot'], 'look', e['census']['look'], 'assets', len(e['assets']), 'patch rows', len(rows))

    # ------------------------------------------------------------ probe
    def replace_pavement(self, pre, cfg):
        """D: remove the old actor, spawn the new one with the old label / folder / transform. Returns the row."""
        item = self.REPITEM
        old = pre['old_pavement']
        pol, info = cfg
        if info['slots'] != self._old_slots:
            raise SystemExit(f'pavement slots {info["slots"]} differ from the old mesh slots {self._old_slots}')
        must_true(self.c(SC, 'remove_from_scene', {'actor': {'refPath': old['ref']}}), 'remove ' + old['ref'])
        row = self.spawn(item, pol, info, old['location'], old['scale'], item['label'], item['tags'], self.REP['actor_folder'], True)
        st = self.actor_state(row['actor'])
        row['removed'] = old['ref']
        row['new_state'] = st
        row['xform_vs_old'] = self.xform_diff(st, old['location'], old['scale'], old['rotation'])
        row['overrides_equal_old'] = st['overrides'] == old['overrides']
        row['coll_equal_old'] = (st['collision_profile'], st['collision_enabled'], st['mobility'], st['cast_shadow']) == (old['collision_profile'], old['collision_enabled'], old['mobility'], old['cast_shadow'])
        row['tags_ok'] = st['tags'] == sorted(item['tags'])
        row['mesh_ok'] = st['mesh'] == item['object_path']
        row['body_setup'] = self.mesh_body(item['asset_path'], item['asset_name'])
        row['body_ok'] = self.REQ['collision']['pavement']['trace_flag'] in json.dumps(row['body_setup'])
        row['ok'] = bool(row['xform_vs_old']['ok'] and row['overrides_equal_old'] and row['coll_equal_old'] and row['tags_ok'] and row['mesh_ok'] and row['body_ok'])
        if not row['ok']:
            raise SystemExit('pavement replacement readback mismatch: ' + json.dumps({k: v for k, v in row.items() if k not in ('new_state', 'props')}, default=str)[:900])
        return row

    def step_probe(self):
        pre = self.load('pre', 'PRE_OK')
        self.once('probe')
        self.map_guard()
        doc = {'step': 'probe', 'status': 'PROBE_INCOMPLETE', 'sections': {}}
        self.write('probe', doc)
        # P5-07: the replacement
        item = self.REPITEM
        oslots = must(self.c(SM, 'get_material_slots', {'mesh': {'refPath': item['old_object_path']}}), 'old slots')
        self._old_slots = [str(s) for s in oslots]
        cfg = self.configure_mesh(item)
        row = self.replace_pavement(pre, cfg)
        fol = self.c(OB, 'get_properties', {'instance': {'refPath': row['actor']}, 'properties': ['FolderPath']})
        row['folder_read'] = unwrap(fol[1]) if fol[0] else None
        row['folder_ok'] = self.REP['actor_folder'] in json.dumps(row['folder_read'])
        row['in_folder_listing'] = self.in_folder(self.REP['actor_folder'], row['actor'])
        old_listed = pre.get('old_pavement_in_folder_listing')
        if old_listed is None and (self.RUN / 'stageB_pre_folder_check.json').exists():      # the pre step of this run was written before this field existed
            old_listed = json.loads((self.RUN / 'stageB_pre_folder_check.json').read_text(encoding='utf-8'))['old_pavement_in_folder_listing']
        row['old_pavement_in_folder_listing'] = old_listed
        if old_listed and not row['in_folder_listing']:
            raise SystemExit('the replacement pavement actor is not in the actor folder listing (the old actor was)')
        row['configure'] = cfg[1]
        row['item'] = item['id']
        row['old_slots'] = self._old_slots
        doc['sections']['P5-07'] = row
        self.write('probe', doc)
        print('probe P5-07 pavement REPLACED slots', cfg[1]['slots'], 'dloc', row['xform_vs_old']['dloc_cm'], 'folder_ok', row['folder_ok'])
        # P5-06: the new ribbon
        item = self.ITEMS[('P5-06', self.REQ['probe_items']['P5-06'])]
        pol, info = self.configure_mesh(item)
        row = self.spawn(item, pol, info, item['actor_location_ue_cm'], [1.0, 1.0, 1.0], item['label'], item['tags'], self.NEW['actor_folder'])
        fol = self.c(OB, 'get_properties', {'instance': {'refPath': row['actor']}, 'properties': ['FolderPath']})
        row['folder_read'] = unwrap(fol[1]) if fol[0] else None
        row['folder_ok'] = self.NEW['actor_folder'] in json.dumps(row['folder_read'])
        row['in_folder_listing'] = self.in_folder(self.NEW['actor_folder'], row['actor'])
        row['configure'] = info
        row['item'] = item['id']
        row['body_setup'] = self.mesh_body(item['asset_path'], item['asset_name'])
        row['body_trace_flag_ok'] = pol['trace_flag'] in json.dumps(row['body_setup'])
        if not row['body_trace_flag_ok']:
            raise SystemExit('new ribbon mesh: CollisionTraceFlag readback differs: ' + json.dumps(row['body_setup']))
        doc['sections']['P5-06'] = row
        self.write('probe', doc)
        print('probe P5-06', item['id'], 'slots', info['slots'], '->', info['slot_materials'], 'dpos', round(row['dpos_cm'], 5), 'folder_ok', row['folder_ok'], 'ribbon body', row['body_setup'])
        doc['status'] = 'PROBE_OK'
        self.write('probe', doc)
        print('PROBE_OK  STOP. Inspect stageB_probe.json, then: scene --confirm-probe')

    # ------------------------------------------------------------ scene
    def step_scene(self):
        if '--confirm-probe' not in self.argv:
            raise SystemExit('Refuse scene: pass --confirm-probe after inspecting stageB_probe.json')
        pre = self.load('pre', 'PRE_OK')
        probe = self.load('probe', 'PROBE_OK')
        self.once('scene')
        self.map_guard()
        e = {'step': 'scene', 'status': 'SCENE_INCOMPLETE', 'sections': {}}
        self.write('scene', e)
        # P5-07: only the replaced pavement (from the probe)
        e['sections']['P5-07'] = {'meshes': {'pavement': probe['sections']['P5-07']['configure']}, 'actors': {'pavement': dict(probe['sections']['P5-07'], from_probe=True)}, 'posts': {}}
        sec = {'meshes': {}, 'actors': {}, 'posts': {}}
        e['sections']['P5-06'] = sec
        key = 'P5-06'
        cfg = {}
        items = [i for i in self.REQ['items'] if i['section'] == key]
        for item in items:
            if item['id'] == self.REQ['probe_items'][key]:
                cfg[item['id']] = (self.REQ['collision'][item['kind']], probe['sections'][key]['configure'])
            else:
                cfg[item['id']] = self.configure_mesh(item)
            sec['meshes'][item['id']] = cfg[item['id']][1]
        for item in items:
            if item['kind'] == 'post':
                continue
            if item['id'] == self.REQ['probe_items'][key]:
                sec['actors'][item['id']] = dict(probe['sections'][key], from_probe=True)
                lab = must(self.c(AC, 'get_label', {'actor': {'refPath': probe['sections'][key]['actor']}}), 'probe actor label')
                if lab != item['label']:
                    raise SystemExit(f'probe actor of {key} is gone or relabelled: {lab}')
                continue
            pol, info = cfg[item['id']]
            sec['actors'][item['id']] = self.spawn(item, pol, info, item['actor_location_ue_cm'], [1.0, 1.0, 1.0], item['label'], item['tags'], self.NEW['actor_folder'])
        posts = [p for p in self.REQ['post_instances'] if p['section'] == key]
        for n, post in enumerate(posts):
            item = self.ITEMS[(key, post['item'])]
            pol, info = cfg[item['id']]
            deep = n % 10 == 0 or n == len(posts) - 1
            sec['posts'][post['id']] = self.spawn(item, pol, info, post['location_ue_cm'], post['scale'], post['label'], post['tags'], self.NEW['actor_folder'], deep)
        tagged = self.find_by_tag(self.NEW['route_tag'])
        sec['tagged_after'] = len(tagged)
        self.write('scene', e)
        want = self.NEW['expected_counts']['new_actors']
        if len(tagged) != want or len(sec['actors']) != self.NEW['expected_counts']['mesh_actors'] or len(sec['posts']) != self.NEW['expected_counts']['posts']:
            raise SystemExit(f'{key}: actor counts differ from the request (tagged {len(tagged)}, want {want})')
        e['census'] = self.census(want)
        e['problems'] = e['census']['problems']
        e['status'] = 'SCENE_OK' if not e['problems'] else 'SCENE_FAILED'
        self.write('scene', e)
        if e['problems']:
            raise SystemExit('scene census mismatch: ' + '; '.join(e['problems']))
        print('SCENE_OK P5-06 mesh actors', len(sec['actors']), 'posts', len(sec['posts']), 'tagged', len(tagged), 'actors', e['census']['all'])

    # ------------------------------------------------------------ earthworks
    def check_apply(self, sec, a, spec_sha):
        bad = []
        want_repl = self.REQ['earthworks_params']['replaced_expected'][sec['case']]
        names = [p['name'] for p in sec['earthworks']['patches']]
        if not (a.get('ok') is True and a.get('case') == sec['case'] and a.get('saved') is False):
            bad.append('ok/case/saved')
        if a.get('replaced_actors') != want_repl:
            bad.append(f'replaced_actors {a.get("replaced_actors")} != {want_repl}')
        if a.get('full_update_forced') or len(a.get('patches', [])) != 2 or [p.get('name') for p in a.get('patches', [])] != names:
            bad.append('full_update_forced / patches / names')
        if a.get('spec_sha256') != spec_sha:
            bad.append('spec_sha256 of the result differs from the spec file bytes')
        allowed_pkgs = {self.REQ['map']['package']} | {i['asset_path'] for i in self.REQ['items']}
        order = list(self.REQ['apply_order'])
        roots = tuple(s_['texture_root'] + '/' for s_ in self.SEC.values() if s_['case'] in order and order.index(s_['case']) <= order.index(sec['case']))
        old_root = '/Game/Generated/YACS/Route_P5_07_v2f/Earthworks/'      # the replaced case's OLD textures may be touched by the replace; they are never saved (inventory)
        for p in a.get('dirty_packages', []):
            if not (p.startswith(roots) or p in allowed_pkgs or (want_repl and p.startswith(old_root))):
                bad.append('unexpected dirty package ' + p)
        tex = set()
        for p in a.get('patches', []):
            for k in ('height_texture', 'alpha_texture'):
                if p.get(k):
                    tex.add(p[k].split('.')[0])
        if tex and not tex <= set(sec['earthworks']['expected_texture_packages']):
            bad.append(f'texture packages {sorted(tex - set(sec["earthworks"]["expected_texture_packages"]))} not expected')
        return bad

    def baseline(self):
        return json.loads(Path(self.REQ['pre_patch_baseline']['file']['path']).read_text(encoding='utf-8'))

    def step_earthworks(self):
        pre = self.load('pre', 'PRE_OK')
        self.load('scene', 'SCENE_OK')
        self.map_guard()
        resume = self.argv[self.argv.index('--resume-after-apply') + 1] if '--resume-after-apply' in self.argv else None
        cmp_mod = self.compare_module()
        E = self.E
        prev_rows = pre['inspect_before_rows']
        summary = {'step': 'earthworks', 'status': 'EARTHWORKS_INCOMPLETE', 'cases': {}, 'dirty_packages': []}
        sz_p = self.RUN / 'stageB_seam_z_before.json'
        if not sz_p.exists():
            if any((self.RUN / f'stageB_earthworks_{c_}.json').exists() for c_ in self.REQ['apply_order']):
                raise SystemExit('an earthworks record exists but stageB_seam_z_before.json does not: the pre-apply seam read is lost; close WITHOUT saving, new run folder')
            sv0 = json.loads(Path(self.REQ['seam_vertices']['file']['path']).read_text(encoding='utf-8'))
            r0 = must(self.c(self.TS, 'ReadLandscapeHeights', {'landscape': self.LAND, 'queryJson': sv0['query_json']}), 'read seam vertices before the applies')
            zb0 = [p_.get('z_cm') for p_ in r0.get('samples', [])]
            if len(zb0) != len(sv0['points']) or any(z_ is None for z_ in zb0):
                raise SystemExit('seam z_before: wrong sample count or None samples')
            sz_p.write_text(json.dumps({'step': 'seam_z_before', 'n': len(zb0), 'z_cm': zb0}, indent=1) + '\n', encoding='utf-8')
        n_new_actors = self.NEW['expected_counts']['new_actors']
        for idx, case in enumerate(self.REQ['apply_order']):
            sec = self.CASE_SEC[case]
            replace = case in self.REQ['replace_cases']
            rec_p = self.RUN / f'stageB_earthworks_{case}.json'
            ew = sec['earthworks']
            spec_bytes = Path(ew['spec_file']['path']).read_bytes()
            if C_sha(spec_bytes) != ew['spec_sha256'] or C_sha(spec_bytes) != ew['spec_file']['sha256']:
                raise SystemExit(f'{case}: earthworks spec differs from its pin')
            spec_text = spec_bytes.decode('utf-8')
            if json.loads(spec_text).get('adopt_existing') is not self.REQ['earthworks_params']['adopt_existing']:
                raise SystemExit(f'{case}: adopt_existing in the spec differs from the request')
            rec = None
            if rec_p.exists():
                rec = json.loads(rec_p.read_text(encoding='utf-8'))
                if rec.get('status') == 'CASE_OK':
                    summary['cases'][case] = rec
                    prev_rows = rec['inspect_after_rows']
                    summary['dirty_packages'] += rec['apply'].get('dirty_packages', [])
                    continue
                if resume != case:
                    raise SystemExit(f'{rec_p.name} exists with status {rec.get("status")}; use --resume-after-apply {case} (an apply must never run twice)')
                if 'apply' not in rec:
                    raise SystemExit(f'{rec_p.name}: status {rec.get("status")} without an apply result: unknown whether the apply ran. Close the editor WITHOUT saving, new run folder')
            for dc in sec['depends_on_case']:
                if not (self.RUN / f'stageB_earthworks_{dc}.json').exists():
                    raise SystemExit(f'{case} depends on {dc}, which has not been applied')
            if rec is None:
                insp, rows = self.inspect_rows()
                if rows != prev_rows:
                    raise SystemExit(f'{case}: InspectEarthworks before the apply differs from the state after the previous step')
                mine_before = self.case_rows(rows, case)
                if bool(mine_before) != replace or (replace and len(mine_before) != 2):
                    raise SystemExit(f'{case}: patch actors of this case before the apply: {len(mine_before)} (replace={replace})')
                want_actors = E['all_actors_before'] + n_new_actors     # P5-07 replaces its 2 patch actors; P5-06 adds its 2 only after its own apply
                if len(self.all_actor_refs()) != want_actors:
                    raise SystemExit(f'{case}: actor count differs from the expected state before this apply (want {want_actors})')
                z_before = {}
                z_live = {}
                for n in sec['reads']:
                    _d, zs = self.read_set(case, n)
                    z_live[n] = zs
                    z_before[n] = zs
                baseline_info = {}
                if replace:
                    base = self.baseline()['sets']
                    for n in self.REQ['pre_patch_baseline']['sets']:
                        b = base[n]['z_cm']
                        zb = [bz if bz is not None else z_live[n][k] for k, bz in enumerate(b)]
                        z_before[n] = zb
                        baseline_info[n] = {'from_g1_by_xy_match': base[n]['matched'], 'live_fallback_indices': base[n]['unmatched']}
                rec = {'case': case, 'status': 'APPLYING', 'spec_sha256': ew['spec_sha256'], 'replace': replace, 'z_before': z_before, 'z_before_live': z_live, 'baseline_info': baseline_info,
                       'rows_before_case': [dict(r) for r in mine_before]}
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
                rec['apply'] = must(self.c(self.TS, 'ApplyConformPatch', {'landscape': self.LAND, 'specJson': spec_text}), f'apply {case}')
                rec['status'] = 'APPLIED'
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
            else:
                rec['resumed_after_apply'] = True
            a = rec['apply']
            bad = self.check_apply(sec, a, ew['spec_sha256'])
            if bad:
                rec.update(status='CASE_FAILED', failures=bad)
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
                raise SystemExit(f'{case}: ApplyConformPatch result not as expected (stop the editor WITHOUT saving; do not call RemoveConformPatch): {bad}')
            P = self.REQ['earthworks_params']
            self.sleep(P['apply_wait_s'])
            prev, rec['polls'], rec['merge_stable'] = None, [], False
            for _ in range(P['merge_polls']):
                _d, zs = self.read_set(case, 'edges10')
                rec['polls'].append({'edges10_first5': zs[:5]})
                if prev == zs:
                    rec['merge_stable'] = True
                    break
                prev = zs
                self.sleep(P['merge_poll_s'])
            if not rec['merge_stable']:
                rec.update(status='CASE_FAILED', failures=['merge not stable after the polls'])
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
                raise SystemExit(f'{case}: the Landscape merge did not settle; stop before any save')
            reads = {}
            for n in sec['reads']:
                doc, zs = self.read_set(case, n)
                r = cmp_mod.compare_reads_v5c(doc, zs, rec['z_before'][n])
                reads[n] = r
                print(case, n, 'pass', r.get('pass'), 'max_dev_cm', r.get('max_dev_cm'), 'over', r.get('over_tolerance'), 'none', r.get('none_count'))
            rec['reads'] = reads
            insp, rows = self.inspect_rows()
            rec['inspect_after_rows'] = rows
            mine = self.case_rows(rows, case)
            exp_pri = {p['name']: (int(p['priority']), BLEND_ENUM[p['blend_mode']]) for p in ew['patches']}
            insp_bad = []
            if len(mine) != 2:
                insp_bad.append(f'{len(mine)} patch actors for the case')
            for r in mine:
                nm = next((n for n in exp_pri if r['label'].startswith(f'YACS_RoadEarthworks_{n}_')), None)
                if nm is None or r['priority'] != exp_pri[nm][0] or r['blend_mode'] != exp_pri[nm][1] or r['spec_sha256'] != ew['spec_sha256'] \
                        or ew['spec_sha8'] not in r['label'] or r['enabled'] is not True:
                    insp_bad.append(f'patch actor {r["label"]}: priority {r["priority"]} blend {r["blend_mode"]} sha {r["spec_sha256"][:8]} enabled {r["enabled"]} (want {exp_pri})')
            others_after = [r for r in rows if r['case'] != case]
            others_before = [r for r in prev_rows if r['case'] != case]
            if others_after != others_before:
                insp_bad.append('a patch actor of another case changed (Corbata / pilot / P3-02 / P5-08 / the other new case)')
            if replace and any(r['spec_sha256'] == self.old_spec_sha() for r in rows):
                insp_bad.append('an actor with the OLD P5-07 spec sha is still present')
            rec['priority_readback'] = [(r['label'], r['priority'], r['blend_mode']) for r in mine]
            rec['inspect_failures'] = insp_bad
            rec['status_tool'] = must(self.c(self.TS, 'GetEarthworksStatus', {}), 'GetEarthworksStatus')
            rec['gate_failures'] = self.gates(reads)
            if insp_bad or rec['gate_failures']:
                rec['status'] = 'CASE_FAILED'
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
                raise SystemExit(f'{case}: ' + json.dumps({'inspect': insp_bad, 'gates': rec['gate_failures']}) + ' ; stop before any save')
            rec['status'] = 'CASE_OK'
            rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
            summary['cases'][case] = rec
            summary['dirty_packages'] += a.get('dirty_packages', [])
            prev_rows = rows
            print('CASE_OK', case, 'priorities', [r[1] for r in rec['priority_readback']], 'replaced_actors', a.get('replaced_actors'))
        summary['dirty_packages'] = sorted(set(summary['dirty_packages']))
        summary['inspect_final_rows'] = prev_rows
        summary['status'] = 'EARTHWORKS_OK'
        self.write('earthworks', summary)
        print('EARTHWORKS_OK', len(prev_rows), 'patch actors')

    # ------------------------------------------------------------ final reads
    EXPLAINED = set()      # no case is accepted as explained in G1c: every set must pass

    def seam_verdict_g1c(self, z, i, sv, cls, zb, tol, lsb):
        row = cls['rows'][i]
        if sv.get('only_b') and sv['only_b'][i]:                  # P5-06 writes nothing here: P5-07 v3d alone governs the map value
            d = abs(z - sv['z_b'][i])
            return d <= tol, d, 'only_p5_07_v3d_governs'
        if not row.get('baseline_valid', True) and row['class'] in ('partial', 'untouched') and not sv['one_step'][i]:
            return True, 0.0, 'recorded_baseline_invalid_old_patch_touched'
        return self.seam_verdict(z, i, sv, cls, zb, tol, lsb)

    def step_final_reads(self):
        ew = self.load('earthworks', 'EARTHWORKS_OK')
        self.map_guard()
        cmp_mod = self.compare_module()
        out = {'step': 'final_reads', 'cases': {}, 'status': 'FINAL_INCOMPLETE'}
        bad = []
        for case in self.REQ['apply_order']:
            sec = self.CASE_SEC[case]
            out['cases'][case] = {}
            for n in sec['reads']:
                doc, zs = self.read_set(case, n)
                devs = [abs(z - e) for z, e in zip(zs, doc['expected_z_cm']) if z is not None]
                tol = float(doc['tolerance_cm'])
                rec = ew['cases'][case]
                gate = cmp_mod.compare_reads_v5c(doc, zs, rec['z_before'][n])
                row = {'n': len(zs), 'none_count': sum(z is None for z in zs), 'informational_dtm_model_max_abs_dev_cm': round(max(devs), 3) if devs else None,
                       'informational_dtm_model_over_tolerance': sum(d > tol for d in devs), 'tolerance_cm': tol, 'reference': doc.get('reference'), 'z_cm': zs,
                       'final_gate_reference': {k: gate.get(k) for k in ('pass', 'max_dev_cm', 'over_tolerance', 'none_count')}}
                last_pass = rec['reads'][n]
                row['immediate_after_apply'] = {k: last_pass.get(k) for k in ('pass', 'max_dev_cm', 'over_tolerance')}
                dd = abs(float(gate.get('max_dev_cm') or 0.0) - float(last_pass.get('max_dev_cm') or 0.0))
                row['final_vs_immediate_max_dev_diff_cm'] = round(dd, 4)
                if gate.get('pass'):
                    row['status'] = 'PASS'
                else:
                    row['status'] = 'EXCEEDED_UNEXPLAINED'
                    bad.append(f'{case} {n}: final gate-reference compare not pass (max {gate.get("max_dev_cm")}, over {gate.get("over_tolerance")})')
                if dd > 0.05 and case != self.REQ['apply_order'][-1]:
                    # a later apply (P5-06) legitimately changes P5-07 points inside the seam strip: reported, judged by the gate-reference compare above
                    row['final_vs_immediate_note'] = 'later apply changed the set inside the P5-06 window (judged by the final gate-reference compare)'
                elif dd > 0.05:
                    bad.append(f'{case} {n}: final read differs from the immediate read by {dd:.3f} cm')
                out['cases'][case][n] = row
                print('final', case, n, row['status'], 'gate-ref max dev', gate.get('max_dev_cm'), 'over', gate.get('over_tolerance'), '| DTM-model info', row['informational_dtm_model_max_abs_dev_cm'])
                if row['none_count']:
                    bad.append(f'{case} {n} none_count {row["none_count"]}')
                if n == 'edges10' and row['informational_dtm_model_over_tolerance']:
                    bad.append(f'{case} edges10 {row["informational_dtm_model_over_tolerance"]} points over the tolerance in the final state')
        sv = json.loads(Path(self.REQ['seam_vertices']['file']['path']).read_text(encoding='utf-8'))
        cls = json.loads((self.RUN / 'seam_class_v1.json').read_text(encoding='utf-8'))
        zb = json.loads((self.RUN / 'stageB_seam_z_before.json').read_text(encoding='utf-8'))['z_cm']
        r = must(self.c(self.TS, 'ReadLandscapeHeights', {'landscape': self.LAND, 'queryJson': sv['query_json']}), 'read seam vertices')
        zs = [p.get('z_cm') for p in r.get('samples', [])]
        tol = max(float(sv['lsb_cm']) * self.REQ['seam_vertices']['tolerance_lsb'] + 0.5, 0.0)
        lsb = float(sv['lsb_cm'])
        rows, fails = [], []
        if len(zs) != len(sv['points']) or len(cls['rows']) != len(zs) or len(zb) != len(zs):
            bad.append(f'seam vertices: {len(zs)} samples for {len(sv["points"])} points')
        else:
            for i, z in enumerate(zs):
                if z is None:
                    fails.append(i)
                    continue
                ok, dev, rule = self.seam_verdict_g1c(z, i, sv, cls, zb, tol, lsb)
                rows.append({'i': i, 'xy': sv['points'][i], 'z': z, 'z_before': zb[i], 'z_p5_06': sv['z_a'][i], 'z_p5_07': sv['z_b'][i], 'class': cls['rows'][i]['class'],
                             'baseline_valid': cls['rows'][i].get('baseline_valid'), 'rule': rule, 'dev_cm': round(dev, 3), 'one_step': sv['one_step'][i], 'ok': ok})
                if not ok:
                    fails.append(i)
        out['seam_vertices'] = {'n': len(zs), 'tolerance_cm': tol, 'fails': fails, 'one_step_rows': [x for x in rows if x['one_step']], 'class_counts': cls.get('counts'),
                                'recorded_not_judged': sum(x['rule'].startswith('recorded') for x in rows), 'max_dev_cm': max((x['dev_cm'] for x in rows), default=None),
                                'rows_total': len(rows), 'rows': rows}
        if fails:
            bad.append(f'seam vertices outside the tolerance: {fails[:10]}')
        out['problems'] = bad
        out['status'] = 'FINAL_OK' if not bad else 'FINAL_FAILED'
        self.write('final_reads', out)
        if bad:
            raise SystemExit('final reads failed: ' + '; '.join(bad[:5]) + ' ; stop before any save')
        print('FINAL_OK seam vertices', len(zs), 'one-step rows', len(out['seam_vertices']['one_step_rows']), 'recorded not judged', out['seam_vertices']['recorded_not_judged'], 'max dev', out['seam_vertices']['max_dev_cm'])

    # ------------------------------------------------------------ ribbon (read only)
    def step_ribbon(self):
        self.load('traces', 'TRACES_OK')
        self.once('ribbon')
        scene = self.load('scene', 'SCENE_OK')
        pr = json.loads((self.RUN / 'seam_traces_v2.json').read_text(encoding='utf-8'))['ribbon_probe']['P5-06']
        item = self.ITEMS[('P5-06', 'edge_lines')]
        actor = scene['sections']['P5-06']['actors']['edge_lines']['actor']
        tol = self.REQ['trace']['tolerance_cm']
        h = self.trace_z(pr['xy'][0], pr['xy'][1], pr['z_ribbon_cm'])
        out = {'step': 'ribbon', 'gate': True, 'probe': pr, 'hit': h, 'body_setup': self.mesh_body(item['asset_path'], item['asset_name']),
               'actor_state': self.actor_state(actor), 'blocks_ribbon': h is not None and abs(h - pr['z_ribbon_cm']) <= tol and abs(pr['z_ribbon_cm'] - pr['z_pavement_cm']) > tol,
               'reads_pavement': h is not None and abs(h - pr['z_pavement_cm']) <= tol}
        flag = self.REQ['collision']['edge_lines']['trace_flag']
        out['trace_flag_ok'] = flag in json.dumps(out['body_setup'])
        out['status'] = 'RIBBON_OK' if out['reads_pavement'] and not out['blocks_ribbon'] and out['trace_flag_ok'] else 'RIBBON_FAILED'
        self.write('ribbon', out)
        print('ribbon', out['status'], 'hit', h, 'ribbon top', pr['z_ribbon_cm'], 'pavement', pr['z_pavement_cm'], 'trace flag ok', out['trace_flag_ok'])
        if out['status'] != 'RIBBON_OK':
            raise SystemExit('the new ribbon blocks the trace or its body setup is wrong; stop before any save')

    # ------------------------------------------------------------ inventory
    def step_inventory(self):
        ew = self.load('earthworks', 'EARTHWORKS_OK')
        self.load('final_reads', 'FINAL_OK')
        sc = self.load('scene', 'SCENE_OK')
        self.load('traces', 'TRACES_OK')
        self.load('ribbon', 'RIBBON_OK')
        pre = self.load('pre', 'PRE_OK')
        R, E = self.REQ, self.E
        doc = {'step': 'inventory', 'status': 'INVENTORY_INCOMPLETE'}
        problems = []
        n_new = self.NEW['expected_counts']['new_actors']
        doc['census'] = self.census(n_new + 2)       # + the 2 patch actors of P5-06 (patch actors are actors)
        c = doc['census']
        for pr in c['problems']:
            if 'all actors' in pr or 'G1c tags' in pr:
                continue
            problems.append(pr)
        if c['all'] != E['all_actors_before'] + n_new + 2 or c['g1c_import'] != n_new or c['p5_06_route'] != n_new:
            problems.append(f'census: all {c["all"]} g1c_import {c["g1c_import"]} p5_06 {c["p5_06_route"]} (want {E["all_actors_before"] + n_new + 2}, {n_new})')
        allrefs = set(self.all_actor_refs())
        t04 = sorted({ref_of(a) for a in self.c_find_label(E['t04_label_substring'])})
        doc['t04_unchanged'] = t04 == pre['t04_actor_refs']
        if not doc['t04_unchanged']:
            problems.append('T04 Corbata actor set changed')
        new_refs = {v['actor'] for key in ('P5-06',) for v in list(sc['sections'][key]['actors'].values()) + list(sc['sections'][key]['posts'].values())}
        rep_ref = sc['sections']['P5-07']['actors']['pavement']['actor']
        old_refs = set(pre['all_actor_refs'])
        final_rows = ew['inspect_final_rows']
        patch_paths = {r['actor_path'] for r in final_rows}
        doc['patch_actors'] = len(patch_paths)
        if doc['patch_actors'] != self.EXP['patch_actors_after']:
            problems.append(f'patch actors {doc["patch_actors"]} != {self.EXP["patch_actors_after"]}')
        old_p07_patch = {r['actor_path'] for r in pre['inspect_before_rows'] if r['case'] == self.REP['case']}
        allowed_lost = set(pre['old_pavement_refs']) | (old_p07_patch - patch_paths)
        doc['old_actors_lost'] = sorted(old_refs - allrefs)
        doc['lost_unexplained'] = sorted(set(doc['old_actors_lost']) - allowed_lost)[:20]
        new_patch = {p for p in patch_paths if p not in old_refs}
        doc['unexplained_new_actors'] = sorted(allrefs - old_refs - new_refs - new_patch - {rep_ref})[:20]
        if doc['lost_unexplained'] or doc['unexplained_new_actors']:
            problems.append(f'actor identity: lost unexplained {doc["lost_unexplained"][:3]}, unexplained new {doc["unexplained_new_actors"][:3]}')
        doc['new_patch_actors'] = len(new_patch)
        meshes = [i['asset_path'] for i in R['items']]
        textures = sorted({t for s in R['sections'] for t in s['earthworks']['expected_texture_packages']})
        dirty_pkgs = sorted(set(meshes) | set(textures) | {R['map']['package']} | set(ew['dirty_packages']))
        doc['dirty'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in dirty_pkgs}
        parents = [m['object_path'].split('.')[0] for m in R['materials'].values()]
        doc['must_be_clean'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in parents}
        doc['not_clean'] = [p for p, d in doc['must_be_clean'].items() if d]
        doc['save_list'] = sorted(p for p, d in doc['dirty'].items() if d)
        doc['mesh_packages_not_dirty'] = sorted(p for p in meshes if not doc['dirty'][p])
        foreign = [p for p in doc['save_list'] if not (p in meshes or p in textures or p == R['map']['package'])]
        doc['foreign_dirty_in_session'] = foreign
        doc['textures_dirty_all'] = all(doc['dirty'][t] for t in textures)
        # the dirty list must be the map + new packages only; a dirty old v2f texture (replace side effect) is a refusal unless it is clean
        if R['map']['package'] not in doc['save_list'] or foreign or doc['not_clean'] or not doc['textures_dirty_all']:
            problems.append(f'dirty list: map in list {R["map"]["package"] in doc["save_list"]}, foreign {foreign[:3]}, parents dirty {doc["not_clean"]}, textures all dirty {doc["textures_dirty_all"]}')
        doc['expected_save_list'] = R['expected_save_list']
        doc['save_list_subset_of_expected'] = set(doc['save_list']) <= set(R['expected_save_list'])
        if not doc['save_list_subset_of_expected']:
            problems.append('save list is not a subset of the expected save list')
        doc['save_list_equals_expected'] = doc['save_list'] == R['expected_save_list']
        doc['problems'] = problems
        doc['status'] = 'INVENTORY_OK' if not problems else 'INVENTORY_FAILED'
        self.write('inventory', doc)
        if problems:
            raise SystemExit('inventory mismatch: ' + '; '.join(problems))
        print('INVENTORY_OK save_list', len(doc['save_list']), 'equals expected', doc['save_list_equals_expected'], 'mesh not dirty', len(doc['mesh_packages_not_dirty']))


STEPS = ('pre', 'probe', 'scene', 'earthworks', 'final_reads', 'traces', 'ribbon', 'inventory')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i > 0 and argv[i - 1] == '--resume-after-apply')]
    if len(pos) != 3 or pos[2] not in STEPS:
        raise SystemExit('usage: stageB_batch_g1c_mcp.py <session_dir> <run_dir> <' + '|'.join(STEPS) + '> [--confirm-probe] [--resume-after-apply <case>] [--seams-only]')
    b = G1c(pos[0], pos[1], argv=argv)
    getattr(b, 'step_' + pos[2])()


if __name__ == '__main__':
    main()
