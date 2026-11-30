"""No-render revision, receipt, and product-only checkpoint experiment."""
import argparse
import hashlib
import json
import os
import re
import shutil
import uuid
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context


def state_hash(a, b):
    text = f'schema=scratch-product-v0;algorithm=no-render-v0;input=scratch-input-v0;a={a};b={b}'
    return hashlib.sha256(text.encode('ascii')).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert re.fullmatch(r'[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT / 'obs-33.0.3'
    directory = ROOT / f'transaction-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    scenes = host / 'config/obs-studio/basic/scenes'
    existing = {p: digest(p) for p in scenes.glob('*.json')}
    deployed = (host / 'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host / 'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT / 'p4-context-probe.dll', deployed)
    fixture = load(ROOT / f'gui-{args.version}-imported-snapshot.json')
    fixture['name'] = f'P4-Transaction-{args.version}-{args.run}'
    fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
    scene = next(s for s in fixture['sources'] if s['id'] == 'scene')
    scene['settings']['unrelated_probe_marker'] = 'must-not-export'
    scene['settings']['yx_p4_product'] = dict(schema='scratch-product-v0', algorithm='no-render-v0',
        input='scratch-input-v0', a=3, b=7, revision=0, state_hash=state_hash(3, 7), receipts={})
    active = scenes / f'P4Transaction{args.version}{args.run}.json'
    assert not active.exists()
    active.write_text(json.dumps(fixture), encoding='utf-8')
    (directory / 'before.json').write_text(json.dumps(fixture), encoding='utf-8')
    checkpoint = directory / 'product-checkpoint.json'
    env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
    env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(scenes),
               YX_P4_TX_SNAPSHOT=str(checkpoint))
    count = 0
    for phase, checks, updates in (('apply', 23, 2), ('restart', 10, 0)):
        env['YX_P4_TX_SCENARIO'] = phase
        tracepath = directory / f'{phase}.tsv'
        env['YX_P4_EVENT_LOG'] = str(tracepath)
        assert run_host(host, fixture['name'], env) == 0
        trace = tracepath.read_text(encoding='utf-8-sig')
        assert f'\ttx_summary\tpassed={checks} failed=0 applied={updates}\t' in trace
        assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
        assert trace.count('\ttx_applied\t') == updates
        after = load(active)
        assert context(after) == context(fixture)
        live_scene = next(s for s in after['sources'] if s['uuid'] == scene['uuid'])
        state = live_scene['settings'].pop('yx_p4_product')
        original = json.loads(json.dumps(fixture))
        next(s for s in original['sources'] if s['uuid'] == scene['uuid'])['settings'].pop('yx_p4_product')
        assert after['sources'] == original['sources'], 'unrelated settings/source changed'
        assert (state['a'], state['b'], state['revision']) == (33, 44, 2)
        assert state['state_hash'] == state_hash(33, 44)
        assert set(state['receipts']) == {'c1', 'c2'}
        assert state['receipts']['c1']['result_revision'] == 1
        assert state['receipts']['c2']['result_revision'] == 2
        cp = load(checkpoint)
        assert set(cp) == {'schema','approval','context','source_uuid','algorithm','input',
                           'parameter_schema','state_hash','observed_revision','params'}
        assert cp['params'] == {'a':3, 'b':7} and cp['observed_revision'] == 0
        assert cp['state_hash'] == state_hash(3, 7) and cp['approval'] == 'not_approved'
        assert cp['context'] == context(fixture) and cp['source_uuid'] == scene['uuid']
        assert 'must-not-export' not in checkpoint.read_text() and 'receipts' not in cp
        assert all(digest(p) == sha for p, sha in existing.items())
        if phase == 'apply':
            cp_hash = digest(checkpoint)
            (directory / 'after-apply.json').write_text(json.dumps(load(active)), encoding='utf-8')
        else:
            assert digest(checkpoint) == cp_hash
            assert load(active)['sources'] == load(directory / 'after-apply.json')['sources']
        count += checks
        print(f'revision_transaction: obs={args.version}, phase={phase}, checks={checks}/{checks}, updates={updates}, revision=2', flush=True)
    # Invalid full-state hash is tested in a separate offline fixture; not by
    # corrupting a running source or modifying its scene settings via the probe.
    corrupt = load(active)
    corrupt['name'] += '-corrupt'
    corrupt['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
    next(s for s in corrupt['sources'] if s['uuid'] == scene['uuid'])['settings']['yx_p4_product']['state_hash'] = 'invalid'
    corrupt_path = scenes / f'P4TransactionCorrupt{args.version}{args.run}.json'
    assert not corrupt_path.exists()
    corrupt_path.write_text(json.dumps(corrupt), encoding='utf-8')
    env.update(YX_P4_TX_SCENARIO='corrupt', YX_P4_EVENT_LOG=str(directory / 'corrupt.tsv'),
               YX_P4_TX_SNAPSHOT=str(directory / 'invalid-checkpoint.json'))
    assert run_host(host, corrupt['name'], env) == 0
    trace = (directory / 'corrupt.tsv').read_text(encoding='utf-8-sig')
    assert '\ttx_summary\tpassed=7 failed=0 applied=0\t' in trace
    assert load(corrupt_path)['sources'] == corrupt['sources']
    assert not (directory / 'invalid-checkpoint.json').exists()
    result = dict(version=args.version, checks=count+7, applied_updates=2, final_revision=2,
                  final_state_hash=state_hash(33,44), snapshot_sha256=digest(checkpoint),
                  dll_sha256=digest(deployed), source_uuid=scene['uuid'], context=context(fixture),
                  traces={p:digest(directory / f'{p}.tsv') for p in ('apply','restart','corrupt')})
    (directory / 'result.json').write_text(json.dumps(result, indent=2))
    print(f'revision_summary: obs={args.version}, checks={count+7}, updates=2, retry_updates=0, corrupt_state_updates=0', flush=True)


if __name__ == '__main__':
    main()
