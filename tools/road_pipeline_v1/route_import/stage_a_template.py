"""G1c COPY of stageA_batch_g1_ue.py (DIFF_stageA_g1_to_g1c.txt): adds the ribbon no-collision fix (ribbon_fix_v1/RECEIPT_ribbon_nocollision.md) for every edge_lines item, in memory
before the first save: StaticMeshEditorSubsystem.remove_collisions + body_setup.collision_trace_flag = CTF_USE_SIMPLE_AS_COMPLEX, read back, geometry unchanged. Nothing else changed.
Stage A of the batch G1 import (P3-02 + P5-08 + P5-07), issue #365, M3: import the generator OBJs and save them as NEW mesh packages. PACKAGES ONLY.

Template: prepare_batch_import.py writes a pinned copy with __RUN_DIR__ filled in (<run>/stage_a/stageA_batch_g1_ue_run.py). Runs under
Start-YacsUeOneShot.ps1 (Entry map, offscreen, memory guard). The consumer map is NEVER loaded and NEVER saved. NOT RUN, UNTESTED against UE at the time of writing.

Exact pattern of import_v1/stage_a_import_meshes_tpl.py (pilot stage A, proven in run_r3 and r4): FbxFactory, FBXIT_STATIC_MESH, no materials, no textures,
combine_meshes, FBXNIM_IMPORT_NORMALS for OBJs that carry vn (edge lines, lips). Differences, all additive:
  - the items of the three sections come from one request (REQ['items'], each with 'section'); every asset lands in its own new folder
    /Game/Generated/YACS/Route_P3_02_v6/Meshes, Route_P5_08_v4/Meshes, Route_P5_07_v2/Meshes (asset paths come from the request);
  - READ-ONLY pre check that the 6 materials of the request exist (EditorAssetLibrary.does_asset_exist) before anything is imported;
  - the kerb OBJs are the converted copies (cm, local to an actor location) written by prepare_section_import.py; their usemtl groups (kerb / crest / face)
    become the slots recorded in STATE['items'][...]['slots'] (names are UNVERIFIED until this run: stage B reads them again and refuses on an unexpected name);
  - all items are imported and verified in memory first (triangles equal, bounds within 0.05 cm, one LOD), then saved section by section; a failure after
    section k leaves the packages of the sections before it on disk (rollback_batch_g1.py quarantines the three folders by path).
"""
import datetime
import hashlib
import json
import sys
import traceback
from pathlib import Path

import unreal

RUN_DIR = Path('__RUN_DIR__')
RUN = RUN_DIR / 'stage_a'
SPEC = json.loads((RUN / 'spec.json').read_text(encoding='utf-8'))
REQ = json.loads((RUN_DIR / 'import_request_v1.json').read_text(encoding='utf-8'))
import os
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence
sys.path.insert(0, str(WORK / 'memory-guard-20261031'))
import yacs_memory_guard as guard  # noqa: E402

OUT = RUN / 'result.json'
assert not OUT.exists(), 'Preserve earlier run'
BOUNDS_TOL_CM = float(REQ['tolerances']['bounds_cm'])
FLAGS = (('automated_import_should_detect_type', False), ('import_mesh', True), ('import_as_skeletal', False),
         ('import_materials', False), ('import_textures', False), ('import_animations', False))
STATE = dict(status='STARTED', utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
             engine=unreal.SystemLibrary.get_engine_version(), command_line=unreal.SystemLibrary.get_command_line(),
             computer_use=False, quality_reduction=False, map_loaded=False, map_save_called_by_script=False,
             console_variable_set_by_script=False, phases=[], items={}, saved={}, normals_mode={}, materials_exist={}, saved_sections=[])
control = dict(busy=False, done=False, handle=None)
meshes = {}


def store():
    OUT.write_text(json.dumps(STATE, indent=2, default=str) + '\n', encoding='utf-8')


