"""Read-only verification of process-save completion and false-success tests."""
import argparse
from run_context_gate_probe import ROOT,digest,load
from run_persistence_confirm_probe import CASES
from full_identity_fixture import product_settings


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='r1')
    parser.add_argument('--full-identity',action='store_true')
    args=parser.parse_args()
    hashes=set()
    for version in ('30','33'):
        summary=load(ROOT/f'persistence-{version}-{args.run}-all-summary.json')
        assert summary['cases']==9 and summary['checks']==235
        assert {r['case'] for r in summary['results']}==set(CASES)
        for result in summary['results']:
            case=result['case']
            point,begin_status,query_status,tamper=CASES[case]
            directory=ROOT/f'persistence-{version}-{args.run}-{case}'
            assert load(directory/'result.json')==result
            assert result['query_updates']==0 and result['query_status']==query_status
            assert result['checks']==(20 if point else 31)
            if args.full_identity:
                assert result['full_identity']
                assert load(directory/'identity-request.json')==result['identity']
                original_scene=next(s for s in load(directory/'before.json')['sources'] if s['id']=='scene')
                normalized_scene=next(s for s in load(directory/'normalized-before.json')['sources'] if s['id']=='scene')
                assert product_settings(original_scene,True)==product_settings(normalized_scene,True)
                warmup=(directory/'warmup.tsv').read_text(encoding='utf-8-sig')
                assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in warmup and '\ttx_applied\t' not in warmup
            for filename,sha in result['evidence_hashes'].items():
                assert digest(directory/filename)==sha
            for name in ('begin','query1','query2'):
                path=directory/f'{name}.tsv'
                assert digest(path)==result['traces'][name]
                log=path.read_text(encoding='utf-8-sig')
                assert '\tgate_check_FAIL\t' not in log
                if name=='begin':
                    assert log.count('\ttx_applied\t')==1
                    emitted='\tpersist_committed\t' in log
                    assert emitted==result['committed_emitted']==(case in ('success','committed','badreport','badwork'))
                    if emitted:
                        assert log.index('\tpersist_observation\tdisk_state_receipt_and_work_verified\t')<log.index('\tpersist_committed\t')
                    if point:
                        assert result['begin_exit']==77 and f'\tfault_injection\t{point}\t' in log
                        assert '\tmodule_unload\t' not in log
                    else:
                        assert result['begin_exit']==0
                        assert '\tpersist_summary\tpassed=11 failed=0 applied=1\t' in log
                        assert f'\tpersist_state\t{begin_status}\t' in log
                else:
                    assert f'\tpersist_query\t{query_status}\t' in log
                    assert '\tpersist_summary\tpassed=10 failed=0 applied=0\t' in log
                    assert '\ttx_applied\t' not in log and '\tpersist_committed\t' not in log
                    assert '\tmodule_unload\t' in log
            loaded=load(directory/'loaded-before-query.json')
            scene=next(s for s in loaded['sources'] if s['id']=='scene')
            state=product_settings(scene,args.full_identity)['yx_p4_product']
            if args.full_identity:
                identity=result['identity']
                assert scene['uuid']==identity['obs_source_uuid']
                assert product_settings(scene,True)['p4_filter_instance_id']==identity['filter_instance_id']
            assert state['revision']==result['loaded_revision']==(2 if case=='beforesave' else 3)
            if case in ('success','reportsaved','committed'):
                report=load(directory/'completion.json')
                assert report['revision']==state['revision']==3
                assert report['state_hash']==state['state_hash']
                assert report['scope']=='process_restart_readback_not_power_loss'
                assert report['work_sha256']==digest(directory/'work.json')
                assert report['intent_sha256']==digest(directory/'intent.json')
                assert report['protection_sha256']==digest(directory/'protection.json')
                if args.full_identity:
                    assert report['installation_id']==identity['installation_id'] and report['filter_instance_id']==identity['filter_instance_id']
                    assert report['context']==identity['obs_context_id'] and report['source_uuid']==identity['obs_source_uuid']
            hashes.add(result['dll_sha256'])
        print(f'persistence_evidence: obs={version}, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True')
    assert len(hashes)==1
    print(f'same_dll_sha256={hashes.pop()}')
    print('confirmation_scope=OBS_file_and_receipt_readback_plus_completion_record; power_loss_durability=unverified')
    if args.full_identity:
        print('identity_scope=installation/context/source/filter; state_container=SDK_filter_settings')


if __name__=='__main__':
    main()
