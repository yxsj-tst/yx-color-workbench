"""Explicit no-render restore with a pre-restore point in isolated OBS only."""
import argparse
import json
import os
import re
import shutil
import uuid
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context
from run_revision_transaction_probe import state_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30','33'], required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert re.fullmatch(r'[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT / 'obs-33.0.3'
    directory = ROOT / f'restore-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    scenes = host / 'config/obs-studio/basic/scenes'
    existing = {p:digest(p) for p in scenes.glob('*.json')}
    deployed = (host / 'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host / 'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT / 'p4-context-probe.dll', deployed)
    before = load(ROOT / f'gui-{args.version}-imported-snapshot.json')
    before['name'] = f'P4-Restore-{args.version}-{args.run}'
    before['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
    scene = next(s for s in before['sources'] if s['id'] == 'scene')
    history = {'existing-history':dict(request_hash='fixture-only-history-marker', result_revision=2, result_hash=state_hash(33,44))}
    scene['settings']['yx_p4_product'] = dict(schema='scratch-product-v0', algorithm='no-render-v0',input='scratch-input-v0',
        a=33,b=44,revision=2,state_hash=state_hash(33,44),receipts=history)
    scene['settings']['unrelated_probe_marker'] = 'must-not-export'
    active = scenes / f'P4Restore{args.version}{args.run}.json'
    assert not active.exists()
    active.write_text(json.dumps(before),encoding='utf-8')
    (directory / 'before.json').write_text(json.dumps(before),encoding='utf-8')
    snapshot = dict(schema='scratch-product-checkpoint-v0',approval='not_approved',context=context(before),
        source_uuid=scene['uuid'],algorithm='no-render-v0',input='scratch-input-v0',parameter_schema='scratch-product-v0',
        observed_revision=0,state_hash=state_hash(3,7),params=dict(a=3,b=7))
    target = directory / 'target.json'
    target.write_text(json.dumps(snapshot),encoding='utf-8')
    for key in ('context','source','input','schema','params'):
        bad = json.loads(json.dumps(snapshot))
        if key == 'params': bad['params']['b'] = 8  # Whole-file pin is valid, internal state hash is not.
        else: bad['source_uuid' if key == 'source' else key] = 'wrong'
        target.with_suffix('.json.'+key).write_text(json.dumps(bad),encoding='utf-8')
    pinned = {p:digest(p) for p in directory.glob('target.json*')}
    protection, working = directory / 'pre-restore.json', directory / 'new-work.json'
    env = {k:v for k,v in os.environ.items() if not k.startswith('YX_P4_')}
    env.update(YX_P4_ISOLATED='1',YX_P4_RECOVERY_SCENARIO='1',YX_P4_SCENES=str(scenes),
        YX_P4_RESTORE_TARGET=str(target),YX_P4_RESTORE_TARGET_HASH=digest(target),
        YX_P4_RESTORE_PROTECT=str(protection),YX_P4_RESTORE_WORK=str(working))
    env['YX_P4_RESTORE_INTENT']=str(directory/'intent.json')
    for mode, checks, updates in (('apply',21,1),('restart',10,0)):
        env.update(YX_P4_RESTORE_SCENARIO=mode,YX_P4_EVENT_LOG=str(directory / f'{mode}.tsv'))
        assert run_host(host,before['name'],env) == 0
        trace=(directory / f'{mode}.tsv').read_text(encoding='utf-8-sig')
        assert f'\trestore_summary\tpassed={checks} failed=0 applied={updates}\t' in trace
        assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
        assert trace.count('\ttx_applied\t') == updates
        if updates:
            assert trace.index('\trestore_protection\tvalidated_before_submit\t') < trace.index('\ttx_applied\t')
        after=load(active)
        expected=json.loads(json.dumps(before))
        product=next(s for s in after['sources'] if s['uuid']==scene['uuid'])['settings'].pop('yx_p4_product')
        next(s for s in expected['sources'] if s['uuid']==scene['uuid'])['settings'].pop('yx_p4_product')
        assert after['sources']==expected['sources'] and context(after)==context(before)
        assert (product['a'],product['b'],product['revision'])==(3,7,3)
        assert product['state_hash']==state_hash(3,7)
        assert product['receipts']['existing-history']==history['existing-history']
        assert set(product['receipts'])=={'existing-history','restore1'}
        assert product['receipts']['restore1']['result_revision']==3
        pre,work=load(protection),load(working)
        assert pre['params']=={'a':33,'b':44} and pre['observed_revision']==2
        assert work['params']=={'a':3,'b':7} and work['observed_revision']==3
        assert pre['approval']==work['approval']=='not_approved'
        assert 'must-not-export' not in protection.read_text() and 'must-not-export' not in working.read_text()
        assert all(digest(p)==sha for p,sha in pinned.items())
        assert all(digest(p)==sha for p,sha in existing.items())
        if mode=='apply':
            pinned.update({p:digest(p) for p in (protection,working)})
            (directory / 'after-apply.json').write_text(json.dumps(load(active)),encoding='utf-8')
        else:
            assert load(active)['sources']==load(directory / 'after-apply.json')['sources']
        print(f'explicit_restore: obs={args.version}, phase={mode}, checks={checks}/{checks}, updates={updates}, restored_revision=3',flush=True)
    degraded=json.loads(json.dumps(before))
    degraded['name']+='-degraded'
    degraded['modules']['yx_p4_context']['obs_context_id']=str(uuid.uuid4())
    degraded_active=scenes / f'P4RestoreDegraded{args.version}{args.run}.json'
    assert not degraded_active.exists()
    degraded_active.write_text(json.dumps(degraded),encoding='utf-8')
    degraded_target=directory / 'degraded-target.json'
    degraded_cp=dict(snapshot,context=context(degraded))
    degraded_target.write_text(json.dumps(degraded_cp),encoding='utf-8')
    env.update(YX_P4_RESTORE_SCENARIO='degraded',YX_P4_EVENT_LOG=str(directory/'degraded.tsv'),
        YX_P4_RESTORE_TARGET=str(degraded_target),YX_P4_RESTORE_TARGET_HASH=digest(degraded_target),
        YX_P4_RESTORE_PROTECT=str(directory/'degraded-protection.json'),
        YX_P4_RESTORE_WORK=str(directory/'missing-parent/new-work.json'))
    env['YX_P4_RESTORE_INTENT']=str(directory/'degraded-intent.json')
    assert run_host(host,degraded['name'],env)==0
    trace=(directory/'degraded.tsv').read_text(encoding='utf-8-sig')
    assert '\trestore_summary\tpassed=9 failed=0 applied=1\t' in trace
    assert '\ttx_outcome\trestore_work_checkpoint_failed_preserve_live\t' in trace
    product=next(s for s in load(degraded_active)['sources'] if s['uuid']==scene['uuid'])['settings']['yx_p4_product']
    assert (product['a'],product['b'],product['revision'])==(3,7,3)
    assert not (directory/'missing-parent/new-work.json').exists()
    result=dict(version=args.version,checks=40,normal_restore_updates=1,degraded_accepted_updates=1,
        retry_updates=0,restored_revision=3,dll_sha256=digest(deployed),
        target_sha256=digest(target),protection_sha256=digest(protection),work_sha256=digest(working),
        traces={p:digest(directory/f'{p}.tsv') for p in ('apply','restart','degraded')})
    (directory/'result.json').write_text(json.dumps(result,indent=2))
    print(f'restore_summary: obs={args.version}, checks=40, normal_restore_updates=1, retry_updates=0, postcommit_failure=preserve_live_and_block',flush=True)


if __name__=='__main__':
    main()
