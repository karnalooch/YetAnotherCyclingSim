"""Create offline-only patch fixtures from pinned historical actor evidence."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'route_import'))
from prepare import ROOT, sha, write_new

WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence
SOURCE = WORK / 'road_template_v1' / 'import_batch_g1'
P3 = SOURCE / 'run_p3_02_v7_v2'
LOOK = WORK / 'road_template_v1' / 'look_impl_v1' / 'inventory_v1' / 'pilot_actors_raw.json'


def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def transform(loc, scale=(1, 1, 1)):
    return {'location': list(loc), 'rotation': [0, 0, 0], 'scale': list(scale)}


def actor_materials(raw):
    return [x['refPath'] for x in raw['smc']['OverrideMaterials']]


def build():
    request = load(P3 / 'import_request_v1.json')
    timber = request['materials']['timber']['object_path']
    section = request['sections'][0]
    patches = []
    for item in request['items']:
        xf = request['expected_transforms'][item['label']]
        patches.append({'label': item['label'], 'old_mesh': item['old_object_path'], 'new_mesh': item['object_path'],
                        'old_materials': [timber], 'new_materials': [timber], 'old_tags': item['old_tags'],
                        'tags': item['tags'], 'folder': section['actor_folder'],
                        'transform': transform(xf['location'], xf['scale']), 'asset': item})
    post = request['post_change']
    moves = [{'label': post['label'], 'before': transform(post['old_location_ue_cm'], post['scale']),
              'after': transform(post['new_location_ue_cm'], post['scale'])}]
    p3_manifest = ROOT / 'actor_manifest_p3_v7_v1.json'
    write_new(p3_manifest, {'schema': 'yacs.route_import.actor_manifest.v1', 'source': str(P3 / 'import_request_v1.json'),
                            'source_sha256': sha(P3 / 'import_request_v1.json'), 'replacements': patches, 'moves': moves})
    batch = {'schema': 'yacs.route_import.batch.v1', 'run_dir': str(ROOT / 'run_p3_patch_v1'),
             'offline_replay': True, 'map': request['map'], 'tolerances': request['tolerances'],
             'operations': [{'type': 'patch_actors', 'key': 'P3-02-v7', 'manifest': str(p3_manifest),
                             'manifest_sha256': sha(p3_manifest)}],
             'recorded_run': str(P3), 'actors_before': request['expected_scene']['all_actors_before'],
             'actor_load_sleep_s': 0, 'dirty_universe': request['expected_save_list'] + ['/Game/Unexpected_Dirty'],
             'materials': request['materials']}
    write_new(ROOT / 'batch_p3_patch_v1.json', batch)

    # The 2026-11-13 look inventory pins identity and transforms of pilot parapets.
    # Its material overrides predate look session 3, so use the accepted G1c v3 MI
    # pins as the expected current overrides; this is a mock fixture, not a live pin.
    pilot = load(LOOK)
    g1 = load(SOURCE / 'run_g1_v4' / 'import_request_v1.json')
    current = load(SOURCE / 'run_g1c_v1' / 'import_request_v1.json')
    body = current['materials']['parapet_body']['object_path']
    cap = current['materials']['parapet_cap']['object_path']
    target = '/Game/Generated/YACS/C05_Mock/Masonry/MI_ParapetKerb_Candidate.MI_ParapetKerb_Candidate'
    material_rows = []
    for raw in pilot:
        if 'yacs.kind=parapet' not in raw.get('tags', []):
            continue
        t = raw['transform']
        material_rows.append({'label': raw['label'], 'old_mesh': raw['smc']['StaticMesh']['refPath'],
                              'new_mesh': raw['smc']['StaticMesh']['refPath'],
                              'old_materials': [body, cap], 'new_materials': [target, target],
                              'tags': raw['tags'], 'folder': 'YACS/Route_P3_063_500',
                              'transform': {'location': [t['location'][k] for k in 'xyz'],
                                            'rotation': [t['rotation'][k] for k in ('pitch', 'yaw', 'roll')],
                                            'scale': [t['scale'][k] for k in 'xyz']}})
    for item in g1['items']:
        if item['section'] != 'P3-02' or item['kind'] not in ('parapet', 'kerb'):
            continue
        material_rows.append({'label': item['label'], 'old_mesh': item['object_path'], 'new_mesh': item['object_path'],
                              'old_materials': [body, cap] if item['kind'] == 'parapet' else [cap, body, body],
                              'new_materials': [target] * (2 if item['kind'] == 'parapet' else 3),
                              'tags': item['tags'], 'folder': 'YACS/Route_P3_02_g1',
                              'transform': transform(item['actor_location_ue_cm'])})
    material_manifest = ROOT / 'actor_manifest_masonry_v1.json'
    write_new(material_manifest, {'schema': 'yacs.route_import.actor_manifest.v1',
                                  'source': [str(LOOK), str(SOURCE / 'run_g1_v4' / 'import_request_v1.json')],
                                  'source_sha256': [sha(LOOK), sha(SOURCE / 'run_g1_v4' / 'import_request_v1.json')],
                                  'replacements': material_rows, 'moves': [],
                                  'warning': 'Pilot material slots and folder are inferred from accepted look session 3; live pre must verify them.'})
    batch2 = {'schema': 'yacs.route_import.batch.v1', 'run_dir': str(ROOT / 'run_masonry_patch_v1'),
              'offline_replay': True, 'map': current['map'], 'tolerances': current['tolerances'],
              'operations': [{'type': 'patch_actors', 'key': 'pilot_p3_masonry', 'manifest': str(material_manifest),
                              'manifest_sha256': sha(material_manifest)}],
              'actors_before': current['expected_counts']['all_actors_after'], 'actor_load_sleep_s': 0,
              'dirty_universe': [current['map']['package'], '/Game/Unexpected_Dirty'],
              'materials': {'target': {'object_path': target}}}
    write_new(ROOT / 'batch_masonry_patch_v1.json', batch2)
    return len(patches), len(material_rows)


if __name__ == '__main__':
    print(build())
