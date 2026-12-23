"""Full CLI path against the historical MCP mock, with no UE launch."""
import importlib.util
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence
SOURCE = WORK / 'road_template_v1' / 'import_batch_g1'
if not SOURCE.is_dir():
    raise unittest.SkipTest('historical run evidence not found; set YACS_WORK_ROOT to the folder that holds road_template_v1/import_batch_g1')
sys.path.insert(0, str(SOURCE))
spec = importlib.util.spec_from_file_location('route_import_cli', ROOT / 'route_import.py')
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)
from mock_patch_p3_02_v7 import PatchMock
from mock_mcp import LEVEL, PL
from mock_g1c import MockG1c
GateError = cli.GateError


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def next_run(stem):
    nums = [int(p.name.rsplit('_v', 1)[1]) for p in ROOT.glob(stem + '_v*')
            if p.name.rsplit('_v', 1)[-1].isdigit()]
    return ROOT / f'{stem}_v{max(nums, default=0) + 1}'


class FullPatchCli:
    def run_steps(self, batch_path, run, mock, until='inventory'):
        for step in ('pre', 'probe', 'scene', 'earthworks', 'final_reads', 'traces', 'ribbon', 'inventory'):
            args = ['stage-b', step, '--batch', str(batch_path), '--run', str(run)]
            if step == 'scene':
                args += ['--confirm-probe']
            with redirect_stdout(StringIO()):
                cli.main(args, call_fn=mock.call, sleep=lambda _: None)
            if step == until:
                break

    def aftercare(self, batch_path, run):
        result = {}
        for command in ('post-check', 'audit-prepare', 'rollback-plan'):
            with redirect_stdout(StringIO()) as out:
                cli.main([command, '--batch', str(batch_path), '--run', str(run)])
            result[command] = json.loads(out.getvalue())
        return result

    def mock_post_check(self, batch_path, run, mock):
        mock.dirty.clear()  # emulates a completed save without writing any UE asset
        with redirect_stdout(StringIO()) as out:
            cli.main(['post-check', '--batch', str(batch_path), '--run', str(run)], call_fn=mock.call)
        return json.loads(out.getvalue())

    def test_p3_v7(self):
        batch = ROOT / 'batch_p3_patch_v3.json'
        run = next_run('run_p3_patch')
        with redirect_stdout(StringIO()):
            cli.main(['prepare', '--batch', str(batch), '--run', str(run)])
            cli.main(['stage-a', '--batch', str(batch), '--run', str(run)])
        req = load(SOURCE / 'run_p3_02_v7_v2' / 'import_request_v1.json')
        g1 = load(SOURCE / 'run_g1_v4' / 'import_request_v1.json')
        mock = PatchMock(req, g1)
        self.run_steps(batch, run, mock)
        inv = load(run / 'stageB_inventory.json')
        scene = load(run / 'stageB_scene.json')
        probe = load(run / 'stageB_probe.json')
        self.assertEqual((inv['status'], inv['dirty_packages'], inv['actor_count']), ('INVENTORY_OK', 4, 1112))
        self.assertEqual(len(probe['patched']) + len(scene['patched']), 3)
        self.assertEqual(len(scene['moved']), 1)
        old_z = load(ROOT / 'actor_manifest_p3_v7_v1.json')['moves'][0]['before']['location'][2]
        self.assertAlmostEqual(scene['moved'][0]['transform']['location'][2] - old_z, 33.97, places=3)
        self.assertEqual(self.aftercare(batch, run)['post-check']['status'], 'RECORDED_PASS_ONLY')
        self.assertEqual(self.mock_post_check(batch, run, mock)['status'], 'MOCK_POST_CHECK_PASS')


