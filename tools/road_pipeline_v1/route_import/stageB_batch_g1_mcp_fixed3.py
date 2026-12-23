"""Stage B of the batch G1 import (P3-02 + P5-08 + P5-07): authoring MCP session. CREATE-ONLY. The script NEVER saves and NEVER calls RemoveConformPatch.
The save is the proven import_v1/save_import_v1.py (explicit list = stageB_inventory.json save_list, ONE save_assets call), started by the coordinator after a go.

  YACS_MCP_RAW=<run>/mcp_raw MSYS_NO_PATHCONV=1 python -I -B stageB_batch_g1_mcp.py <session_dir> <run_dir> <step> [--confirm-probe] [--resume-after-apply <case>] [--seams-only]

Steps (each writes <run>/stageB_<step>.json, status ..._OK, and exits non-zero on any fail-closed condition; a run folder is never reused after a failure:
close the editor WITHOUT saving, restart it and prepare a NEW run folder):
  pre            map SHA = pin, map is the current level and not dirty, 717 actors, 395 pilot route-tagged, look census 0/121/119, 0 actors with any new tag,
                 the 31 mesh assets exist with the exact triangle counts, the 6 materials exist and are not dirty, InspectEarthworks = Corbata 4 + pilot 2 only
  probe          ONE actor per section (P3-02 kerb_L04, P5-08 edge_lines, P5-07 parapet_R01): configure mesh, slot names must map exactly to the material table, spawn,
                 read back transform / label / tags / folder / mesh / overrides (exact refPaths) / collision / mobility. STOPS. Inspect, then run scene --confirm-probe.
  scene          (only with --confirm-probe) configure all other meshes, spawn all other actors section by section (26 mesh actors + 363 post actors - 3 probes),
                 count check after every section
  earthworks     the 3 cases in apply order P3-02, P5-08, P5-07: live z_before reads -> ApplyConformPatch (adopt_existing per request) -> merge wait (apply_wait_s then
                 edges10 polling until two reads agree) -> gates: ok/case/saved=false/replaced_actors==0/not full_update_forced/2 patches/dirty packages, InspectEarthworks
                 rows (priorities, spec sha, label, blend mode; every earlier row unchanged) -> the read sets compared with readback_compare_v5c.
                 NEVER applies a case twice: --resume-after-apply <case> redoes the checks of an applied case from its record.
  final_reads    after all three applies: every read set again (absolute compare), the R-SEAM-3 seam vertices (2640) with the one-height-step rule
  traces         centreline pavement-top traces of all sections vs expected_z (fail closed) + the seam planes 500 / 2640 / 3094.75 (hits, residual, step discontinuity)
  inventory      per-section / total tagged counts, 1112 actors, 12 patch actors, look census, is_dirty over meshes + textures + map + parents, save list
Same MCP call patterns and the same must()/returnValue handling as the proven import_v2/build_scene_mcp_v3.py and import_v3/build_scene_mcp_r4.py.
NOT RUN, UNTESTED against UE at the time of writing (tested only against the mock in test_g1.py).
"""
import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence

CORBATA = WORK / 't04-lidar-native-corbata'
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(CORBATA))
try:
    from s3_mcp import call  # noqa: E402
except ImportError:   # the tests patch `call`
    call = None

SM, OB, AC, SC, AT = ('editor_toolset.toolsets.static_mesh.StaticMeshTools', 'editor_toolset.toolsets.object.ObjectTools',
                      'editor_toolset.toolsets.actor.ActorTools', 'editor_toolset.toolsets.scene.SceneTools',
                      'editor_toolset.toolsets.asset.AssetTools')
BLEND_ENUM = {'Max': 3, 'Min': 2}   # read from InspectEarthworks: fill (Max) = 3, cut (Min) = 2 on all six existing patch actors
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
full = lambda p: p if '.' in p.rsplit('/', 1)[-1] else p + '.' + p.rsplit('/', 1)[-1]
ref_of = lambda a: a['refPath'] if isinstance(a, dict) and 'refPath' in a else str(a)


def unwrap(v):
    v = v.get('returnValue') if isinstance(v, dict) and 'returnValue' in v else v
    return json.loads(v) if isinstance(v, str) and v[:1] in '{[' else v


def must(res, what):
    ok, val = res
    if not ok:
        raise SystemExit(f'FAILED {what}: {json.dumps(val, default=str)[:900]}')
    return unwrap(val)


def must_true(res, what):
    if must(res, what) is False:
        raise SystemExit(f'FAILED {what}: tool returned False')


def lower_keys(d):
    return {str(k).lower(): v for k, v in d.items()} if isinstance(d, dict) else {}


def coll_enabled(bi):
    """FIX g1_fix4: the CollisionEnabled value itself (not a substring of the whole BodyInstance struct, which also holds the profile name)."""
    for k, v in (bi.items() if isinstance(bi, dict) else []):
        if str(k).lower() == 'collisionenabled':
            return str(v)
    return None


