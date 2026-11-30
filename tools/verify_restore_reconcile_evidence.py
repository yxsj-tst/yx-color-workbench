"""Read-only verification of restore interruption/reconciliation evidence."""
import argparse
from run_context_gate_probe import ROOT, digest, load
from run_restore_reconcile_probe import CASES
from full_identity_fixture import product_settings


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='r1')
    parser.add_argument('--full-identity',action='store_true')
    args=parser.parse_args()
    hashes=set()
    for version in ('30','33'):
        summary=load(ROOT/f'restore-reconcile-{version}-{args.run}-summary.json')
        assert len(summary)==8 and sum(r['checks'] for r in summary)==176
        assert {r['case'] for r in summary}==set(CASES)
        for result in summary:
            point,status,saved,tamper=CASES[result['case']]
            directory=ROOT/f'restore-reconcile-{version}-{args.run}-{result["case"]}'
            assert load(directory/'result.json')==result
            assert result['point']==point and result['status']==status
            assert result['reconcile_updates']==0 and result['durable_receipt']==saved
            assert result['durable_revision']==(3 if saved else 2)
            if args.full_identity:
                assert result['full_identity']
                identity=result['identity']
                assert load(directory/'identity-request.json')==identity
                original_scene=next(s for s in load(directory/'before.json')['sources'] if s['id']=='scene')
                normalized_scene=next(s for s in load(directory/'normalized-before.json')['sources'] if s['id']=='scene')
                assert product_settings(original_scene,True)==product_settings(normalized_scene,True)
                warmup=(directory/'warmup.tsv').read_text(encoding='utf-8-sig')
                assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in warmup and '\ttx_applied\t' not in warmup
                target=load(directory/'target.json')
                assert target['installation_id']==identity['installation_id'] and target['filter_instance_id']==identity['filter_instance_id']
                loaded=load(directory/'loaded-before-reconcile.json')
                scene=next(s for s in loaded['sources'] if s['id']=='scene')
                assert scene['uuid']==identity['obs_source_uuid']
                assert loaded['modules']['yx_p4_context']['obs_context_id']==identity['obs_context_id']
                settings=product_settings(scene,True)
                assert settings['p4_filter_instance_id']==identity['filter_instance_id']
                assert settings['yx_p4_product']['revision']==result['durable_revision']
            for filename,sha in result['protected_hashes'].items():
                assert digest(directory/filename)==sha
            for name in ('interrupted','reconcile1','reconcile2'):
                path=directory/f'{name}.tsv'
                assert digest(path)==result['traces'][name]
                trace=path.read_text(encoding='utf-8-sig')
                if name=='interrupted':
                    assert f'\tfault_injection\t{point}\t' in trace
                    assert '\tmodule_unload\t' not in trace
                    assert trace.count('\ttx_applied\t')==int(result['memory_accepted_before_interruption'])
                else:
                    assert f'\trestore_reconcile_status\t{status}\t' in trace
                    assert '\trestore_summary\tpassed=11 failed=0 applied=0\t' in trace
                    assert '\ttx_applied\t' not in trace and '\tgate_check_FAIL\t' not in trace
                    assert '\tmodule_unload\t' in trace
            hashes.add(result['dll_sha256'])
        lost=next(r for r in summary if r['case']=='acceptedunsaved')
        assert lost['memory_accepted_before_interruption'] and not lost['durable_receipt']
        print(f'restore_reconcile_evidence: obs={version}, cases=8/8, checks=176/176, repeated_reconnects=2_per_case, reconcile_updates=0')
        print(f'durability_gap: obs={version}, runtime_accept_before_save=True, loaded_revision=2, durable_receipt=False, recovery_write_latch=blocked')
    assert len(hashes)==1
    print(f'same_dll_sha256={hashes.pop()}')
    print('restore_reconciler_emits_no_commit_ack; classification_does_not_prove_never_executed')
    if args.full_identity:
        print('identity_scope=installation/context/source/filter; state_container=SDK_filter_settings')


if __name__=='__main__':
    main()