class FullCliInjectedDefects(FullPatchCli, unittest.TestCase):
    def prepared(self, stem, batch):
        run = next_run(stem)
        with redirect_stdout(StringIO()):
            cli.main(['prepare', '--batch', str(batch), '--run', str(run)])
        return run

    def fail_at(self, batch, run, mock, expected_step, message):
        for step in ('pre', 'probe', 'scene', 'earthworks', 'final_reads', 'traces', 'ribbon', 'inventory'):
            args = ['stage-b', step, '--batch', str(batch), '--run', str(run)]
            if step == 'scene':
                args.append('--confirm-probe')
            if step == expected_step:
                with self.assertRaisesRegex(GateError, message), redirect_stdout(StringIO()):
                    cli.main(args, call_fn=mock.call, sleep=lambda _: None)
                self.assertFalse((run / f'stageB_{step}.json').exists())
                self.assertNotIn('save_assets', [name for name, _ in mock.calls])
                return
            with redirect_stdout(StringIO()):
                cli.main(args, call_fn=mock.call, sleep=lambda _: None)
        self.fail(f'expected fault at {expected_step}')

    def g1c_mock(self):
        recorded = SOURCE / 'run_g1c_v1'
        return MockG1c(load(recorded / 'import_request_v1.json'), recorded)

    def p3_mock(self, **fail):
        req = load(SOURCE / 'run_p3_02_v7_v2' / 'import_request_v1.json')
        g1 = load(SOURCE / 'run_g1_v4' / 'import_request_v1.json')
        return PatchMock(req, g1, fail=fail)

    def test_one_centimetre_seam_step_fails_through_cli(self):
        batch = ROOT / 'batch_g1c_mock_v1.json'
        run = self.prepared('run_g1c_seam_step', batch)
        mock = self.g1c_mock()
        plan = load(SOURCE / 'run_g1c_v1' / 'seam_traces_v2.json')
        sample = next(s for s in plan['planes'][0]['samples'] if s['kind'] == 'probe' and s['z_expected_cm'] is not None)
        key = tuple(round(x, 3) for x in sample['xy'])
        original = mock.t_trace_world
        def stepped(args):
            result = original(args)
            if tuple(round(args['start'][axis], 3) for axis in 'xy') == key:
                return mock.ok(result[1]['returnValue'] - 1.0)
            return result
        mock.t_trace_world = stepped
        self.fail_at(batch, run, mock, 'traces', 'seam trace')

    def test_five_millimetre_crack_fails_through_cli(self):
        batch = ROOT / 'batch_g1c_mock_v1.json'
        run = self.prepared('run_g1c_crack', batch)
        mock = self.g1c_mock()
        plan = load(SOURCE / 'run_g1c_v1' / 'seam_traces_v2.json')
        sample = next(s for s in plan['planes'][0]['samples'] if s['kind'] == 'crack')
        key = tuple(round(x, 3) for x in sample['xy'])
        original = mock.t_trace_world
        def cracked(args):
            if tuple(round(args['start'][axis], 3) for axis in 'xy') == key:
                return mock.ok(None)
            return original(args)
        mock.t_trace_world = cracked
        self.fail_at(batch, run, mock, 'traces', 'seam trace')

    def test_alpha_one_two_steps_fails_through_cli(self):
        batch = ROOT / 'batch_g1c_mock_v1.json'
        run = self.prepared('run_g1c_alpha1', batch)
        mock = self.g1c_mock()
        source = SOURCE / 'run_g1c_v1'
        sv, cls = load(source / 'seam_vertices_2120.json'), load(source / 'seam_class_v1.json')
        index = next(i for i, row in enumerate(cls['rows']) if row['class'] == 'alpha1' and not sv['one_step'][i])
        original = mock.t_ReadLandscapeHeights
        def shifted(args):
            result = original(args)
            if args['queryJson'] == sv['query_json'] and len(mock.applied) == 2:
                data = json.loads(result[1]['returnValue'])
                data['samples'][index]['z_cm'] += 2 * sv['lsb_cm']
                return mock.js(data)
            return result
        mock.t_ReadLandscapeHeights = shifted
        self.fail_at(batch, run, mock, 'final_reads', 'seam vertices failed')

    def test_missing_actor_fails_through_cli(self):
        batch = ROOT / 'batch_p3_patch_v3.json'
        run = self.prepared('run_p3_missing', batch)
        mock = self.p3_mock()
        label = load(ROOT / 'actor_manifest_p3_v7_v1.json')['replacements'][0]['label']
        actor_ref = next(r for r, x in mock.actors.items() if x['label'] == label)
        del mock.actors[actor_ref]
        self.fail_at(batch, run, mock, 'pre', 'actor load incomplete')

    def test_extra_dirty_package_fails_through_cli(self):
        batch = ROOT / 'batch_p3_patch_v3.json'
        run = self.prepared('run_p3_extra_dirty', batch)
        mock = self.p3_mock(extra_dirty='/Game/Unexpected_Dirty')
        self.fail_at(batch, run, mock, 'inventory', 'dirty package mismatch')

    def test_reset_scale_fails_through_cli(self):
        batch = ROOT / 'batch_p3_patch_v3.json'
        run = self.prepared('run_p3_scale', batch)
        mock = self.p3_mock()
        original = mock.t_set_actor_transform
        def reset(args):
            result = original(args)
            mock.actors[args['actor']['refPath']]['scale'] = dict(x=1, y=1, z=1)
            return result
        mock.t_set_actor_transform = reset
        self.fail_at(batch, run, mock, 'scene', 'scale error')

    def test_duplicate_priority_fails_through_cli(self):
        source = load(ROOT / 'batch_g1c_mock_v1.json')
        spec = SOURCE / 'run_g1_v4' / 'import_request_v1.json'
        old = load(spec)
        # A repeated existing spec is a pinned collision in the batch input.
        earth = old['sections'][0]['earthworks']['spec_file']['path']
        source['existing_specs'] = [earth, earth]
        source.pop('existing_cases', None)
        batch = ROOT / f'batch_duplicate_priority_v{max([int(p.stem.rsplit("_v", 1)[1]) for p in ROOT.glob("batch_duplicate_priority_v*.json")], default=0)+1}.json'
        batch.write_text(json.dumps(source, indent=2), encoding='utf-8')
        run = next_run('run_duplicate_priority')
        with self.assertRaisesRegex(GateError, 'duplicate priority'), redirect_stdout(StringIO()):
            cli.main(['prepare', '--batch', str(batch), '--run', str(run)])
        self.assertFalse((run / 'import_request_v1.json').exists())

    def test_masonry_material_rebind(self):
        batch = ROOT / 'batch_masonry_patch_v4.json'
        run = next_run('run_masonry_patch')
        with redirect_stdout(StringIO()):
            cli.main(['prepare', '--batch', str(batch), '--run', str(run)])
            cli.main(['stage-a', '--batch', str(batch), '--run', str(run)])
        target = load(batch)['materials']['target']['object_path']
        self.assertTrue(all(set(row['new_materials']) == {target}
                            for row in load(run / 'import_request_v1.json')['actor_patches']))
        p3 = load(SOURCE / 'run_p3_02_v7_v2' / 'import_request_v1.json')
        g1 = load(SOURCE / 'run_g1_v4' / 'import_request_v1.json')
        mock = PatchMock(p3, g1)
        rows = load(ROOT / 'actor_manifest_masonry_v2.json')['replacements']
        for row in rows:
            refs = [ref for ref, state in mock.actors.items() if state['label'] == row['label']]
            if refs:
                actor_ref = refs[0]
            else:
                actor_ref = PL + 'Fixture_' + row['label']
                mock.actors[actor_ref] = dict(label=row['label'], tags=[], loc={}, scale={}, mesh=None,
                                              mats=[], body={}, mob='Static', folder='', cast=True)
            state = mock.actors[actor_ref]
            state.update(tags=list(row['tags']), loc=dict(zip('xyz', row['transform']['location'])),
                         scale=dict(zip('xyz', row['transform']['scale'])), mesh=row['old_mesh'],
                         mats=list(row['old_materials']), body={'collisionProfileName': 'BlockAll',
                         'collisionEnabled': 'QueryAndPhysics'}, folder=row['folder'])
        while len(mock.actors) < 1217:
            n = len(mock.actors)
            mock.actors[PL + f'MasonryFiller_{n}'] = dict(label=f'MasonryFiller_{n}', tags=[],
                loc=dict(x=0, y=0, z=0), scale=dict(x=1, y=1, z=1), mesh=None, mats=[], body={}, mob='Static', folder='')
        self.assertEqual(len(mock.actors), 1217)
        original = mock.t_set_properties
        def set_and_dirty(args):
            result = original(args)
            mock.dirty.add(LEVEL)
            return result
        mock.t_set_properties = set_and_dirty
        self.run_steps(batch, run, mock)
        self.assertEqual(load(run / 'stageB_inventory.json')['dirty_packages'], 1)
        self.assertEqual(len(rows), 6)
        self.assertEqual(self.aftercare(batch, run)['post-check']['status'], 'NOT_RUN')
        self.assertEqual(self.mock_post_check(batch, run, mock)['status'], 'MOCK_POST_CHECK_PASS')

    def test_g1c_sections(self):
        batch = ROOT / 'batch_g1c_mock_v1.json'
        run = next_run('run_g1c_mock')
        with redirect_stdout(StringIO()):
            cli.main(['prepare', '--batch', str(batch), '--run', str(run)])
            cli.main(['stage-a', '--batch', str(batch), '--run', str(run)])
        recorded = SOURCE / 'run_g1c_v1'
        mock = MockG1c(load(recorded / 'import_request_v1.json'), recorded)
        self.run_steps(batch, run, mock)
        inv = load(run / 'stageB_inventory.json')
        final = load(run / 'stageB_final_reads.json')
        traces = load(run / 'stageB_traces.json')
        self.assertEqual((inv['status'], inv['dirty_packages'], inv['actor_count']), ('INVENTORY_OK', 16, 1217))
        self.assertEqual((final['sets'], final['vertices'], final['one_step']), (7, 337, 29))
        self.assertEqual([v['judged'] for v in traces['planes'].values()], [157, 163])
        self.assertEqual(self.aftercare(batch, run)['post-check']['status'], 'RECORDED_PASS_ONLY')
        self.assertEqual(self.mock_post_check(batch, run, mock)['status'], 'MOCK_POST_CHECK_PASS')


if __name__ == '__main__':
    unittest.main()