def sha_file(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def checkpoint(phase):
    state = guard.checkpoint(SPEC['abort_flag_path'], phase)
    state['utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    STATE['phases'].append(state)
    STATE['phase'] = phase
    store()


AGG_LISTS = ('sphere_elems', 'box_elems', 'sphyl_elems', 'convex_elems', 'tapered_capsule_elems', 'level_set_elems', 'skinned_level_set_elems')


def read_collision(mesh, sub):
    """Same state record as ribbon_fix_v1 read_mesh (unknown API names raise: fail closed)."""
    info = {}
    info['triangles'] = int(mesh.get_num_triangles(0))
    info['lod_count'] = int(mesh.get_num_lods())
    b = mesh.get_bounds()
    info['bounds'] = [round(float(v), 6) for v in (b.origin.x, b.origin.y, b.origin.z, b.box_extent.x, b.box_extent.y, b.box_extent.z)]
    info['slots'] = [str(s.get_editor_property('material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    info['simple_collision_count'] = int(sub.get_simple_collision_count(mesh))
    info['convex_collision_count'] = int(sub.get_convex_collision_count(mesh))
    body = mesh.get_editor_property('body_setup')
    info['body_setup'] = None if body is None else body.get_path_name()
    if body is not None:
        info['collision_trace_flag'] = str(body.get_editor_property('collision_trace_flag'))
        agg = body.get_editor_property('agg_geom')
        counts = {}
        for n in AGG_LISTS:
            try:
                counts[n] = len(agg.get_editor_property(n))
            except Exception as e:
                counts[n] = 'unreadable: ' + type(e).__name__
        info['agg_geom_counts'] = counts
    return info


def xyz(v):
    return [float(v.x), float(v.y), float(v.z)]


def key_of(item):
    return item['section'] + ':' + item['id']


def options_for(item):
    o = unreal.FbxImportUI()
    for name, value in FLAGS:
        setattr(o, name, value)
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.original_import_type = unreal.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True
    note = 'default'
    if item['normals'] == 'import':
        o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        note = 'import'
    STATE['normals_mode'][key_of(item)] = note
    return o


def import_item(item):
    obj = Path(item['obj']['path'])
    assert sha_file(obj) == item['obj']['sha256'], 'OBJ differs from its pin: ' + key_of(item)
    if unreal.EditorAssetLibrary.does_asset_exist(item['asset_path']):
        raise RuntimeError('asset already exists: ' + item['asset_path'])
    folder, name = item['asset_path'].rsplit('/', 1)
    task = unreal.AssetImportTask()
    task.filename = str(obj)
    task.destination_path = folder
    task.destination_name = name
    task.replace_existing = False
    task.automated = True
    task.save = False
    task.factory = unreal.FbxFactory()
    task.options = options_for(item)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = list(task.get_editor_property('imported_object_paths'))
    if not paths:
        raise RuntimeError('import produced no asset: ' + key_of(item))
    mesh = unreal.load_asset(paths[0])
    if mesh is None:
        raise RuntimeError('imported asset did not load: ' + str(paths[0]))
    b = mesh.get_bounds()
    o, e = xyz(b.origin), xyz(b.box_extent)
    got = [x - y for x, y in zip(o, e)] + [x + y for x, y in zip(o, e)]
    want = item['expected_bounds_ue_cm']['min'] + item['expected_bounds_ue_cm']['max']
    dev = max(abs(x - y) for x, y in zip(got, want))
    info = dict(path=mesh.get_path_name(), triangles=int(mesh.get_num_triangles(0)), lod_count=int(mesh.get_num_lods()),
                bounds_max_dev_cm=round(dev, 4), slots=[str(s.get_editor_property('material_slot_name'))
                                                         for s in mesh.get_editor_property('static_materials')])
    info['triangles_match'] = info['triangles'] == item['expected_triangles']
    info['bounds_ok'] = dev <= BOUNDS_TOL_CM
    info['one_lod'] = info['lod_count'] == 1
    return mesh, info


def operation():
    assert '5.8.2-56702186' in STATE['engine'], STATE['engine']
    assert REQ['runnable'], 'request is NOT_RUNNABLE'
    probe = json.loads(unreal.YacsTextureEditorProbeLibrary.inspect_open())
    STATE['offscreen_guard'] = probe['offscreen_guard']
    for key in ('entry_world_no_pie', 'full_editor_not_commandlet', 'exact_consumer_project', 'render_offscreen_command_line',
                'real_rhi', 'is_using_null_application_public_api', 'all_materialized_native_windows_offscreen'):
        assert probe['offscreen_guard'].get(key) is True, (key, probe)
    checkpoint('START_ENTRY')
    yield
    missing = {}
    for k, m in REQ['materials'].items():
        pkg = m['object_path'].split('.')[0]
        STATE['materials_exist'][k] = bool(unreal.EditorAssetLibrary.does_asset_exist(pkg))
        if not STATE['materials_exist'][k]:
            missing[k] = pkg
    if missing:
        raise RuntimeError('materials missing before any import: ' + json.dumps(missing))
    checkpoint('MATERIALS_CHECKED')
    yield
    for item in REQ['items']:
        checkpoint('IMPORT_' + key_of(item))
        mesh, info = import_item(item)
        meshes[key_of(item)] = mesh
        STATE['items'][key_of(item)] = info
        yield
    bad = {k: v for k, v in STATE['items'].items() if not (v['triangles_match'] and v['bounds_ok'] and v['one_lod'])}
    STATE['verify'] = dict(items=len(STATE['items']), bad=bad, lod_counts=sorted({v['lod_count'] for v in STATE['items'].values()}))
    if bad or len(STATE['items']) != len(REQ['items']):
        raise RuntimeError('verification failed before any save: ' + json.dumps(bad)[:800])
    # ---- ribbon no-collision fix (the same calls and checks as ribbon_fix_v1/stageA_ribbon_nocollision_ue.py APPLY), for the NEW edge-line meshes only
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    STATE['ribbon_fix'] = {}
    for item in REQ['items']:
        if item['kind'] != 'edge_lines':
            continue
        k = key_of(item)
        m = meshes[k]
        rec = dict(before=read_collision(m, sub))
        m.modify()
        rec['remove_collisions_returned'] = bool(sub.remove_collisions(m))
        body = m.get_editor_property('body_setup')
        if body is None:
            raise RuntimeError('no body_setup after remove_collisions: ' + k)
        body.modify()
        body.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        rec['after'] = read_collision(m, sub)
        a, b4 = rec['after'], rec['before']
        for f in ('triangles', 'lod_count', 'bounds', 'slots'):
            if a[f] != b4[f]:
                raise RuntimeError('ribbon fix changed the geometry (%s): %s' % (f, k))
        if a['simple_collision_count'] != 0 or a['convex_collision_count'] != 0:
            raise RuntimeError('simple/convex collision remains: %s %s' % (k, a))
        if 'SIMPLE_AS_COMPLEX' not in a['collision_trace_flag'].upper():
            raise RuntimeError('trace flag readback differs: %s %s' % (k, a['collision_trace_flag']))
        for n, v in a['agg_geom_counts'].items():
            if isinstance(v, int) and v != 0:
                raise RuntimeError('agg_geom %s = %s after removal: %s' % (n, v, k))
        STATE['ribbon_fix'][k] = rec
        yield
    checkpoint('VERIFIED_NOT_SAVED')
    for sec in REQ['sections']:
        for item in [i for i in REQ['items'] if i['section'] == sec['key']]:
            checkpoint('SAVE_' + key_of(item))
            ok = unreal.EditorAssetLibrary.save_asset(item['asset_path'], False)
            f = Path(REQ['map']['path']).parents[3] / (item['asset_path'][len('/Game/'):] + '.uasset')
            STATE['saved'][key_of(item)] = dict(ok=bool(ok), file=str(f), exists=f.exists(),
                                                sha256=sha_file(f) if f.exists() else None, bytes=f.stat().st_size if f.exists() else None)
            if not ok or not f.exists():
                raise RuntimeError('save failed for ' + key_of(item))
            yield
        STATE['saved_sections'].append(sec['key'])
        store()
    checkpoint('END')
    STATE['status'] = 'STAGE_A_MESHES_SAVED'


def finish(error=None, abort=None):
    control['done'] = True
    if abort:
        STATE.update(status='ABORTED_RESERVE', abort_reason=abort.reason, abort_state=abort.state)
    elif error:
        STATE.update(status='FAILED_PRESERVED', error=error)
    try:
        STATE['commit_at_finish'] = guard.commit_state()
    except Exception:
        STATE['cleanup_error'] = traceback.format_exc()
    store()
    unreal.unregister_slate_post_tick_callback(control['handle'])
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)


work = operation()


def tick(_delta):
    if control['busy'] or control['done']:
        return
    control['busy'] = True
    STATE['frame'] = STATE.get('frame', 0) + 1
    try:
        next(work)
    except StopIteration:
        finish()
    except guard.ReserveAbort as abort:
        finish(abort=abort)
    except Exception:
        finish(traceback.format_exc())
    finally:
        control['busy'] = False


unreal.EditorPythonScripting.set_keep_python_script_alive(True)
control['handle'] = unreal.register_slate_post_tick_callback(tick)
store()
