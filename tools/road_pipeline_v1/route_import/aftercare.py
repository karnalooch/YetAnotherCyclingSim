"""Read-only post-save evidence check and offline audit/rollback plans."""
from __future__ import annotations

from pathlib import Path

from judging import require
from prepare import read, sha, write_new


def post_check(batch, run):
    """Judge a pinned historical post-save record; never assert a fresh reopen."""
    source = batch.get('recorded_run')
    if not source:
        return {'status': 'NOT_RUN', 'reason': 'No save receipt or fresh-reopen record is pinned in this batch.'}
    files = sorted(Path(source).glob('post_save_check*.json'))
    require(len(files) == 1, f'expected one post-save record, found {len(files)}')
    doc = read(files[0])
    checks = doc.get('checks')
    require(isinstance(checks, dict) and checks, 'post-save record has no checks')
    failures = [key for key, value in checks.items() if value.get('ok', value.get('pass')) is not True]
    require(not failures and not doc.get('failed'), f'post-save record failed: {failures}, {doc.get("failed")}')
    require(doc.get('pass') is True or doc.get('status') == 'POST_SAVE_CHECK_PASS',
            f'post-save status differs: {doc.get("status")} / {doc.get("pass")}')
    return {'status': 'RECORDED_PASS_ONLY', 'checks': len(checks), 'source': str(files[0]),
            'source_sha256': sha(files[0]), 'fresh_reopen_by_this_cli': False}


def audit_prepare(batch, run):
    request = read(Path(run) / 'import_request_v1.json')
    source = batch.get('audit_base_spec')
    require(source and Path(source).is_file(), 'audit base spec missing')
    base = read(source)
    require(base.get('save_authorized') is False and base.get('frame_plan'), 'audit base is not a read-only frame plan')
    inventory = read(Path(run) / 'stageB_inventory.json')
    require(inventory.get('status') == 'INVENTORY_OK', 'Stage B inventory has not passed')
    targets = []
    for row in request.get('actor_patches', []):
        targets.append({'label': row['label'], 'location_ue_cm': row['transform']['location'], 'kind': 'actor_patch'})
    for row in request.get('actor_moves', []):
        targets.append({'label': row['label'], 'location_ue_cm': row['after']['location'], 'kind': 'actor_move'})
    for section in request.get('sections', []):
        targets.append({'section': section['key'], 'case': section.get('case'), 'kind': 'section'})
    plan = {'status': 'AUDIT_PLAN_ONLY', 'map_package': request['map']['package'],
            'map_before_sha256': request['map']['sha256'], 'audit_base': {'path': source, 'sha256': sha(source)},
            'base_frame_plan': base['frame_plan'], 'inspection_targets': targets,
            'protected_count': len(base.get('protected', {})),
            'mesh_packages': [i['asset_path'] for i in request['items']],
            'save_authorized': False, 'fresh_visual_audit': 'NOT_RUN',
            'note': 'After a save, re-pin the new map and packages and review frames in Unreal; this offline plan grants no visual acceptance.'}
    write_new(Path(run) / 'audit_plan.json', plan)
    return {'status': plan['status'], 'frames': len(base['frame_plan']), 'targets': len(targets),
            'protected_count': plan['protected_count'], 'path': str(Path(run) / 'audit_plan.json')}


def rollback_plan(batch, run):
    request = read(Path(run) / 'import_request_v1.json')
    inventory = read(Path(run) / 'stageB_inventory.json')
    require(inventory.get('status') == 'INVENTORY_OK', 'Stage B inventory has not passed')
    backup_path = batch.get('backup_manifest')
    backup = None
    if backup_path:
        require(Path(backup_path).is_file(), f'backup manifest missing {backup_path}')
        backup = {'path': backup_path, 'sha256': sha(backup_path)}
    plan = {'status': 'ROLLBACK_PLAN_ONLY', 'map_package': request['map']['package'],
            'map_before_sha256': request['map']['sha256'], 'backup_manifest': backup,
            'restore_ready': False, 'restore_proof': 'NOT_RUN',
            'packages_to_quarantine': [p for p in request['expected_save_list'] if p != request['map']['package']],
            'actor_replacements': [r['label'] for r in request.get('actor_patches', [])],
            'actor_moves': [r['label'] for r in request.get('actor_moves', [])],
            'note': 'Plan only. A validated backup manifest and scratch restore drill are required before any restore.'}
    write_new(Path(run) / 'rollback_plan.json', plan)
    return {'status': plan['status'], 'packages': len(plan['packages_to_quarantine']),
            'backup_manifest_pinned': backup is not None, 'path': str(Path(run) / 'rollback_plan.json')}
