"""Interrupt disposable restore hosts, then perform two read-only reconciliations."""
import argparse
import json
import os
import re
import shutil
import uuid
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context
from full_identity_fixture import attach_filter,product_settings

CASES={
    'protected':('restore_protected','protection_without_intent',False,None),
    'intent':('restore_intent','pre_state_no_durable_ack',False,None),
    'acceptedunsaved':('restore_accepted_unsaved','pre_state_no_durable_ack',False,None),
    'acceptedsaved':('restore_accepted_saved','applied_missing_work_checkpoint',True,None),
    'worksaved':('restore_work_saved','completed_unconfirmed',True,None),
    'badintent':('restore_accepted_saved','invalid_intent',True,'intent'),
    'badprotection':('restore_accepted_saved','invalid_protection',True,'protection'),
    'badwork':('restore_work_saved','invalid_work_checkpoint',True,'working'),
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',choices=['30','33'],required=True)
    parser.add_argument('--run',required=True)
    parser.add_argument('--full-identity',action='store_true')
    args=parser.parse_args()
    assert re.fullmatch(r'[a-zA-Z0-9]+',args.run)
    host=ROOT if args.version=='30' else ROOT/'obs-33.0.3'
    scenes=host/'config/obs-studio/basic/scenes'
    deployed=(host/'obs-plugins/64bit/p4-context-probe.dll' if args.version=='30'
              else host/'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll',deployed)
    results=[]
    for case,(point,status,saved,tamper) in CASES.items():
        directory=ROOT/f'restore-reconcile-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing={p:digest(p) for p in scenes.glob('*.json')}
        fixture=load(ROOT/f'restore-{args.version}-r1/before.json')
        fixture['name']=f'P4-RestoreReconcile-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id']=str(uuid.uuid4())
        if args.full_identity:anchor,request_path,identity=attach_filter(fixture,host,directory)
        active=scenes/f'P4RestoreReconcile{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture),encoding='utf-8')
        (directory/'before.json').write_text(json.dumps(fixture),encoding='utf-8')
        target=directory/'target.json'
        cp=load(ROOT/f'restore-{args.version}-r1/target.json')
        cp['context']=context(fixture)
        if args.full_identity:
            cp.update(installation_id=identity['installation_id'],filter_instance_id=identity['filter_instance_id'])
        target.write_text(json.dumps(cp),encoding='utf-8')
        protection,working,intent=(directory/p for p in ('protection.json','working.json','intent.json'))
        env={k:v for k,v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1',YX_P4_RECOVERY_SCENARIO='1',YX_P4_SCENES=str(scenes),
            YX_P4_RESTORE_SCENARIO='interrupt',YX_P4_RESTORE_TARGET=str(target),
            YX_P4_RESTORE_TARGET_HASH=digest(target),YX_P4_RESTORE_PROTECT=str(protection),
            YX_P4_RESTORE_WORK=str(working),YX_P4_RESTORE_INTENT=str(intent),
            YX_P4_INTERRUPT_MODE='terminate',YX_P4_INTERRUPT_AT=point,
            YX_P4_EVENT_LOG=str(directory/'interrupted.tsv'))
        if args.full_identity:
            env.update(YX_P4_FULL_IDENTITY='1',YX_P4_INSTALLATION_ANCHOR=str(anchor),YX_P4_IDENTITY_REQUEST=str(request_path))
            # Canonicalize the new filter through OBS itself before fault tests.
            # Do not discard fields from the later strict source-array comparison.
            warmup=dict(env)
            warmup.pop('YX_P4_RESTORE_SCENARIO')
            warmup.pop('YX_P4_INTERRUPT_AT')
            warmup['YX_P4_EVENT_LOG']=str(directory/'warmup.tsv')
            assert run_host(host,fixture['name'],warmup)==0
            normalized=load(active)
            normal_scene=next(s for s in normalized['sources'] if s['id']=='scene')
            initial_scene=next(s for s in fixture['sources'] if s['id']=='scene')
            assert product_settings(normal_scene,True)==product_settings(initial_scene,True)
            assert normal_scene['settings']==initial_scene['settings'] and context(normalized)==context(fixture)
            warmup_log=(directory/'warmup.tsv').read_text(encoding='utf-8-sig')
            assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in warmup_log
            assert '\ttx_applied\t' not in warmup_log and '\twrite_applied\t' not in warmup_log
            (directory/'normalized-before.json').write_text(json.dumps(normalized),encoding='utf-8')
        assert run_host(host,fixture['name'],env)==77
        trace=(directory/'interrupted.tsv').read_text(encoding='utf-8-sig')
        assert f'\tfault_injection\t{point}\t' in trace and '\tmodule_unload\t' not in trace
        memory_accepted=point not in ('restore_protected','restore_intent')
        assert trace.count('\ttx_applied\t')==int(memory_accepted)
        after=load(active)
        scene=next(s for s in after['sources'] if s['id']=='scene')
        product=product_settings(scene,args.full_identity)['yx_p4_product']
        assert (product['a'],product['b'],product['revision'])==((3,7,3) if saved else (33,44,2))
        assert ('restore1' in product['receipts'])==saved
        (directory/'loaded-before-reconcile.json').write_text(json.dumps(after),encoding='utf-8')
        if tamper:
            path={'intent':intent,'protection':protection,'working':working}[tamper]
            shutil.copy2(path,directory/'before-tamper.json')
            path.write_text('{ deliberately corrupt reconciliation evidence')
        protected={p:digest(p) for p in (target,protection,working,intent) if p.exists()}
        identity_hashes={p:digest(p) for p in (anchor,request_path)} if args.full_identity else {}
        env.pop('YX_P4_INTERRUPT_AT')
        env.update(YX_P4_RESTORE_SCENARIO='reconcile',YX_P4_RESTORE_EXPECTED=status)
        for attempt in (1,2):
            path=directory/f'reconcile{attempt}.tsv'
            env['YX_P4_EVENT_LOG']=str(path)
            assert run_host(host,fixture['name'],env)==0
            log=path.read_text(encoding='utf-8-sig')
            assert f'\trestore_reconcile_status\t{status}\t' in log
            assert '\trestore_summary\tpassed=11 failed=0 applied=0\t' in log
            assert '\tgate_check_FAIL\t' not in log and '\ttx_applied\t' not in log
            assert '\tmodule_unload\t' in log
            assert load(active)['sources']==after['sources'] and context(load(active))==context(fixture)
            assert all(digest(p)==sha for p,sha in protected.items())
            assert all(digest(p)==sha for p,sha in existing.items())
            assert all(digest(p)==sha for p,sha in identity_hashes.items())
        result=dict(case=case,point=point,status=status,checks=22,reconcile_updates=0,
            full_identity=args.full_identity,identity=identity if args.full_identity else None,
            memory_accepted_before_interruption=memory_accepted,durable_revision=product['revision'],
            durable_receipt=saved,dll_sha256=digest(deployed),protected_hashes={p.name:sha for p,sha in protected.items()},
            traces={p:digest(directory/f'{p}.tsv') for p in ('interrupted','reconcile1','reconcile2')})
        (directory/'result.json').write_text(json.dumps(result,indent=2))
        results.append(result)
        print(f'restore_reconcile: obs={args.version}, case={case}, status={status}, checks=22/22, updates=0, durable_revision={product["revision"]}',flush=True)
    (ROOT/f'restore-reconcile-{args.version}-{args.run}-summary.json').write_text(json.dumps(results,indent=2))
    print(f'restore_reconcile_summary: obs={args.version}, cases=8, checks=176, reconcile_updates=0',flush=True)


if __name__=='__main__':
    main()