class Batch:
    def __init__(self, session, run, call_fn=None, sleep=time.sleep, argv=()):
        self.S, self.RUN = str(session), Path(run)
        self.call = call_fn or call
        self.sleep = sleep
        self.argv = list(argv)
        self.REQ = json.loads((self.RUN / 'import_request_v1.json').read_text(encoding='utf-8'))
        R = self.REQ
        self.TS, self.LAND = R['toolset'], {'refPath': R['landscape_ref']}
        self.TOL, self.EXP = R['tolerances'], R['expected_counts']
        self.SEC = {s['key']: s for s in R['sections']}
        self.ORDER = [s['key'] for s in R['sections']]
        self.ITEMS = {(i['section'], i['id']): i for i in R['items']}
        self.CASE_SEC = {s['case']: s for s in R['sections']}

    # ------------------------------------------------------------ helpers
    def c(self, ts, tool, args):
        return self.call(self.S, ts, tool, args)

    def path(self, name):
        return self.RUN / f'stageB_{name}.json'

    def write(self, name, doc):
        self.path(name).write_text(json.dumps(doc, indent=1, default=str) + '\n', encoding='utf-8')

    def load(self, name, want=None):
        p = self.path(name)
        if not p.exists():
            raise SystemExit(f'stageB_{name}.json missing (run the earlier step first)')
        d = json.loads(p.read_text(encoding='utf-8'))
        if want and d.get('status') != want:
            raise SystemExit(f'stageB_{name}.json status {d.get("status")!r}, want {want!r}')
        return d

    def once(self, name):
        if self.path(name).exists():
            raise SystemExit(f'stageB_{name}.json exists: this step already ran in this run folder (never twice; prepare a new run folder after a failure)')

    def find_by_tag(self, tag):
        return must(self.c(SC, 'find_actors', {'name': '', 'tag': tag, 'collision_channels': []}), 'find ' + tag) or []

    def all_actor_refs(self):
        return sorted(ref_of(a) for a in self.find_by_tag(''))

    def props(self, ref, names, what):
        v = must(self.c(OB, 'get_properties', {'instance': {'refPath': ref}, 'properties': names}), what)
        if not isinstance(v, dict):
            raise SystemExit(f'{what}: get_properties did not return an object: {str(v)[:300]}')
        return v

    def map_guard(self):
        if sha(self.REQ['map']['path']) != self.REQ['map']['sha256']:
            raise SystemExit('map on disk differs from the request pin')

    def look_counts(self):
        return {t: len(self.find_by_tag(t)) for t in self.REQ['expected_scene']['look_census']}

    def inspect_rows(self):
        insp = must(self.c(self.TS, 'InspectEarthworks', {'landscape': self.LAND}), 'InspectEarthworks')
        rows = [dict(actor_path=x['actor_path'], spec_sha256=x['spec_sha256'], label=x['label'], case=x.get('case'), priority=x.get('priority'),
                     blend_mode=x.get('blend_mode'), enabled=x.get('enabled'), session_owned=x.get('session_owned')) for x in insp.get('yacs_patch_actors', [])]
        return insp, sorted(rows, key=lambda r: (r['priority'] if r['priority'] is not None else -1, r['actor_path']))

    def read_set(self, case, name):
        path = self.CASE_SEC[case]['reads'][name]['path']
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        r = must(self.c(self.TS, 'ReadLandscapeHeights', {'landscape': self.LAND, 'queryJson': doc['query_json']}), f'read {case} {name}')
        return doc, [p.get('z_cm') for p in r.get('samples', [])]

    def compare_module(self):
        p = Path(self.REQ['compare_module']['path'])
        if sha(p) != self.REQ['compare_module']['sha256']:
            raise SystemExit('readback_compare_v5c.py differs from its pin')
        spec = importlib.util.spec_from_file_location('readback_compare_v5c', str(p))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    # ------------------------------------------------------------ mesh configure / spawn (pilot patterns)
    def slot_materials(self, item, slots):
        spec = item['materials']
        if spec['mode'] == 'all':
            return [spec['map']] * len(slots)
        out = []
        for name in slots:
            hits = {key for hint, key in spec['map'].items() if hint.lower() in str(name).lower()}
            if len(hits) != 1:
                raise SystemExit(f'slot {name} of {item["section"]}:{item["id"]} does not match exactly one hint of {sorted(spec["map"])}')
            out.append(hits.pop())
        return out

    def configure_mesh(self, item):
        pol = self.REQ['collision'][item['kind']]
        ref = {'refPath': item['object_path']}
        b = must(self.c(SM, 'get_bounds', {'mesh': ref}), 'bounds ' + item['id'])
        exp = item['expected_bounds_ue_cm']
        dev = max(max(abs(b['min'][k] - exp['min'][i]), abs(b['max'][k] - exp['max'][i])) for i, k in enumerate('xyz'))
        tris = must(self.c(SM, 'get_triangle_count', {'mesh': ref}), 'tris ' + item['id'])
        if dev > self.TOL['bounds_cm'] or tris != item['expected_triangles']:
            raise SystemExit(f'{item["section"]}:{item["id"]}: saved mesh mismatch dev={dev} tris={tris}')
        must_true(self.c(SM, 'remove_collisions', {'mesh': ref}), 'remove collisions ' + item['id'])
        body = {'refPath': f'{item["asset_path"]}.{item["asset_name"]}:BodySetup_0'}
        info = {'bounds_max_dev_cm': dev, 'triangles': tris}
        if pol.get('trace_flag'):
            vals = {'CollisionTraceFlag': pol['trace_flag']}
            if pol.get('double_sided'):
                vals['bDoubleSidedGeometry'] = True
            must_true(self.c(OB, 'set_properties', {'instance': body, 'values': json.dumps(vals)}), 'body ' + item['id'])
            info['body_readback'] = [must(self.c(OB, 'get_properties', {'instance': body, 'properties': [p]}), p) for p in ('CollisionTraceFlag', 'bDoubleSidedGeometry')]
            if pol['trace_flag'] not in json.dumps(info['body_readback']):
                raise SystemExit(f'{item["id"]}: CollisionTraceFlag readback differs')
        slots = must(self.c(SM, 'get_material_slots', {'mesh': ref}), 'slots ' + item['id'])
        info['slots'] = [str(s) for s in slots]
        info['slot_materials'] = self.slot_materials(item, info['slots'])   # raises on an unexpected slot name BEFORE any actor exists
        return pol, info

    def spawn(self, item, pol, info, location, scale, label, tags, folder, full_readback=True):
        mats = [full(self.REQ['materials'][k]['object_path']) for k in info['slot_materials']]
        xf = {'location': dict(zip('xyz', location))}
        if list(scale) != [1.0, 1.0, 1.0]:
            xf['scale'] = dict(zip('xyz', scale))
        actor = must(self.c(SC, 'add_to_scene_from_asset', {'asset_path': item['asset_path'], 'name': label, 'xform': xf, 'snap_to_ground': False}), 'spawn ' + label)
        ref = ref_of(actor)
        must_true(self.c(AC, 'set_label', {'actor': actor, 'label': label}), 'label ' + label)
        self.c(SC, 'set_actor_folder', {'actor': actor, 'folder_path': folder})
        comp = {'refPath': ref + '.StaticMeshComponent0'}
        values = {'OverrideMaterials': [{'refPath': m} for m in mats], 'BodyInstance': {'CollisionProfileName': pol['profile']}}
        if pol.get('cast_shadow') is False:
            values['CastShadow'] = False
        must_true(self.c(OB, 'set_properties', {'instance': comp, 'values': json.dumps(values)}), 'props ' + label)
        # the profile resets CollisionEnabled: the enabled state is set in a second call after the profile (v2 lesson)
        must_true(self.c(OB, 'set_properties', {'instance': comp, 'values': json.dumps({'BodyInstance': {'CollisionEnabled': pol['enabled']}})}), 'collision ' + label)
        mob = self.c(OB, 'set_properties', {'instance': comp, 'values': json.dumps({'Mobility': 'Static'})})
        for t in tags:
            must(self.c(AC, 'add_tag', {'actor': actor, 'tag': t}), t)
        x = must(self.c(AC, 'get_actor_transform', {'actor': actor}), 'xform ' + label)
        dpos = max(abs(x['location'][k] - v) for k, v in zip('xyz', location))
        dsc = max(abs(x['scale'][k] - v) for k, v in zip('xyz', scale))
        row = {'actor': ref, 'label': label, 'dpos_cm': dpos, 'dscale': dsc, 'mobility_set_ok': mob[0], 'materials': mats, 'tags': list(tags)}
        ok = dpos <= self.TOL['location_cm'] and dsc <= self.TOL['scale']
        if full_readback:
            p = self.props(comp['refPath'], ['StaticMesh', 'OverrideMaterials', 'BodyInstance', 'Mobility', 'CastShadow'], 'readback ' + label)
            row['props'] = p
            lp = lower_keys(p)
            got_mats = [ref_of(o) for o in (lp.get('overridematerials') or [])]
            row['override_materials_read'] = got_mats
            ok = ok and got_mats == mats and item['asset_path'] in json.dumps(p)
            ce = coll_enabled(lp.get('bodyinstance'))
            row['collision_enabled_read'] = ce
            if item['kind'] == 'edge_lines':
                row['ribbon_collision_enabled_read'] = ce          # recorded, not gated: the ribbon NoCollision may be unsettable (coordinator: step ribbon)
            else:
                ok = ok and ce == pol['enabled']                    # FIX g1_fix4: the value itself
            if pol.get('cast_shadow') is False:
                ok = ok and lp.get('castshadow') is False
            back_tags = sorted(str(t) for t in must(self.c(AC, 'get_tags', {'actor': actor}), 'tags back ' + label))
            row['tags_read'] = back_tags
            row['label_read'] = must(self.c(AC, 'get_label', {'actor': actor}), 'label back ' + label)
            ok = ok and set(tags) <= set(back_tags) and row['label_read'] == label
        row['ok'] = bool(ok)
        if not ok:
            raise SystemExit(f'readback failed {label}: {json.dumps(row, default=str)[:1200]}')
        return row

    # ------------------------------------------------------------ steps
    def step_pre(self):
        self.once('pre')
        R, E = self.REQ, self.REQ['expected_scene']
        self.map_guard()
        e = {'step': 'pre', 'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'map_sha256_disk': R['map']['sha256']}
        lvl = must(self.c(SC, 'get_current_level', {}), 'current level')
        e['current_level'] = lvl
        if R['map']['package'] not in json.dumps(lvl):
            raise SystemExit(f'current level is not the consumer map: {lvl}')
        e['map_dirty_before'] = must(self.c(AT, 'is_dirty', {'asset_path': R['map']['package']}), 'map dirty')
        if e['map_dirty_before'] is not False:
            raise SystemExit('map package is already dirty before authoring')
        allrefs = self.all_actor_refs()
        e['all_actor_count'] = len(allrefs)
        e['all_actor_refs'] = allrefs
        pilot = sorted(ref_of(a) for a in self.find_by_tag(E['pilot_route_tag']))
        e['pilot_route_tagged'] = len(pilot)
        e['look_counts'] = self.look_counts()
        e['new_tag_counts'] = {s['route_tag']: len(self.find_by_tag(s['route_tag'])) for s in R['sections']}
        e['new_tag_counts'][R['import_tag']] = len(self.find_by_tag(R['import_tag']))
        t04 = sorted({ref_of(a) for a in self.c_find_label(E['t04_label_substring'])})
        e['t04_actor_refs'] = t04
        problems = []
        if len(allrefs) != E['all_actors_before']:
            problems.append(f'all actors {len(allrefs)} != {E["all_actors_before"]}')
        if len(pilot) != E['pilot_route_tagged']:
            problems.append(f'pilot route-tagged {len(pilot)} != {E["pilot_route_tagged"]}')
        if e['look_counts'] != E['look_census']:
            problems.append(f'look census {e["look_counts"]} != {E["look_census"]}')
        if any(e['new_tag_counts'].values()):
            problems.append(f'new tags already present: {e["new_tag_counts"]}')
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
        cor = [r for r in rows if r['case'] == E['corbata_case']]
        pil = [r for r in rows if r['case'] == E['pilot_case']]
        if len(cor) != E['corbata_patch_actors'] or len(pil) != E['pilot_patch_actors'] or len(rows) != len(cor) + len(pil):
            problems.append(f'InspectEarthworks rows: corbata {len(cor)}, pilot {len(pil)}, total {len(rows)}')
        if sorted(r['priority'] for r in cor) != E['corbata_patch_priorities'] or sorted(r['priority'] for r in pil) != E['pilot_patch_priorities']:
            problems.append('map patch priorities differ from the inventory')
        e['problems'] = problems
        if problems:
            e['status'] = 'PRE_FAILED'
            self.write('pre', e)
            raise SystemExit('pre failed: ' + '; '.join(problems[:6]))
        e['status'] = 'PRE_OK'
        self.write('pre', e)
        print('PRE_OK actors', e['all_actor_count'], 'pilot', e['pilot_route_tagged'], 'look', e['look_counts'], 'assets', len(e['assets']), 'patch rows', len(rows))

    def c_find_label(self, text):
        return must(self.c(SC, 'find_actors', {'name': text, 'tag': '', 'collision_channels': []}), 'find label ' + text) or []

    def probe_targets(self):
        return [(k, self.ITEMS[(k, self.REQ['probe_items'][k])]) for k in self.ORDER]

    def step_probe(self):
        self.load('pre', 'PRE_OK')
        self.once('probe')
        self.map_guard()
        doc = {'step': 'probe', 'status': 'PROBE_INCOMPLETE', 'sections': {}}
        self.write('probe', doc)
        for key, item in self.probe_targets():
            pol, info = self.configure_mesh(item)
            row = self.spawn(item, pol, info, item['actor_location_ue_cm'], [1.0, 1.0, 1.0], item['label'], item['tags'], self.SEC[key]['actor_folder'])
            fol = self.c(OB, 'get_properties', {'instance': {'refPath': row['actor']}, 'properties': ['FolderPath']})
            row['folder_read'] = unwrap(fol[1]) if fol[0] else None
            row['folder_ok'] = self.SEC[key]['actor_folder'] in json.dumps(row['folder_read'])
            row['configure'] = info
            row['item'] = item['id']
            doc['sections'][key] = row
            self.write('probe', doc)
            print('probe', key, item['id'], 'slots', info['slots'], '->', info['slot_materials'], 'dpos', round(row['dpos_cm'], 5), 'folder_ok', row['folder_ok'])
        doc['status'] = 'PROBE_OK'
        self.write('probe', doc)
        print('PROBE_OK  STOP. Inspect stageB_probe.json (slot names, overrides, folder, collision), then: scene --confirm-probe')

    def step_scene(self):
        if '--confirm-probe' not in self.argv:
            raise SystemExit('Refuse scene: pass --confirm-probe after inspecting stageB_probe.json')
        self.load('pre', 'PRE_OK')
        probe = self.load('probe', 'PROBE_OK')
        self.once('scene')
        self.map_guard()
        e = {'step': 'scene', 'status': 'SCENE_INCOMPLETE', 'sections': {}}
        self.write('scene', e)
        cfg = {}
        for key in self.ORDER:
            sec = {'meshes': {}, 'actors': {}, 'posts': {}}
            e['sections'][key] = sec
            items = [i for i in self.REQ['items'] if i['section'] == key]
            for item in items:
                if item['id'] == self.REQ['probe_items'][key]:
                    info = probe['sections'][key]['configure']
                    cfg[(key, item['id'])] = (self.REQ['collision'][item['kind']], info)
                else:
                    cfg[(key, item['id'])] = self.configure_mesh(item)
                sec['meshes'][item['id']] = cfg[(key, item['id'])][1]
            for item in items:
                if item['kind'] == 'post':
                    continue
                if item['id'] == self.REQ['probe_items'][key]:
                    sec['actors'][item['id']] = dict(probe['sections'][key], from_probe=True)
                    lab = must(self.c(AC, 'get_label', {'actor': {'refPath': probe['sections'][key]['actor']}}), 'probe actor label')
                    if lab != item['label']:
                        raise SystemExit(f'probe actor of {key} is gone or relabelled: {lab}')
                    continue
                pol, info = cfg[(key, item['id'])]
                sec['actors'][item['id']] = self.spawn(item, pol, info, item['actor_location_ue_cm'], [1.0, 1.0, 1.0], item['label'], item['tags'], self.SEC[key]['actor_folder'])
            posts = [p for p in self.REQ['post_instances'] if p['section'] == key]
            for n, post in enumerate(posts):
                item = self.ITEMS[(key, post['item'])]
                pol, info = cfg[(key, item['id'])]
                deep = n % 10 == 0 or n == len(posts) - 1
                sec['posts'][post['id']] = self.spawn(item, pol, info, post['location_ue_cm'], post['scale'], post['label'], post['tags'], self.SEC[key]['actor_folder'], deep)
            tagged = self.find_by_tag(self.SEC[key]['route_tag'])
            sec['tagged_after'] = len(tagged)
            self.write('scene', e)
            want = self.SEC[key]['expected_counts']['new_actors']
            if len(tagged) != want or len(sec['actors']) != self.SEC[key]['expected_counts']['mesh_actors'] or len(sec['posts']) != self.SEC[key]['expected_counts']['posts']:
                raise SystemExit(f'{key}: actor counts differ from the request (tagged {len(tagged)}, want {want})')
            print('scene', key, 'mesh actors', len(sec['actors']), 'posts', len(sec['posts']), 'tagged', len(tagged))
        E = self.REQ['expected_scene']
        e['all_actor_count'] = len(self.all_actor_refs())
        e['import_tagged'] = len(self.find_by_tag(self.REQ['import_tag']))
        e['pilot_route_tagged'] = len(self.find_by_tag(E['pilot_route_tag']))
        e['look_counts'] = self.look_counts()
        bad = []
        if e['all_actor_count'] != E['all_actors_before'] + self.EXP['new_actors']:
            bad.append(f'all actors {e["all_actor_count"]}')
        if e['import_tagged'] != self.EXP['new_actors']:
            bad.append(f'import tag count {e["import_tagged"]}')
        if e['pilot_route_tagged'] != E['pilot_route_tagged'] or e['look_counts'] != E['look_census']:
            bad.append('pilot or look census changed')
        e['problems'] = bad
        e['status'] = 'SCENE_OK' if not bad else 'SCENE_FAILED'
        self.write('scene', e)
        if bad:
            raise SystemExit('scene census mismatch: ' + '; '.join(bad))
        print('SCENE_OK', json.dumps({k: (len(v['actors']), len(v['posts'])) for k, v in e['sections'].items()}), 'actors', e['all_actor_count'])

    # ---- earthworks
    def gates(self, reads):
        g = self.REQ['readback_gates']['default']
        bad = []
        if g.get('edges10_must_pass') and not reads['edges10'].get('pass'):
            bad.append(f'edges10 not pass (max {reads["edges10"].get("max_dev_cm")}, over {reads["edges10"].get("over_tolerance")})')
        if g.get('none_count_must_be_zero'):
            for n, r in reads.items():
                if r['none_count']:
                    bad.append(f'{n} none_count {r["none_count"]}')
        return bad

    def case_rows(self, rows, case):
        return [r for r in rows if r['case'] == case]

    def check_apply(self, sec, a, spec_sha):
        bad = []
        names = [p['name'] for p in sec['earthworks']['patches']]
        if not (a.get('ok') is True and a.get('case') == sec['case'] and a.get('saved') is False):
            bad.append('ok/case/saved')
        if a.get('replaced_actors') != 0:
            bad.append(f'replaced_actors {a.get("replaced_actors")} != 0 (create-only: the case must not exist on the map)')
        if a.get('full_update_forced') or len(a.get('patches', [])) != 2 or [p.get('name') for p in a.get('patches', [])] != names:
            bad.append('full_update_forced / patches / names')
        if a.get('spec_sha256') != spec_sha:
            bad.append('spec_sha256 of the result differs from the spec file bytes')
        allowed_pkgs = {self.REQ['map']['package']} | {i['asset_path'] for i in self.REQ['items']}
        # FIX g1_fix2: the session-wide dirty list also holds the textures of the cases applied EARLIER in the apply order (they stay dirty until the one save):
        # allow the texture roots of this case and of the cases before it, nothing else (a later case, or any other package, is still refused)
        order = list(self.REQ['apply_order'])
        roots = tuple(s_['texture_root'] + '/' for s_ in self.SEC.values() if s_['case'] in order and order.index(s_['case']) <= order.index(sec['case']))
        for p in a.get('dirty_packages', []):
            if not (p.startswith(roots) or p in allowed_pkgs):
                bad.append('unexpected dirty package ' + p)
        tex = set()
        for p in a.get('patches', []):
            for k in ('height_texture', 'alpha_texture'):
                if p.get(k):
                    tex.add(p[k].split('.')[0])
        if tex and not tex <= set(sec['earthworks']['expected_texture_packages']):
            bad.append(f'texture packages {sorted(tex - set(sec["earthworks"]["expected_texture_packages"]))} not expected')
        return bad

    def step_earthworks(self):
        pre = self.load('pre', 'PRE_OK')
        self.load('scene', 'SCENE_OK')
        self.map_guard()
        resume = self.argv[self.argv.index('--resume-after-apply') + 1] if '--resume-after-apply' in self.argv else None
        cmp_mod = self.compare_module()
        E = self.REQ['expected_scene']
        prev_rows = pre['inspect_before_rows']
        summary = {'step': 'earthworks', 'status': 'EARTHWORKS_INCOMPLETE', 'cases': {}, 'dirty_packages': []}
        # FIX g1_fix3 (a): the 181 seam vertices are read ONCE before the first apply (z_before_seam); never re-read after an apply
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
        for idx, case in enumerate(self.REQ['apply_order']):
            sec = self.CASE_SEC[case]
            rec_p = self.RUN / f'stageB_earthworks_{case}.json'
            ew = sec['earthworks']
            spec_bytes = Path(ew['spec_file']['path']).read_bytes()   # hash the file bytes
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
                    raise SystemExit(f'{rec_p.name}: status {rec.get("status")} without an apply result: unknown whether the apply ran. Inspect the editor (InspectEarthworks), '
                                     'close it WITHOUT saving and prepare a new run folder')
            for dc in sec['depends_on_case']:
                if not (self.RUN / f'stageB_earthworks_{dc}.json').exists():
                    raise SystemExit(f'{case} depends on {dc}, which has not been applied')
            if rec is None:
                insp, rows = self.inspect_rows()
                if rows != prev_rows:
                    raise SystemExit(f'{case}: InspectEarthworks before the apply differs from the state after the previous step')
                if self.case_rows(rows, case):
                    raise SystemExit(f'{case}: patch actors of this case already exist (create-only)')
                if len(self.all_actor_refs()) != E['all_actors_before'] + self.EXP['new_actors'] + 2 * idx:
                    raise SystemExit(f'{case}: actor count differs from the expected state before this apply')
                z_before = {}
                for n in sec['reads']:
                    _d, zs = self.read_set(case, n)
                    z_before[n] = zs
                rec = {'case': case, 'status': 'APPLYING', 'spec_sha256': ew['spec_sha256'], 'z_before': z_before}
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')
                rec['apply'] = must(self.c(self.TS, 'ApplyConformPatch', {'landscape': self.LAND, 'specJson': spec_text}), f'apply {case}')
                rec['status'] = 'APPLIED'
                rec_p.write_text(json.dumps(rec, indent=1, default=str) + '\n', encoding='utf-8')   # record BEFORE any further check (resume needs it)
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
                raise SystemExit(f'{case}: the Landscape merge did not settle (edges10 reads kept changing); stop before any save')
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
            before_ids = [r for r in rows if r['case'] != case]
            if before_ids != prev_rows:
                insp_bad.append('an earlier patch actor changed (Corbata / pilot / previous case)')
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

    EXPLAINED = {('ma2141_p3_500_960', 'bench35'), ('ma2141_p3_500_960', 'parapet_foot')}

    @staticmethod
    def seam_verdict(z, i, sv, cls, zb, tol, lsb):
        """FIX g1_fix3 (b): per-vertex verdict. Returns (ok, dev_cm, rule). The tolerance is unchanged."""
        za, zbb = sv['z_a'][i], sv['z_b'][i]
        c = cls['rows'][i]
        if sv['one_step'][i]:                                   # the 12 accepted one-step vertices: the existing rule
            d = min(abs(z - za), abs(z - zbb))
            return d <= tol, d, 'one_step_either_prediction'
        if c['class'] == 'alpha1':                              # absolute composite in applied order (as before)
            d = min(abs(z - za), abs(z - zbb))
            return d <= tol, d, 'alpha1_composite'
        if c['class'] == 'untouched':                           # no patch touches it: nothing may have been written
            d = abs(z - zb[i])
            return d <= 0.01, d, 'untouched_equals_z_before'
        cur = float(zb[i])                                      # partial alpha: composite recomputed with the live pre-apply ground
        for k, mode in (('8f', 'Max'), ('8c', 'Min'), ('7f', 'Max'), ('7c', 'Min')):
            h, a = c[k + 'H'], c[k + 'A']
            a = 0.0 if a is None or a != a else float(a)
            t = cur if h is None or h != h else float(h)
            lerp = cur + a * (t - cur)
            cur = min(cur, lerp) if mode == 'Min' else max(cur, lerp)
            cur = round(cur / lsb) * lsb
        d = abs(z - cur)
        return d <= tol, d, 'partial_composite_from_z_before'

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
                # FIX g1_fix3 (c): the gate reference of the immediate compare (z_after - z_before - expected_delta); the DTM-model absolute value stays as an informational column
                gate = cmp_mod.compare_reads_v5c(doc, zs, rec['z_before'][n])
                row = {'n': len(zs), 'none_count': sum(z is None for z in zs), 'informational_dtm_model_max_abs_dev_cm': round(max(devs), 3) if devs else None,
                       'informational_dtm_model_over_tolerance': sum(d > tol for d in devs), 'tolerance_cm': tol, 'reference': doc.get('reference'), 'z_cm': zs,
                       'final_gate_reference': {k: gate.get(k) for k in ('pass', 'max_dev_cm', 'over_tolerance', 'none_count')}}
                last_pass = rec['reads'][n]
                row['immediate_after_apply'] = {k: last_pass.get(k) for k in ('pass', 'max_dev_cm', 'over_tolerance')}
                dd = abs(float(gate.get('max_dev_cm') or 0.0) - float(last_pass.get('max_dev_cm') or 0.0))
                row['final_vs_immediate_max_dev_diff_cm'] = round(dd, 4)
                if (case, n) in self.EXPLAINED and not gate.get('pass'):
                    row['status'] = 'EXCEEDED_EXPLAINED'
                    row['explanation'] = ('native Landscape lies ~5.25 cm below the DTM ground model at patch-free corners (diag_seam_v1/REPORT_diag_seam.txt); '
                                          f'max dev {gate.get("max_dev_cm")} cm, over {gate.get("over_tolerance")}; tolerance_cm not widened')
                elif gate.get('pass'):
                    row['status'] = 'PASS'
                else:
                    row['status'] = 'EXCEEDED_UNEXPLAINED'
                    bad.append(f'{case} {n}: final gate-reference compare not pass (max {gate.get("max_dev_cm")}, over {gate.get("over_tolerance")})')
                if dd > 0.05:
                    bad.append(f'{case} {n}: final read differs from the immediate read by {dd:.3f} cm (a later apply changed the set)')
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
                ok, dev, rule = self.seam_verdict(z, i, sv, cls, zb, tol, lsb)
                rows.append({'i': i, 'xy': sv['points'][i], 'z': z, 'z_before': zb[i], 'z_p5_07': sv['z_a'][i], 'z_p5_08': sv['z_b'][i], 'class': cls['rows'][i]['class'],
                             'rule': rule, 'dev_cm': round(dev, 3), 'one_step': sv['one_step'][i], 'ok': ok})
                if not ok:
                    fails.append(i)
        out['seam_vertices'] = {'n': len(zs), 'tolerance_cm': tol, 'fails': fails, 'one_step_rows': [x for x in rows if x['one_step']],
                                'class_counts': cls.get('counts'), 'max_dev_cm': max((x['dev_cm'] for x in rows), default=None), 'rows_total': len(rows), 'rows': rows}
        if fails:
            bad.append(f'seam vertices outside the tolerance: {fails[:10]}')
        out['problems'] = bad
        out['status'] = 'FINAL_OK' if not bad else 'FINAL_FAILED'
        self.write('final_reads', out)
        if bad:
            raise SystemExit('final reads failed: ' + '; '.join(bad[:5]) + ' ; stop before any save')
        print('FINAL_OK seam vertices', len(zs), 'one-step rows', len(out['seam_vertices']['one_step_rows']), 'max dev', out['seam_vertices']['max_dev_cm'])

    # ---- traces
    def trace_z(self, x, y, ztop):
        ok, d = self.c(SC, 'trace_world', {'start': {'x': x, 'y': y, 'z': ztop + 50.0}, 'end': {'x': x, 'y': y, 'z': ztop - 50.0}})
        d = unwrap(d) if ok else None
        if not ok or not isinstance(d, (int, float)) or isinstance(d, bool):
            return None
        return ztop + 50.0 - d

    def trace_seams(self):
        """FIX g1_fix4 (accepted change, diag_traces_v1): seam plane trace plan v2 (<run>/seam_traces_v2.json, derived offline from the OBJ data by derive_seam_traces_v2.py).
        Judged: probes with |offset| >= 0.05 m and the crack probes (+-0.002 m); the on-plane samples are recorded, not judged. A judged sample must be hit; its residual is
        taken against the pavement z or, inside an edge-line ribbon footprint, against the ribbon top z, whichever is nearer (each within the unchanged 0.5 cm tolerance);
        the step rule (0.5 cm, unchanged) uses these accepted residuals. The offline ring proof must be ok for every plane. Returns ({plane: result}, [problems])."""
        plan = json.loads((self.RUN / 'seam_traces_v2.json').read_text(encoding='utf-8'))
        proof = json.loads((self.RUN / 'ring_proof_v1.json').read_text(encoding='utf-8'))
        tol, step_tol = plan['tolerance_cm'], plan['seam_step_tolerance_cm']
        if tol != self.REQ['trace']['tolerance_cm'] or step_tol != self.REQ['trace']['seam_step_tolerance_cm']:
            raise SystemExit('seam_traces_v2.json tolerances differ from the request (a tolerance must not be changed)')
        bad, out = [], {}
        for pl in plan['planes']:
            res = {'plane_s_m': pl['plane_s_m'], 'pair': pl['pair'], 'source': pl['source'], 'samples': 0, 'judged': 0, 'crack_probes_judged': 0, 'ribbon_accepted': [], 'no_expected': 0,
                   'missing': [], 'over': [], 'step_over': [], 'residual_max_cm': 0.0, 'plane_info': [], 'ring_proof': proof['planes'][pl['name']]}
            groups = {}
            for s in pl['samples']:
                res['samples'] += 1
                if s['z_expected_cm'] is None:
                    res['no_expected'] += 1
                    continue
                h = self.trace_z(s['xy'][0], s['xy'][1], s['z_expected_cm'])
                if s['kind'] == 'plane_info':
                    res['plane_info'].append({'id': s['id'], 'hit_minus_pavement_cm': None if h is None else round(h - s['z_expected_cm'], 4)})
                    continue
                if h is None:
                    res['missing'].append(s['id'])
                    continue
                r = h - s['z_expected_cm']
                alt = s.get('alt_ribbon_z_cm')
                if alt is not None and abs(h - alt) < abs(r):
                    r = h - alt
                    res['ribbon_accepted'].append((s['id'], round(h - s['z_expected_cm'], 4)))
                res['judged'] += 1
                res['crack_probes_judged'] += s['kind'] == 'crack'
                res['residual_max_cm'] = max(res['residual_max_cm'], abs(r))
                if abs(r) > tol:
                    res['over'].append((s['id'], round(r, 4)))
                groups.setdefault(s['lateral'], []).append((s['off_m'], r, s['id']))
            for lat, g in groups.items():
                g.sort()
                for (o1, r1, i1), (o2, r2, i2) in zip(g, g[1:]):
                    if abs(r2 - r1) > step_tol:
                        res['step_over'].append((i1, i2, round(r2 - r1, 4)))
            res['ring_proof_ok'] = bool(res['ring_proof'].get('ok'))
            res['pass'] = (not res['missing'] and not res['over'] and not res['step_over'] and res['judged'] > 0 and res['crack_probes_judged'] > 0 and res['ring_proof_ok'])
            out[pl['name']] = res
            print('seam', pl['name'], 'judged', res['judged'], '(crack', res['crack_probes_judged'], ') missing', len(res['missing']), 'over', len(res['over']), 'step_over', len(res['step_over']),
                  'ribbon-accepted', len(res['ribbon_accepted']), 'max residual', round(res['residual_max_cm'], 4), 'plane info', len(res['plane_info']), 'ring proof', res['ring_proof_ok'])
            if not res['pass']:
                bad.append(f'seam {pl["name"]}: missing {len(res["missing"])}, over {len(res["over"])}, step_over {len(res["step_over"])}, judged {res["judged"]}, ring proof {res["ring_proof_ok"]}')
        return out, bad

    def step_traces(self):
        self.load('earthworks', 'EARTHWORKS_OK')
        tol = self.REQ['trace']['tolerance_cm']
        doc = {'step': 'traces', 'status': 'TRACES_INCOMPLETE', 'centreline': {}, 'seams': {}}
        bad = []
        if '--seams-only' not in self.argv:
            for key in self.ORDER:
                exp = json.loads((Path(self.SEC[key]['generator_run']) / 'traces' / 'expected_z.json').read_text(encoding='utf-8'))['samples']
                rows, over, miss = [], [], []
                for sid, s in exp.items():
                    if s['role'] != 'CENTRELINE':
                        continue
                    zexp = max(x['z_cm'] for x in s['expected'])
                    h = self.trace_z(s['ue_cm_xy'][0], s['ue_cm_xy'][1], zexp)
                    if h is None:
                        miss.append(sid)
                        continue
                    err = h - zexp
                    rows.append(round(err, 4))
                    if abs(err) > tol:
                        over.append((sid, round(err, 4)))
                doc['centreline'][key] = {'n': len(rows), 'missing_count': len(miss), 'missing': miss[:50], 'max_abs_err_cm': max((abs(r) for r in rows), default=None),
                                          'over_tolerance': len(over), 'over_list': over[:100], 'tolerance_cm': tol}
                print('traces', key, json.dumps({k: doc['centreline'][key][k] for k in ('n', 'missing_count', 'max_abs_err_cm', 'over_tolerance')}))
                if not rows or miss or over:
                    bad.append(f'{key}: centreline traces n={len(rows)} missing={len(miss)} over={len(over)}')
        seam_res, seam_bad = self.trace_seams()
        doc['seams'] = seam_res
        bad += seam_bad
        doc['problems'] = bad
        doc['status'] = 'TRACES_OK' if not bad else 'TRACES_FAILED'
        self.write('traces', doc)
        if bad:
            raise SystemExit('traces failed: ' + '; '.join(bad) + ' ; stop before any save')
        print('TRACES_OK')

    # ---- ribbon collision (NOT a save gate)
    RIBBON_ATTEMPTS = (
        ('A1_component_BodyInstance_collisionEnabled_lowercase', 'comp', {'BodyInstance': {'collisionEnabled': 'NoCollision'}}),
        ('A2_component_BodyInstance_CollisionEnabled_enum_name', 'comp', {'BodyInstance': {'CollisionEnabled': 'ECollisionEnabled::NoCollision'}}),
        ('A3_component_profile_and_collisionEnabled', 'comp', {'BodyInstance': {'CollisionProfileName': 'NoCollision', 'collisionEnabled': 'NoCollision'}}),
        ('A4_actor_bActorEnableCollision_false', 'actor', {'bActorEnableCollision': False}),
    )

    def ribbon_state(self, actor):
        comp = actor + '.StaticMeshComponent0'
        bi = self.props(comp, ['BodyInstance'], 'ribbon body')
        ce = coll_enabled(lower_keys(bi).get('bodyinstance'))
        ok, v = self.c(OB, 'get_properties', {'instance': {'refPath': actor}, 'properties': ['bActorEnableCollision']})
        ae = lower_keys(unwrap(v)).get('bactorenablecollision') if ok else None
        return {'component_collision_enabled': ce, 'actor_enable_collision': ae}

    def ribbon_set(self, actor):
        """tries the attempts in order; every attempt is read back; returns the record (method None = unsettable)."""
        rec = {'actor': actor, 'before': self.ribbon_state(actor), 'attempts': [], 'method': None}
        for name, where, vals in self.RIBBON_ATTEMPTS:
            ref = {'refPath': actor + '.StaticMeshComponent0'} if where == 'comp' else {'refPath': actor}
            ok, v = self.c(OB, 'set_properties', {'instance': ref, 'values': json.dumps(vals)})
            st = self.ribbon_state(actor)
            took = (st['component_collision_enabled'] == 'NoCollision') or (st['actor_enable_collision'] is False)
            rec['attempts'].append({'name': name, 'call_ok': bool(ok and unwrap(v) is not False), 'readback': st, 'took': took})
            if took:
                rec['method'] = name
                break
        rec['after'] = self.ribbon_state(actor)
        return rec

    def step_ribbon(self):
        self.load('traces', 'TRACES_OK')
        self.once('ribbon')
        self.map_guard()
        scene = self.load('scene', 'SCENE_OK')
        probes = json.loads((self.RUN / 'seam_traces_v2.json').read_text(encoding='utf-8'))['ribbon_probe']
        out = {'step': 'ribbon', 'status': 'RIBBON_RECORDED', 'gate': False, 'sections': {}, 'pilot': [], 'result': None}
        method = None
        for key in self.ORDER:
            actor = scene['sections'][key]['actors']['edge_lines']['actor']
            pr = probes[key]
            h0 = self.trace_z(pr['xy'][0], pr['xy'][1], pr['z_ribbon_cm'])
            rec = self.ribbon_set(actor)
            h1 = self.trace_z(pr['xy'][0], pr['xy'][1], pr['z_ribbon_cm'])
            tol = self.REQ['trace']['tolerance_cm']
            rec['probe'] = {'xy': pr['xy'], 'z_ribbon_cm': pr['z_ribbon_cm'], 'z_pavement_cm': pr['z_pavement_cm'], 'hit_before': h0, 'hit_after': h1,
                            'blocked_before': h0 is not None and abs(h0 - pr['z_ribbon_cm']) <= tol,
                            'blocks_after': h1 is not None and abs(h1 - pr['z_ribbon_cm']) <= tol, 'reads_pavement_after': h1 is not None and abs(h1 - pr['z_pavement_cm']) <= tol}
            rec['status'] = 'ribbon_collision_set' if rec['method'] and rec['probe']['reads_pavement_after'] else 'ribbon_collision_unsettable'
            out['sections'][key] = rec
            method = method or (rec['method'] if rec['status'] == 'ribbon_collision_set' else None)
            print('ribbon', key, rec['status'], 'method', rec['method'], 'hit before', h0, 'after', h1, 'pavement', pr['z_pavement_cm'])
        if method and all(r['status'] == 'ribbon_collision_set' for r in out['sections'].values()):
            pil = [ref_of(a) for a in self.find_by_tag('yacs.piece=edge_lines')]
            pil = [r for r in pil if self.REQ['expected_scene']['pilot_route_tag'] in [str(t) for t in must(self.c(AC, 'get_tags', {'actor': {'refPath': r}}), 'tags ' + r)]]
            for r in pil:
                before = self.ribbon_state(r)
                name, where, vals = next(a for a in self.RIBBON_ATTEMPTS if a[0] == method)
                ref = {'refPath': r + '.StaticMeshComponent0'} if where == 'comp' else {'refPath': r}
                ok, v = self.c(OB, 'set_properties', {'instance': ref, 'values': json.dumps(vals)})
                out['pilot'].append({'actor': r, 'method': name, 'call_ok': bool(ok), 'before': before, 'after': self.ribbon_state(r)})
            out['result'] = 'ribbon_collision_set'
        else:
            out['result'] = 'ribbon_collision_unsettable'
            out['note'] = 'not a save gate (coordinator): open item, physics contract question; pilot ribbon not touched'
        self.write('ribbon', out)
        print('RIBBON', out['result'], 'pilot ribbons', len(out['pilot']))

    # ---- inventory
    def step_inventory(self):
        ew = self.load('earthworks', 'EARTHWORKS_OK')
        self.load('final_reads', 'FINAL_OK')
        sc = self.load('scene', 'SCENE_OK')
        self.load('traces', 'TRACES_OK')
        R, E = self.REQ, self.REQ['expected_scene']
        doc = {'step': 'inventory', 'status': 'INVENTORY_INCOMPLETE'}
        problems = []
        doc['tagged'] = {k: len(self.find_by_tag(self.SEC[k]['route_tag'])) for k in self.ORDER}
        for k in self.ORDER:
            if doc['tagged'][k] != self.SEC[k]['expected_counts']['new_actors']:
                problems.append(f'{k} tagged {doc["tagged"][k]}')
        allrefs = self.all_actor_refs()
        doc['all_actor_count'] = len(allrefs)
        if len(allrefs) != self.EXP['all_actors_after']:
            problems.append(f'all actors {len(allrefs)} != {self.EXP["all_actors_after"]}')
        pre = self.load('pre', 'PRE_OK')
        doc['pilot_route_tagged'] = len(self.find_by_tag(E['pilot_route_tag']))
        doc['look_counts'] = self.look_counts()
        doc['import_tagged'] = len(self.find_by_tag(R['import_tag']))
        if doc['pilot_route_tagged'] != E['pilot_route_tagged'] or doc['look_counts'] != E['look_census'] or doc['import_tagged'] != self.EXP['new_actors']:
            problems.append('pilot / look / import tag census')
        t04 = sorted({ref_of(a) for a in self.c_find_label(E['t04_label_substring'])})
        doc['t04_unchanged'] = t04 == pre['t04_actor_refs']
        if not doc['t04_unchanged']:
            problems.append('T04 Corbata actor set changed')
        new_refs = {v['actor'] for s in sc['sections'].values() for v in list(s['actors'].values()) + list(s['posts'].values())}
        doc['new_actor_refs'] = len(new_refs)
        patch_paths = {r['actor_path'] for r in ew['inspect_final_rows']}
        doc['patch_actors'] = len(patch_paths)
        if doc['patch_actors'] != self.EXP['patch_actors_after']:
            problems.append(f'patch actors {doc["patch_actors"]}')
        old_refs = set(pre['all_actor_refs'])
        doc['old_actors_lost'] = sorted(old_refs - set(allrefs))[:20]
        new_patch = {p for p in patch_paths if p not in old_refs}
        doc['unexplained_new_actors'] = sorted(set(allrefs) - old_refs - new_refs - new_patch)[:20]
        if doc['old_actors_lost'] or doc['unexplained_new_actors'] or len(new_patch) != 2 * len(self.ORDER):
            problems.append(f'actor identity: lost {len(doc["old_actors_lost"])}, unexplained {len(doc["unexplained_new_actors"])}, new patch actors {len(new_patch)}')
        meshes = [i['asset_path'] for i in R['items']]
        textures = sorted({t for s in R['sections'] for t in s['earthworks']['expected_texture_packages']})
        dirty_pkgs = sorted(set(meshes) | set(ew['dirty_packages']) | set(textures) | {R['map']['package']})
        doc['dirty'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in dirty_pkgs}
        parents = [m['object_path'].split('.')[0] for m in R['materials'].values()]
        doc['must_be_clean'] = {p: must(self.c(AT, 'is_dirty', {'asset_path': p}), 'dirty ' + p) for p in parents}
        doc['not_clean'] = [p for p, d in doc['must_be_clean'].items() if d]
        doc['save_list'] = sorted(p for p, d in doc['dirty'].items() if d)
        doc['mesh_packages_not_dirty'] = sorted(p for p in meshes if not doc['dirty'][p])
        foreign = [p for p in doc['save_list'] if not (p in meshes or p in textures or p == R['map']['package'])]
        doc['foreign_in_save_list'] = foreign
        doc['textures_dirty_all'] = all(doc['dirty'][t] for t in textures)
        if R['map']['package'] not in doc['save_list'] or foreign or doc['not_clean'] or not doc['textures_dirty_all']:
            problems.append(f'dirty list: map in list {R["map"]["package"] in doc["save_list"]}, foreign {foreign[:3]}, parents dirty {doc["not_clean"]}, textures all dirty {doc["textures_dirty_all"]}')
        doc['expected_save_list'] = R['expected_save_list']
        doc['save_list_equals_expected'] = doc['save_list'] == R['expected_save_list']
        doc['problems'] = problems
        doc['status'] = 'INVENTORY_OK' if not problems else 'INVENTORY_FAILED'
        self.write('inventory', doc)
        if problems:
            raise SystemExit('inventory mismatch: ' + '; '.join(problems))
        print('INVENTORY_OK save_list', len(doc['save_list']), 'equals expected', doc['save_list_equals_expected'], 'mesh not dirty', len(doc['mesh_packages_not_dirty']))


def C_sha(b):
    return hashlib.sha256(b).hexdigest()


STEPS = ('pre', 'probe', 'scene', 'earthworks', 'final_reads', 'traces', 'ribbon', 'inventory')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i > 0 and argv[i - 1] == '--resume-after-apply')]
    if len(pos) != 3 or pos[2] not in STEPS:
        raise SystemExit('usage: stageB_batch_g1_mcp.py <session_dir> <run_dir> <' + '|'.join(STEPS) + '> [--confirm-probe] [--resume-after-apply <case>] [--seams-only]')
    b = Batch(pos[0], pos[1], argv=argv)
    getattr(b, 'step_' + pos[2])()


if __name__ == '__main__':
    main()
