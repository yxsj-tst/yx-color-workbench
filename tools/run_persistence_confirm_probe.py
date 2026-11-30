"""Verify process-restart save confirmation in isolated portable OBS only."""
import argparse
import json
import os
import re
import shutil
import uuid
import hashlib
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context
from full_identity_fixture import attach_filter, product_settings
from command_result_codec import RecoveryResultGate,encode,decode


def verify_result_stream(path,request_id,binding,operation,outcomes,request_hash):
    lines=path.read_text(encoding='utf-8').splitlines()
    assert len(lines)==len(outcomes)
    gate=RecoveryResultGate()
    for raw,outcome in zip(lines,outcomes):
        message=gate.consume(raw,request_id=request_id,command_id='restore1',requested_binding=binding,
                             expected_request_hash=request_hash)
        assert message['operation']==operation and message['outcome']==outcome
        assert decode(encode(message))==message and gate.write_gate=='blocked'
        if message['execution_status']=='accepted':assert message['result']['revision']==3
        if message['request_status']=='rejected':
            assert operation=='query' and message['result'] is None and message['observed'] is None
    return digest(path)

CASES={
    'success':(None,'committed_unconfirmed','committed_unconfirmed',None),
    'beforesave':('persist_before_save',None,'restore_incomplete_or_divergent',None),
    'verified':('persist_verified',None,'saved_no_completion_record',None),
    'reportsaved':('persist_report_saved',None,'committed_unconfirmed',None),
    'committed':('persist_committed',None,'committed_unconfirmed',None),
    'recordfailure':(None,'completion_record_failed','saved_no_completion_record',None),
    'readtimeout':(None,'persistence_unknown','disk_live_mismatch',None),
    'badreport':(None,'committed_unconfirmed','invalid_completion_record','report'),
    'badwork':(None,'committed_unconfirmed','restore_incomplete_or_divergent','work'),
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',choices=['30','33'],required=True)
    parser.add_argument('--run',required=True)
    parser.add_argument('--case',choices=['all',*CASES],default='all')
    parser.add_argument('--full-identity',action='store_true')
    parser.add_argument('--identity-query-mismatch',choices=['installation','filter'])
    parser.add_argument('--disk-identity-mismatch',choices=['filter','duplicate'])
    parser.add_argument('--emit-results',action='store_true')
    args=parser.parse_args()
    if args.emit_results and not args.full_identity:parser.error('--emit-results requires --full-identity')
    if args.identity_query_mismatch and (not args.full_identity or args.case!='success'):
        parser.error('identity query mismatch requires --full-identity --case success')
    if args.disk_identity_mismatch and (not args.full_identity or args.case!='success' or args.identity_query_mismatch):
        parser.error('disk identity mismatch requires --full-identity --case success without query mismatch')
    assert re.fullmatch(r'[a-zA-Z0-9]+',args.run)
    host=ROOT if args.version=='30' else ROOT/'obs-33.0.3'
    scenes=host/'config/obs-studio/basic/scenes'
    deployed=(host/'obs-plugins/64bit/p4-context-probe.dll' if args.version=='30'
              else host/'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll',deployed)
    results=[]
    selected=CASES if args.case=='all' else {args.case:CASES[args.case]}
    for case,(point,begin_expected,query_expected,tamper) in selected.items():
        if args.disk_identity_mismatch:
            begin_expected,query_expected='persistence_unknown','disk_live_mismatch'
        directory=ROOT/f'persistence-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing={p:digest(p) for p in scenes.glob('*.json')}
        fixture=load(ROOT/f'restore-{args.version}-r1/before.json')
        fixture['name']=f'P4-Persistence-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id']=str(uuid.uuid4())
        if args.full_identity:
            anchor,request_path,identity=attach_filter(fixture,host,directory)
        active=scenes/f'P4Persistence{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture),encoding='utf-8')
        (directory/'before.json').write_text(json.dumps(fixture),encoding='utf-8')
        cp=load(ROOT/f'restore-{args.version}-r1/target.json')
        cp['context']=context(fixture)
        if args.full_identity:
            cp.update(installation_id=identity['installation_id'],filter_instance_id=identity['filter_instance_id'])
        target=directory/'target.json'
        target.write_text(json.dumps(cp),encoding='utf-8')
        protection,work,intent=(directory/p for p in ('protection.json','work.json','intent.json'))
        report=(directory/'missing-parent/completion.json' if case=='recordfailure' else directory/'completion.json')
        env={k:v for k,v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1',YX_P4_RECOVERY_SCENARIO='1',YX_P4_SCENES=str(scenes),
            YX_P4_PERSIST_SCENARIO='begin',YX_P4_PERSIST_REPORT=str(report),
            YX_P4_PERSIST_EXPECTED=begin_expected or 'interrupted',YX_P4_ACTIVE_FILE=str(active),
            YX_P4_RESTORE_TARGET=str(target),YX_P4_RESTORE_TARGET_HASH=digest(target),
            YX_P4_RESTORE_PROTECT=str(protection),YX_P4_RESTORE_WORK=str(work),YX_P4_RESTORE_INTENT=str(intent),
            YX_P4_EVENT_LOG=str(directory/'begin.tsv'))
        if args.full_identity:
            env.update(YX_P4_FULL_IDENTITY='1',YX_P4_INSTALLATION_ANCHOR=str(anchor),YX_P4_IDENTITY_REQUEST=str(request_path))
        stream_hashes={}
        if args.emit_results:
            env.update(YX_P4_RESULT_STREAM=str(directory/'begin.results.jsonl'),YX_P4_RESULT_REQUEST_ID=str(uuid.uuid4()))
            canonical=(f'installation={identity["installation_id"]};context={identity["obs_context_id"]};'
                f'source={identity["obs_source_uuid"]};filter={identity["filter_instance_id"]};input=scratch-input-v0;base=2;a=3;b=7')
            expected_request_hash=hashlib.sha256(canonical.encode('ascii')).hexdigest()
        observation=None
        if args.disk_identity_mismatch:
            observed=json.loads(json.dumps(fixture))
            observed_scene=next(s for s in observed['sources'] if s['id']=='scene')
            observed_state=product_settings(observed_scene,True)['yx_p4_product']
            observed_state.update(a=3,b=7,revision=3,state_hash=cp['state_hash'])
            canonical=(f'installation={identity["installation_id"]};context={identity["obs_context_id"]};'
                f'source={identity["obs_source_uuid"]};filter={identity["filter_instance_id"]};input=scratch-input-v0;base=2;a=3;b=7')
            observed_state['receipts']['restore1']=dict(request_hash=hashlib.sha256(canonical.encode('ascii')).hexdigest(),
                result_revision=3,result_hash=cp['state_hash'])
            if args.disk_identity_mismatch=='filter':
                observed_scene['filters'][0]['settings']['p4_filter_instance_id']=str(uuid.uuid4())
            else:
                second=json.loads(json.dumps(observed_scene['filters'][0]))
                second['settings']['p4_filter_instance_id']=str(uuid.uuid4())
                observed_scene['filters'].append(second)
            observation=directory/'wrong-filter-observation.json'
            observation.write_text(json.dumps(observed),encoding='utf-8')
            env['YX_P4_ACTIVE_FILE']=str(observation)
        if point: env.update(YX_P4_INTERRUPT_MODE='terminate',YX_P4_INTERRUPT_AT=point)
        if case=='readtimeout':
            # Simulate unavailable observation, not a disk-full or failed-save guarantee.
            env['YX_P4_ACTIVE_FILE']=str(directory/'unavailable-scene.json')
        if args.full_identity:
            warmup=dict(env)
            warmup.pop('YX_P4_PERSIST_SCENARIO')
            warmup.pop('YX_P4_INTERRUPT_AT',None)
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
        assert run_host(host,fixture['name'],env)==(77 if point else 0)
        begin=(directory/'begin.tsv').read_text(encoding='utf-8-sig')
        assert begin.count('\ttx_applied\t')==1 and '\tgate_check_FAIL\t' not in begin
        emitted='\tpersist_committed\t' in begin
        expected_emitted=case in ('success','committed','badreport','badwork') and not args.disk_identity_mismatch
        assert emitted==expected_emitted
        if args.emit_results:
            outcomes=['accepted']+(['committed'] if emitted else ([] if point else ['unknown']))
            stream_hashes['begin']=verify_result_stream(directory/'begin.results.jsonl',env['YX_P4_RESULT_REQUEST_ID'],identity,
                'submit',outcomes,expected_request_hash)
        if emitted:
            assert begin.index('\tpersist_observation\tdisk_state_receipt_and_work_verified\t')<begin.index('\tpersist_committed\t')
            assert report.exists()
        if point:
            assert f'\tfault_injection\t{point}\t' in begin and '\tmodule_unload\t' not in begin
        else:
            assert '\tpersist_summary\tpassed=11 failed=0 applied=1\t' in begin
            assert f'\tpersist_state\t{begin_expected}\t' in begin
            assert '\tmodule_unload\t' in begin
        loaded=load(active)
        product=product_settings(next(s for s in loaded['sources'] if s['id']=='scene'),args.full_identity)['yx_p4_product']
        expected_revision=2 if case=='beforesave' else 3
        assert (product['a'],product['b'],product['revision'])==((33,44,2) if expected_revision==2 else (3,7,3))
        assert ('restore1' in product['receipts'])==(expected_revision==3)
        comparison=json.loads(json.dumps(loaded))
        original=json.loads(json.dumps(fixture))
        comparison_scene=next(s for s in comparison['sources'] if s['id']=='scene')
        original_scene=next(s for s in original['sources'] if s['id']=='scene')
        product_settings(comparison_scene,args.full_identity).pop('yx_p4_product')
        original_product=product_settings(original_scene,args.full_identity).pop('yx_p4_product')
        if args.full_identity:
            assert product_settings(comparison_scene,True)==product_settings(original_scene,True)
            comparison_scene.pop('filters'); original_scene.pop('filters')
        assert comparison['sources']==original['sources']
        assert product['receipts']['existing-history']==original_product['receipts']['existing-history']
        (directory/'loaded-before-query.json').write_text(json.dumps(loaded),encoding='utf-8')
        if report.exists():
            record=load(report)
            assert record['revision']==3 and record['state_hash']==product['state_hash']
            assert record['scope']=='process_restart_readback_not_power_loss'
            if args.full_identity:
                assert record['installation_id']==identity['installation_id'] and record['filter_instance_id']==identity['filter_instance_id']
                for checkpoint in (protection,work,intent):
                    payload=load(checkpoint)
                    assert payload['installation_id']==identity['installation_id'] and payload['filter_instance_id']==identity['filter_instance_id']
            assert 'must-not-export' not in report.read_text()
        if tamper:
            path=report if tamper=='report' else work
            shutil.copy2(path,directory/'before-tamper.json')
            path.write_text('{ corrupt confirmation evidence')
        if args.identity_query_mismatch:
            shutil.copy2(request_path,directory/'original-request.json')
            changed=load(request_path)
            changed['installation_id' if args.identity_query_mismatch=='installation' else 'filter_instance_id']=str(uuid.uuid4())
            request_path.write_text(json.dumps(changed),encoding='utf-8')
            query_expected='identity_mismatch'
        protected={p:digest(p) for p in (target,protection,work,intent,report) if p.exists()}
        if observation:protected[observation]=digest(observation)
        report_existed=report.exists()
        env.pop('YX_P4_INTERRUPT_AT',None)
        env.update(YX_P4_PERSIST_SCENARIO='query',YX_P4_PERSIST_EXPECTED=query_expected)
        for attempt in (1,2):
            env['YX_P4_EVENT_LOG']=str(directory/f'query{attempt}.tsv')
            if args.emit_results:
                env.update(YX_P4_RESULT_STREAM=str(directory/f'query{attempt}.results.jsonl'),YX_P4_RESULT_REQUEST_ID=str(uuid.uuid4()))
            assert run_host(host,fixture['name'],env)==0
            log=(directory/f'query{attempt}.tsv').read_text(encoding='utf-8-sig')
            assert f'\tpersist_query\t{query_expected}\t' in log
            assert '\tpersist_summary\tpassed=10 failed=0 applied=0\t' in log
            assert '\ttx_applied\t' not in log and '\tpersist_committed\t' not in log
            assert '\tmodule_unload\t' in log
            if args.emit_results:
                outcome='committed' if query_expected=='committed_unconfirmed' else 'unknown'
                stream_hashes[f'query{attempt}']=verify_result_stream(directory/f'query{attempt}.results.jsonl',
                    env['YX_P4_RESULT_REQUEST_ID'],load(request_path),'query',[outcome],expected_request_hash)
            assert load(active)['sources']==loaded['sources'] and context(load(active))==context(fixture)
            assert all(digest(p)==sha for p,sha in protected.items())
            assert report.exists()==report_existed
            assert all(digest(p)==sha for p,sha in existing.items())
        result=dict(case=case,checks=20+(0 if point else 11),begin_exit=77 if point else 0,
            full_identity=args.full_identity,identity=identity if args.full_identity else None,
            identity_query_mismatch=args.identity_query_mismatch,
            disk_identity_mismatch=args.disk_identity_mismatch,
            structured_results=args.emit_results,result_stream_hashes=stream_hashes,
            committed_emitted=emitted,begin_status=begin_expected,query_status=query_expected,
            loaded_revision=expected_revision,query_updates=0,dll_sha256=digest(deployed),
            evidence_hashes={str(p.relative_to(directory)):sha for p,sha in protected.items()},
            traces={p:digest(directory/f'{p}.tsv') for p in ('begin','query1','query2')})
        (directory/'result.json').write_text(json.dumps(result,indent=2))
        results.append(result)
        print(f'persistence_case: obs={args.version}, case={case}, committed_emitted={emitted}, query={query_expected}, checks={result["checks"]}, query_updates=0',flush=True)
    summary=dict(version=args.version,cases=len(results),checks=sum(r['checks'] for r in results),results=results)
    destination=ROOT/f'persistence-{args.version}-{args.run}-{args.case}-summary.json'
    assert not destination.exists()
    destination.write_text(json.dumps(summary,indent=2))
    print(f'persistence_summary: obs={args.version}, cases={len(results)}, checks={summary["checks"]}, query_updates=0',flush=True)


if __name__=='__main__':
    main()
