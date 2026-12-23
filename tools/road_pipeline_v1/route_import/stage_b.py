"""Data-driven MCP Stage B; each step is explicit and never saves assets.

The call transport is injectable for the offline mock. A live invocation uses
the existing s3_mcp transport and requires an already initialized MCP session.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from judging import GateError, check_actor_set, check_dirty, check_transform, compare_read, require, seam_plane, seam_vertices
from prepare import read, sha, write_new
import os

SM = 'editor_toolset.toolsets.static_mesh.StaticMeshTools'
OB = 'editor_toolset.toolsets.object.ObjectTools'
AC = 'editor_toolset.toolsets.actor.ActorTools'
SC = 'editor_toolset.toolsets.scene.SceneTools'
AT = 'editor_toolset.toolsets.asset.AssetTools'
STEPS = ('pre', 'probe', 'scene', 'earthworks', 'final_reads', 'traces', 'ribbon', 'inventory')


def unwrap(v):
    if isinstance(v, dict) and 'returnValue' in v:
        v = v['returnValue']
    if isinstance(v, str) and v[:1] in '{[':
        return json.loads(v)
    return v


def ref(v):
    return v['refPath'] if isinstance(v, dict) else str(v)


def full(path):
    return path if '.' in path.rsplit('/', 1)[-1] else path + '.' + path.rsplit('/', 1)[-1]


def xyz(v, names='xyz'):
    return [float(v[k]) for k in names] if isinstance(v, dict) else [float(x) for x in v]


def xform(v):
    return {'location': xyz(v['location']), 'rotation': xyz(v['rotation'], ('pitch', 'yaw', 'roll')),
            'scale': xyz(v['scale'])}


class StageB:
    def __init__(self, batch, run, *, batch_path=None, session=None, call_fn=None, sleep=time.sleep, mock=False):
        self.batch, self.run = batch, Path(run)
        self.req = read(self.run / 'import_request_v1.json')
        if batch_path is not None and not batch.get('post_save_derivative'):
            require(sha(batch_path) == self.req['source_batch']['sha256'],
                    'batch file differs from prepared request pin')
        self.session, self.call_fn, self.sleep, self.mock = session, call_fn, sleep, mock
        self.ops = self.req.get('operations', [])
        self.patch_only = bool(self.ops) and all(o['type'] == 'patch_actors' for o in self.ops)
        self.toolset = self.req.get('toolset') or batch.get('toolset')
        self.landscape = self.req.get('landscape_ref') or batch.get('landscape_ref')
        if self.call_fn is None:
            require(session, 'live Stage B needs --session for an initialized MCP session')
            require(self.req.get('runnable') is True, 'offline replay request is not runnable')
            from stageB_batch_g1_mcp_fixed3 import call as live_call
            require(live_call is not None, 's3_mcp transport unavailable')
            self.call_fn = live_call

    def c(self, ts, tool, args):
        ok, data = self.call_fn(self.session or 'MOCK', ts, tool, args)
        require(ok, f'{tool} failed: {str(data)[:500]}')
        value = unwrap(data)
        require(value is not False or tool in ('is_dirty', 'exists'), f'{tool} returned False')
        return value

    def path(self, step):
        return self.run / f'stageB_{step}.json'

    def prior(self, step, status=None):
        p = self.path(step)
        require(p.is_file(), f'{step} record missing')
        d = read(p)
        if status:
            require(d.get('status') == status, f'{step} status {d.get("status")} != {status}')
        return d

    def save(self, step, data):
        write_new(self.path(step), data)
        return data

    def run_step(self, step, *, confirm_probe=False):
        require(step in STEPS, f'unknown Stage B step {step}')
        require(not self.path(step).exists(), f'{step} already ran in this run folder')
        predecessor = {'probe': 'pre', 'scene': 'probe', 'earthworks': 'scene', 'final_reads': 'earthworks',
                       'traces': 'final_reads', 'ribbon': 'traces', 'inventory': 'ribbon'}
        if step in predecessor:
            self.prior(predecessor[step], predecessor[step].upper() + '_OK')
        if step == 'scene':
            require(confirm_probe, 'scene requires --confirm-probe after probe inspection')
        out = getattr(self, 'step_' + step)()
        return self.save(step, out)

    def find(self, *, label='', tag=''):
        rows = self.c(SC, 'find_actors', {'name': label, 'tag': tag, 'collision_channels': []}) or []
        return sorted(ref(r) for r in rows)

    def actor(self, actor_ref):
        a = {'refPath': actor_ref}
        tr = self.c(AC, 'get_actor_transform', {'actor': a})
        props = self.c(OB, 'get_properties', {'instance': {'refPath': actor_ref + '.StaticMeshComponent0'},
                                             'properties': ['StaticMesh', 'OverrideMaterials', 'BodyInstance', 'Mobility', 'CastShadow']})
        props = {k.lower(): v for k, v in props.items()}
        body = {k.lower(): v for k, v in (props.get('bodyinstance') or {}).items()}
        folder = self.c(OB, 'get_properties', {'instance': a, 'properties': ['FolderPath']})
        folder = next(iter(folder.values())) if isinstance(folder, dict) and len(folder) == 1 else folder
        return {'ref': actor_ref, 'label': self.c(AC, 'get_label', {'actor': a}),
                'tags': sorted(self.c(AC, 'get_tags', {'actor': a})), 'transform': xform(tr),
                'mesh': ref(props.get('staticmesh')) if props.get('staticmesh') else None,
                'materials': [ref(x) for x in (props.get('overridematerials') or [])],
                'folder': str(folder), 'collision_profile': body.get('collisionprofilename'),
                'collision_enabled': str(body.get('collisionenabled')),
                'mobility': props.get('mobility'), 'cast_shadow': props.get('castshadow')}

    def select_actor(self, row):
        refs = self.find(label=row['label'])
        matches = [r for r in refs if self.c(AC, 'get_label', {'actor': {'refPath': r}}) == row['label']]
        require(len(matches) == 1, f'{row["label"]}: expected exactly one actor, found {len(matches)}')
        return self.actor(matches[0])

    def check_actor_before(self, row, state):
        name = row['label']
        require(state['mesh'] == row['old_mesh'], f'{name}: old mesh differs: {state["mesh"]}')
        require(state['materials'] == row['old_materials'], f'{name}: old materials differ: {state["materials"]}')
        require(state['tags'] == sorted(row.get('old_tags', row['tags'])), f'{name}: tags differ')
        require(row['folder'] in state['folder'], f'{name}: folder differs: {state["folder"]}')
        check_transform(state['transform'], row['transform'], location_tol=self.req['tolerances']['location_cm'],
                        scale_tol=self.req['tolerances']['scale'])

    def step_pre(self):
        map_pin = self.req['map']
        if not self.mock:
            require(sha(map_pin['path']) == map_pin['sha256'], 'map SHA differs from batch pin')
        level = self.c(SC, 'get_current_level', {})
        require(map_pin['package'] in str(level), f'wrong current level {level}')
        require(self.c(AT, 'is_dirty', {'asset_path': map_pin['package']}) is False, 'map dirty before authoring')
        expected_count = self.batch.get('actors_before') or self.req.get('expected_counts', {}).get('all_actors_before')
        counts = []
        for _ in range(int(self.batch.get('actor_load_polls', 20))):
            counts.append(len(self.find()))
            if len(counts) >= 2 and counts[-1] == counts[-2] and (expected_count is None or counts[-1] == expected_count):
                break
            self.sleep(float(self.batch.get('actor_load_sleep_s', 15)))
        require(len(counts) >= 2 and counts[-1] == counts[-2] and (expected_count is None or counts[-1] == expected_count),
                f'actor load incomplete: polls {counts}')
        for it in self.req['items']:
            t = self.c(SM, 'get_triangle_count', {'mesh': {'refPath': it['object_path']}})
            require(t == it['expected_triangles'], f'{it["asset_path"]}: triangles {t} != {it["expected_triangles"]}')
            require(self.c(AT, 'is_dirty', {'asset_path': it['asset_path']}) is False, f'{it["asset_path"]}: dirty before scene')
        mat_paths = {full(v['object_path']) for v in self.req.get('materials', {}).values() if isinstance(v, dict) and 'object_path' in v}
        if self.patch_only:
            mat_paths |= {m for row in self.req['actor_patches'] for m in row['new_materials']}
        for path in sorted(mat_paths):
            require(self.c(AT, 'exists', {'path': path.split('.')[0]}) is True, f'material missing {path}')
            require(self.c(AT, 'is_dirty', {'asset_path': path.split('.')[0]}) is False,
                    f'material dirty before authoring {path}')
        before = {}
        if self.patch_only:
            for row in self.req['actor_patches']:
                st = self.select_actor(row)
                self.check_actor_before(row, st)
                before[row['label']] = st
            patch_rows = (self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
                          if self.toolset and self.landscape else None)
            for row in self.req['actor_moves']:
                st = self.select_actor(row)
                check_transform(st['transform'], row['before'], location_tol=self.req['tolerances']['location_cm'],
                                scale_tol=self.req['tolerances']['scale'])
                before[row['label']] = st
        else:
            require(self.toolset and self.landscape, 'earthworks toolset/landscape ref missing')
            rows = self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
            priorities = [r['priority'] for r in rows]
            require(len(priorities) == len(set(priorities)), 'duplicate live earthworks priority')
            for op in self.ops:
                if op['type'] == 'replace_case':
                    require(any(r['case'] == op['case'] for r in rows), f'{op["case"]}: replacement case absent')
                else:
                    require(not any(r['case'] == op['case'] for r in rows), f'{op["case"]}: new case already present')
            for it in self.req['items']:
                if it.get('old_object_path'):
                    st = self.select_actor(it)
                    require(st['mesh'] == it['old_object_path'], f'{it["label"]}: old mesh differs')
                    require(st['tags'] == sorted(it['old_tags']), f'{it["label"]}: old tags differ')
                    sec = next(s for s in self.req['sections'] if s['key'] == it['section'])
                    require(sec['actor_folder'] in st['folder'], f'{it["label"]}: old folder differs')
                    check_transform(st['transform'], {'location': it['actor_location_ue_cm'],
                                  'rotation': [0, 0, 0], 'scale': [1, 1, 1]},
                                  location_tol=self.req['tolerances']['location_cm'], scale_tol=self.req['tolerances']['scale'])
                    before[it['label']] = st
            seam = self.batch.get('seam_evidence')
            if seam:
                sv = read(seam['vertices'])
                raw = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape},
                                                                      'queryJson': sv['query_json']})
                seam_before = [s.get('z_cm') for s in raw['samples']]
            else:
                seam_before = None
        result = {'status': 'PRE_OK', 'actor_count_polls': counts, 'actors': before, 'map_sha256': map_pin['sha256']}
        if not self.patch_only:
            result['seam_z_before'] = seam_before
            result['earthworks_rows_before'] = rows
        else:
            result['earthworks_rows_before'] = patch_rows
        return result

    def patch_order(self):
        return self.req.get('actor_patches', [])

    def step_probe(self):
        if self.patch_only:
            rows = self.patch_order()[:1]
            results = [self.apply_actor_patch(r) for r in rows]
            return {'status': 'PROBE_OK', 'patched': results, 'stop_for_review': True}
        # The first item of every distinct kind is a probe, preserving one-kind coverage.
        seen, results = set(), []
        for it in self.req['items']:
            if it['kind'] not in seen and it['kind'] != 'post':
                seen.add(it['kind'])
                results.append(self.spawn_section_item(it))
        require(results, 'no section mesh probes')
        return {'status': 'PROBE_OK', 'probed': results, 'kinds': sorted(seen), 'stop_for_review': True}

    def apply_actor_patch(self, row):
        pre = self.prior('pre', 'PRE_OK')['actors'][row['label']]
        old = pre['ref']
        if row['old_mesh'] == row['new_mesh']:
            target = old
        else:
            require(row.get('asset'), f'{row["label"]}: new mesh asset absent')
            asset = row['asset']
            mesh_ref = {'refPath': asset['object_path']}
            bounds = self.c(SM, 'get_bounds', {'mesh': mesh_ref})
            dev = max(abs(bounds[side][axis] - asset['expected_bounds_ue_cm'][side][n])
                      for side in ('min', 'max') for n, axis in enumerate('xyz'))
            require(dev <= self.req['tolerances']['bounds_cm'], f'{row["label"]}: mesh bounds dev {dev}')
            old_body = {'refPath': row['old_mesh'] + ':BodySetup_0'}
            old_setup = self.c(OB, 'get_properties', {'instance': old_body,
                                                     'properties': ['CollisionTraceFlag', 'bDoubleSidedGeometry']})
            self.c(SM, 'remove_collisions', {'mesh': mesh_ref})
            new_body = {'refPath': row['new_mesh'] + ':BodySetup_0'}
            self.c(OB, 'set_properties', {'instance': new_body, 'values': json.dumps(old_setup)})
            new_setup = self.c(OB, 'get_properties', {'instance': new_body,
                                                     'properties': ['CollisionTraceFlag', 'bDoubleSidedGeometry']})
            require(new_setup == old_setup, f'{row["label"]}: mesh body setup differs')
            self.c(SC, 'remove_from_scene', {'actor': {'refPath': old}})
            target = ref(self.c(SC, 'add_to_scene_from_asset', {'asset_path': row['asset']['asset_path'], 'name': row['label'],
                'xform': {'location': dict(zip('xyz', row['transform']['location'])),
                          'rotation': dict(zip(('pitch', 'yaw', 'roll'), row['transform']['rotation'])),
                          'scale': dict(zip('xyz', row['transform']['scale']))}, 'snap_to_ground': False}))
            self.c(AC, 'set_actor_transform', {'actor': {'refPath': target}, 'xform': {
                'location': dict(zip('xyz', row['transform']['location'])),
                'rotation': dict(zip(('pitch', 'yaw', 'roll'), row['transform']['rotation'])),
                'scale': dict(zip('xyz', row['transform']['scale']))}, 'worldspace': True})
            self.c(AC, 'set_label', {'actor': {'refPath': target}, 'label': row['label']})
            self.c(SC, 'set_actor_folder', {'actor': {'refPath': target}, 'folder_path': row['folder']})
            for tag in row['tags']:
                self.c(AC, 'add_tag', {'actor': {'refPath': target}, 'tag': tag})
        component = {'refPath': target + '.StaticMeshComponent0'}
        props = {'OverrideMaterials': [{'refPath': m} for m in row['new_materials']],
                 'BodyInstance': {'CollisionProfileName': pre['collision_profile']},
                 'Mobility': pre['mobility'], 'CastShadow': pre['cast_shadow']}
        self.c(OB, 'set_properties', {'instance': component, 'values': json.dumps(props)})
        self.c(OB, 'set_properties', {'instance': component, 'values': json.dumps({'BodyInstance': {'CollisionEnabled': pre['collision_enabled']}})})
        post = self.actor(target)
        require(post['mesh'] == row['new_mesh'] and post['materials'] == row['new_materials'],
                f'{row["label"]}: mesh/material readback differs')
        require(post['tags'] == sorted(row['tags']) and row['folder'] in post['folder'], f'{row["label"]}: tags/folder readback differs')
        check_transform(post['transform'], row['transform'], location_tol=self.req['tolerances']['location_cm'],
                        scale_tol=self.req['tolerances']['scale'])
        require(post['collision_profile'] == pre['collision_profile'] and post['collision_enabled'] == pre['collision_enabled']
                and post['mobility'] == pre['mobility'] and post['cast_shadow'] == pre['cast_shadow'],
                f'{row["label"]}: component state differs')
        return {'label': row['label'], 'old_ref': old, 'new_ref': target, 'mesh': post['mesh'], 'materials': post['materials']}

    def step_scene(self):
        if self.patch_only:
            patched = [self.apply_actor_patch(r) for r in self.patch_order()[1:]]
            moved = []
            for row in self.req['actor_moves']:
                state = self.prior('pre', 'PRE_OK')['actors'][row['label']]
                target = state['ref']
                after = row['after']
                self.c(AC, 'set_actor_transform', {'actor': {'refPath': target}, 'xform': {
                    'location': dict(zip('xyz', after['location'])),
                    'rotation': dict(zip(('pitch', 'yaw', 'roll'), after['rotation'])),
                    'scale': dict(zip('xyz', after['scale']))}, 'worldspace': True})
                got = self.actor(target)
                check_transform(got['transform'], after, location_tol=self.req['tolerances']['location_cm'],
                                scale_tol=self.req['tolerances']['scale'])
                for key in ('mesh', 'materials', 'tags', 'folder', 'collision_profile', 'collision_enabled', 'mobility', 'cast_shadow'):
                    require(got[key] == state[key], f'{row["label"]}: {key} changed while moving')
                moved.append({'label': row['label'], 'ref': target, 'transform': got['transform']})
            return {'status': 'SCENE_OK', 'patched': patched, 'moved': moved}
        probed = {(r['section'], r['item']) for r in self.prior('probe', 'PROBE_OK')['probed']}
        spawned = [self.spawn_section_item(it) for it in self.req['items']
                   if (it['section'], it['id']) not in probed and it['kind'] != 'post']
        posts = []
        for post in self.req.get('post_instances', []):
            item = next(i for i in self.req['items'] if i['section'] == post['section'] and i['id'] == post['item'])
            posts.append(self.spawn_section_item(item, post=post))
        return {'status': 'SCENE_OK', 'spawned': spawned, 'posts': len(posts)}

    def spawn_section_item(self, it, *, post=None):
        # Mesh setup and slot mapping are derived from the request, never the section name.
        policy = self.req['collision'][it['kind']]
        mesh = {'refPath': it['object_path']}
        bounds = self.c(SM, 'get_bounds', {'mesh': mesh})
        deviations = [abs(bounds[side][axis] - it['expected_bounds_ue_cm'][side][n])
                      for side in ('min', 'max') for n, axis in enumerate('xyz')]
        require(max(deviations) <= self.req['tolerances']['bounds_cm'], f'{it["id"]}: mesh bounds dev {max(deviations)}')
        self.c(SM, 'remove_collisions', {'mesh': mesh})
        if policy.get('trace_flag'):
            body = {'refPath': it['object_path'] + ':BodySetup_0'}
            self.c(OB, 'set_properties', {'instance': body, 'values': json.dumps({'CollisionTraceFlag': policy['trace_flag'],
                                        'bDoubleSidedGeometry': bool(policy.get('double_sided', False))})})
            got = self.c(OB, 'get_properties', {'instance': body, 'properties': ['CollisionTraceFlag']})
            require(policy['trace_flag'] in json.dumps(got), f'{it["id"]}: trace flag readback differs')
        mats = self.expected_materials(it)
        label = post['label'] if post else it['label']
        location = post['location_ue_cm'] if post else it['actor_location_ue_cm']
        scale = post['scale'] if post else [1, 1, 1]
        tags = post['tags'] if post else it['tags']
        section = next(s for s in self.req['sections'] if s['key'] == it['section'])
        if it.get('old_object_path') and post is None:
            old = self.prior('pre', 'PRE_OK')['actors'][it['label']]
            location = old['transform']['location']
            scale = old['transform']['scale']
            self.c(SC, 'remove_from_scene', {'actor': {'refPath': old['ref']}})
        actor_ref = ref(self.c(SC, 'add_to_scene_from_asset', {'asset_path': it['asset_path'], 'name': label,
                         'xform': {'location': dict(zip('xyz', location)), 'rotation': {'pitch': 0, 'yaw': 0, 'roll': 0},
                                   'scale': dict(zip('xyz', scale))}, 'snap_to_ground': False}))
        actor = {'refPath': actor_ref}
        self.c(AC, 'set_label', {'actor': actor, 'label': label})
        self.c(SC, 'set_actor_folder', {'actor': actor, 'folder_path': section['actor_folder']})
        component = {'refPath': actor_ref + '.StaticMeshComponent0'}
        self.c(OB, 'set_properties', {'instance': component, 'values': json.dumps({'OverrideMaterials': [{'refPath': m} for m in mats],
                 'BodyInstance': {'CollisionProfileName': policy['profile']}, 'Mobility': 'Static', 'CastShadow': policy.get('cast_shadow', True)})})
        self.c(OB, 'set_properties', {'instance': component, 'values': json.dumps({'BodyInstance': {'CollisionEnabled': policy['enabled']}})})
        for tag in tags:
            self.c(AC, 'add_tag', {'actor': actor, 'tag': tag})
        state = self.actor(actor_ref)
        check_transform(state['transform'], {'location': location, 'rotation': [0, 0, 0], 'scale': scale},
                        location_tol=self.req['tolerances']['location_cm'], scale_tol=self.req['tolerances']['scale'])
        require(state['mesh'] == it['object_path'] and state['materials'] == mats and set(tags) <= set(state['tags']),
                f'{label}: spawn readback differs')
        if it['kind'] != 'edge_lines':
            require(state['collision_enabled'] == policy['enabled'], f'{label}: collision readback differs')
        return {'section': it['section'], 'item': it['id'], 'kind': it['kind'], 'label': label, 'ref': actor_ref}

    def expected_materials(self, it):
        slots = self.c(SM, 'get_material_slots', {'mesh': {'refPath': it['object_path']}})
        mapping = it['materials']
        if mapping['mode'] == 'all':
            return [full(self.req['materials'][mapping['map']]['object_path']) for _ in slots]
        mats = []
        for name in slots:
            matched = {v for hint, v in mapping['map'].items() if hint.lower() in str(name).lower()}
            require(len(matched) == 1, f'{it["id"]}: ambiguous material slot {name}')
            mats.append(full(self.req['materials'][matched.pop()]['object_path']))
        return mats

    def step_earthworks(self):
        if self.patch_only:
            before = self.prior('pre', 'PRE_OK')['earthworks_rows_before']
            if before is not None:
                after = self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
                require(after == before, 'actor patch changed earthworks rows')
            return {'status': 'EARTHWORKS_OK', 'applied': 0, 'earthworks_rows_unchanged': before is not None}
        require(self.toolset and self.landscape, 'earthworks toolset/landscape ref missing')
        cases = {}
        prior_rows = self.prior('pre', 'PRE_OK')['earthworks_rows_before']
        for case in self.req['apply_order']:
            sec = next(s for s in self.req['sections'] if s['case'] == case)
            z_before = {}
            for name, pin in sec['reads'].items():
                doc = read(pin['path'])
                raw = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape}, 'queryJson': doc['query_json']})
                z_before[name] = [s.get('z_cm') for s in raw['samples']]
                if sec.get('replace') and doc.get('reference') == 'pre_patch_landscape':
                    sources = self.batch.get('pre_patch_baseline')
                    path = sources.get(case) if isinstance(sources, dict) else sources
                    require(path and Path(path).is_file(), f'{case}: pinned pre-patch baseline missing')
                    historical = read(path)['sets'].get(name)
                    require(historical and len(historical['z_cm']) == len(z_before[name]),
                            f'{case}/{name}: baseline count mismatch')
                    z_before[name] = [old if old is not None else live
                                      for old, live in zip(historical['z_cm'], z_before[name])]
            spec = sec['earthworks']['spec_text']
            parsed = json.loads(spec)
            require(parsed.get('adopt_existing') == sec['earthworks']['adopt_existing'], f'{case}: adopt_existing differs')
            result = self.c(self.toolset, 'ApplyConformPatch', {'landscape': {'refPath': self.landscape}, 'specJson': spec})
            want_replace = sum(r.get('case') == case for r in self.prior('pre', 'PRE_OK')['earthworks_rows_before'])
            declared = self.batch.get('replaced_actors', {}).get(case)
            if declared is not None:
                require(int(declared) == want_replace, f'{case}: declared replaced_actors {declared} != live rows {want_replace}')
            require(result.get('ok') is True and result.get('saved') is False and result.get('case') == case
                    and result.get('replaced_actors') == want_replace and result.get('full_update_forced') is False,
                    f'{case}: apply readback differs: {result}')
            require(result.get('spec_sha256') == sec['earthworks']['spec_sha256'], f'{case}: apply spec SHA differs')
            expected_dirty = {self.req['map']['package']} | set(sec['earthworks']['expected_texture_packages'])
            require(set(result.get('dirty_packages', [])) == expected_dirty,
                    f'{case}: apply dirty list differs: {result.get("dirty_packages")}')
            require(len(result.get('patches', [])) == len(parsed['patches']), f'{case}: patch output count differs')
            rows = self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
            mine = [r for r in rows if r.get('case') == case]
            require(sorted(r['priority'] for r in mine) == sorted(sec['earthworks']['priorities']), f'{case}: priority readback differs')
            require(all(r.get('spec_sha256') == sec['earthworks']['spec_sha256'] and r.get('enabled') is True for r in mine),
                    f'{case}: spec SHA/enabled patch row readback differs')
            unaffected_before = sorted((r for r in prior_rows if r.get('case') != case), key=lambda r: r['actor_path'])
            unaffected_after = sorted((r for r in rows if r.get('case') != case), key=lambda r: r['actor_path'])
            require(unaffected_after == unaffected_before, f'{case}: earlier earthworks rows changed')
            prior_rows = rows
            reads = {}
            for name, pin in sec['reads'].items():
                doc = read(pin['path'])
                raw = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape}, 'queryJson': doc['query_json']})
                values = [s.get('z_cm') for s in raw['samples']]
                verdict = compare_read(doc, values, z_before[name])
                require(verdict['pass'], f'{case}/{name}: read max {verdict["max_dev_cm"]} over {verdict["over_tolerance"]}')
                reads[name] = verdict
            cases[case] = {'apply': result, 'reads': reads, 'z_before': z_before}
        return {'status': 'EARTHWORKS_OK', 'cases': cases}

    def step_final_reads(self):
        if self.patch_only:
            return {'status': 'FINAL_READS_OK', 'sets': 0}
        before = self.prior('earthworks', 'EARTHWORKS_OK')['cases']
        count = 0
        for sec in self.req['sections']:
            case = sec['case']
            for name, pin in sec['reads'].items():
                doc = read(pin['path'])
                raw = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape}, 'queryJson': doc['query_json']})
                verdict = compare_read(doc, [s.get('z_cm') for s in raw['samples']], before[case]['z_before'][name])
                require(verdict['pass'], f'{case}/{name}: final read max {verdict["max_dev_cm"]} over {verdict["over_tolerance"]}')
                count += 1
        seam = self.batch.get('seam_evidence')
        require(seam, 'seam evidence pins missing')
        sv, cls = read(seam['vertices']), read(seam['class'])
        raw = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape}, 'queryJson': sv['query_json']})
        z = [s.get('z_cm') for s in raw['samples']]
        base = self.prior('pre', 'PRE_OK').get('seam_z_before')
        require(base is not None, 'seam z_before missing')
        verdict = seam_vertices(z, sv, cls, base, allow_invalid_old_baseline=bool(seam.get('allow_invalid_old_baseline')))
        require(verdict['pass'], f'seam vertices failed: {verdict["fails"][:10]}')
        return {'status': 'FINAL_READS_OK', 'sets': count, 'vertices': verdict['n'], 'one_step': verdict['one_step']}

    def step_traces(self):
        if self.patch_only:
            return {'status': 'TRACES_OK', 'planes': {}, 'centreline': {}}
        seam = self.batch['seam_evidence']
        plan, proof = read(seam['traces']), read(seam['ring_proof'])
        centreline = {}
        for sec in self.req['sections']:
            exp = read(sec['traces']['expected_z']['path'])['samples']
            judged, missing, over, maximum = 0, [], [], 0.0
            for sample_id, sample in exp.items():
                if sample['role'] != 'CENTRELINE':
                    continue
                expected = max(p['z_cm'] for p in sample['expected'])
                x, y = sample['ue_cm_xy']
                dist = self.c(SC, 'trace_world', {'start': {'x': x, 'y': y, 'z': expected + 50},
                                                  'end': {'x': x, 'y': y, 'z': expected - 50}})
                if dist is None:
                    missing.append(sample_id)
                    continue
                deviation = abs(expected + 50 - dist - expected)
                maximum = max(maximum, deviation)
                judged += 1
                if deviation > plan['tolerance_cm']:
                    over.append((sample_id, deviation))
            require(judged and not missing and not over,
                    f'{sec["key"]}: centreline judged {judged} missing {len(missing)} over {len(over)} max {maximum:.4f} cm')
            centreline[sec['key']] = {'judged': judged, 'missing': 0, 'over': 0, 'max_abs_err_cm': round(maximum, 4)}
        planes = {}
        for plane in plan['planes']:
            hits = []
            for s in plane['samples']:
                if s['z_expected_cm'] is None:
                    hits.append(None)
                    continue
                start_z = s['z_expected_cm'] + 50.0
                dist = self.c(SC, 'trace_world', {'start': {'x': s['xy'][0], 'y': s['xy'][1], 'z': start_z},
                                                  'end': {'x': s['xy'][0], 'y': s['xy'][1], 'z': start_z-1000.0},
                                                  'channel': 'Visibility'})
                hits.append(None if dist is None else start_z - dist)
            verdict = seam_plane(plane['samples'], hits, tolerance_cm=plan['tolerance_cm'],
                                 step_tolerance_cm=plan['seam_step_tolerance_cm'], ring_ok=proof['planes'][plane['name']]['ok'])
            require(verdict['pass'], f'{plane["name"]}: seam trace missing {len(verdict["missing"])} over {len(verdict["over"])} step {len(verdict["step_over"])}')
            planes[plane['name']] = {'judged': verdict['judged'], 'crack': verdict['crack']}
        return {'status': 'TRACES_OK', 'planes': planes, 'centreline': centreline}

    def step_ribbon(self):
        if self.patch_only:
            return {'status': 'RIBBON_OK', 'ribbons': 0}
        ribbons = [i for i in self.req['items'] if i['kind'] == 'edge_lines']
        for it in ribbons:
            body = self.c(OB, 'get_properties', {'instance': {'refPath': it['object_path'] + ':BodySetup_0'},
                                                 'properties': ['CollisionTraceFlag']})
            require(self.req['collision']['edge_lines']['trace_flag'] in json.dumps(body), f'{it["id"]}: ribbon trace flag differs')
        plan = read(self.batch['seam_evidence']['traces'])
        probes = {}
        for key, probe in plan.get('ribbon_probe', {}).items():
            x, y = probe['xy']
            expected = probe['z_pavement_cm']
            dist = self.c(SC, 'trace_world', {'start': {'x': x, 'y': y, 'z': expected + 50},
                                              'end': {'x': x, 'y': y, 'z': expected - 50}})
            require(dist is not None, f'{key}: ribbon top trace missed pavement')
            hit = expected + 50 - dist
            delta = hit - expected
            require(abs(delta) <= plan['tolerance_cm'], f'{key}: ribbon blocks pavement by {delta:.4f} cm')
            probes[key] = {'pavement_delta_cm': round(delta, 4)}
        require(probes or not ribbons, 'edge-line ribbon has no top-to-pavement proof')
        return {'status': 'RIBBON_OK', 'ribbons': len(ribbons), 'pavement_probes': probes}

    def step_inventory(self):
        expected = self.req['expected_save_list']
        actual = {p: self.c(AT, 'is_dirty', {'asset_path': p}) for p in expected}
        # A complete dirty census needs a pinned universe from the batch, so an
        # unexpected package cannot be hidden by querying only the save list.
        universe = self.batch.get('dirty_universe')
        require(universe and set(expected) <= set(universe), 'dirty_universe must include every save package')
        for p in universe:
            if p not in actual:
                actual[p] = self.c(AT, 'is_dirty', {'asset_path': p})
        count = check_dirty(actual, expected)
        if self.patch_only:
            labels = [r['label'] for r in self.req['actor_patches']] + [r['label'] for r in self.req['actor_moves']]
            check_actor_set([self.select_actor({'label': label})['label'] for label in labels], labels)
        return {'status': 'INVENTORY_OK', 'dirty_packages': count, 'dirty': actual,
                'save_list': expected, 'actor_count': len(self.find())}

    def post_check(self):
        """Fresh read-only session check; the mock caller emulates a save by clearing dirty state."""
        self.prior('inventory', 'INVENTORY_OK')
        after = self.batch.get('map_after')
        if not self.mock:
            require(after and after.get('sha256') and after.get('path'), 'saved map-after pin missing')
            require(sha(after['path']) == after['sha256'], 'saved map SHA differs from after pin')
            require(after['sha256'] != self.req['map']['sha256'], 'saved map SHA equals pre-import map')
            receipt = self.batch.get('save_receipt')
            require(receipt and Path(receipt).is_file(), 'save receipt missing')
            saved = read(receipt)
            require(not saved.get('missing') and not saved.get('still_dirty'), 'save receipt is incomplete')
        level = self.c(SC, 'get_current_level', {})
        require(self.req['map']['package'] in str(level), f'wrong current level {level}')
        universe = self.batch.get('dirty_universe')
        require(universe, 'dirty_universe missing')
        dirty = {p: self.c(AT, 'is_dirty', {'asset_path': p}) for p in universe}
        require(not any(dirty.values()), f'post-save packages remain dirty: {[p for p, v in dirty.items() if v]}')
        checked = 0
        if self.patch_only:
            for row in self.req['actor_patches']:
                state = self.select_actor(row)
                require(state['mesh'] == row['new_mesh'] and state['materials'] == row['new_materials'],
                        f'{row["label"]}: post-save mesh/material differs')
                require(state['tags'] == sorted(row['tags']) and row['folder'] in state['folder'],
                        f'{row["label"]}: post-save tags/folder differs')
                check_transform(state['transform'], row['transform'], location_tol=self.req['tolerances']['location_cm'],
                                scale_tol=self.req['tolerances']['scale'])
                checked += 1
            before_rows = self.prior('pre', 'PRE_OK')['earthworks_rows_before']
            if before_rows is not None:
                now_rows = self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
                require(now_rows == before_rows, 'post-save earthworks rows changed during actor patch')
            for row in self.req['actor_moves']:
                state = self.select_actor(row)
                check_transform(state['transform'], row['after'], location_tol=self.req['tolerances']['location_cm'],
                                scale_tol=self.req['tolerances']['scale'])
                checked += 1
        else:
            final = self.prior('final_reads', 'FINAL_READS_OK')
            for item in self.req['items']:
                if item['kind'] == 'post':
                    continue
                state = self.select_actor(item)
                section = next(s for s in self.req['sections'] if s['key'] == item['section'])
                require(state['mesh'] == item['object_path'] and set(item['tags']) <= set(state['tags'])
                        and state['materials'] == self.expected_materials(item)
                        and section['actor_folder'] in state['folder'],
                        f'{item["label"]}: post-save mesh/tags/materials/folder differ')
                if item['kind'] != 'edge_lines':
                    require(state['collision_enabled'] == self.req['collision'][item['kind']]['enabled'],
                            f'{item["label"]}: post-save collision differs')
                checked += 1
            for post in self.req['post_instances']:
                state = self.select_actor(post)
                item = next(i for i in self.req['items'] if i['section'] == post['section'] and i['id'] == post['item'])
                require(state['mesh'] == item['object_path'] and set(post['tags']) <= set(state['tags'])
                        and state['materials'] == self.expected_materials(item),
                        f'{post["label"]}: post-save mesh/tags/materials differ')
                check_transform(state['transform'], {'location': post['location_ue_cm'], 'rotation': [0, 0, 0],
                                                    'scale': post['scale']}, location_tol=self.req['tolerances']['location_cm'],
                                scale_tol=self.req['tolerances']['scale'])
                checked += 1
            rows = self.c(self.toolset, 'InspectEarthworks', {'landscape': {'refPath': self.landscape}})['yacs_patch_actors']
            for sec in self.req['sections']:
                mine = [r for r in rows if r['case'] == sec['case']]
                require(sorted(r['priority'] for r in mine) == sorted(sec['earthworks']['priorities'])
                        and all(r['spec_sha256'] == sec['earthworks']['spec_sha256'] for r in mine),
                        f'{sec["case"]}: post-save earthworks rows differ')
            before = self.prior('earthworks', 'EARTHWORKS_OK')['cases']
            fresh_sets = 0
            for sec in self.req['sections']:
                for name, pin in sec['reads'].items():
                    source = read(pin['path'])
                    response = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape},
                                                                             'queryJson': source['query_json']})
                    verdict = compare_read(source, [s.get('z_cm') for s in response['samples']],
                                           before[sec['case']]['z_before'][name])
                    require(verdict['pass'], f'{sec["case"]}/{name}: post-save read over {verdict["over_tolerance"]}')
                    fresh_sets += 1
            seam = self.batch['seam_evidence']
            vertices, classes = read(seam['vertices']), read(seam['class'])
            response = self.c(self.toolset, 'ReadLandscapeHeights', {'landscape': {'refPath': self.landscape},
                                                                      'queryJson': vertices['query_json']})
            vertex = seam_vertices([s.get('z_cm') for s in response['samples']], vertices, classes,
                                   self.prior('pre', 'PRE_OK')['seam_z_before'],
                                   allow_invalid_old_baseline=bool(seam.get('allow_invalid_old_baseline')))
            require(vertex['pass'], f'post-save seam vertices failed: {vertex["fails"][:10]}')
            ribbon = self.step_ribbon()
            require(final['sets'] > 0 and final['vertices'] > 0, 'final read record empty')
        result = {'status': 'MOCK_POST_CHECK_PASS' if self.mock else 'LIVE_POST_CHECK_PASS',
                'read_only': True, 'actors_checked': checked, 'dirty_checked': len(universe),
                'map_after_sha256': after['sha256'] if after else None,
                'save_receipt_verified': not self.mock}
        if not self.patch_only:
            result['fresh_read_sets'] = fresh_sets
            result['fresh_seam_vertices'] = vertex['n']
            result['fresh_ribbon_probes'] = len(ribbon['pavement_probes'])
        return result
