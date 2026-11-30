"""Read-only verification of scratch explicit restore artifacts."""
import argparse
from run_context_gate_probe import ROOT, digest, load
from run_revision_transaction_probe import state_hash


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='r1')
    args=parser.parse_args()
    hashes=set()
    for version in ('30','33'):
        directory=ROOT/f'restore-{version}-{args.run}'
        result=load(directory/'result.json')
        assert result['checks']==40 and result['normal_restore_updates']==1 and result['retry_updates']==0
        assert result['degraded_accepted_updates']==1 and result['restored_revision']==3
        for filename,key in (('target.json','target_sha256'),('pre-restore.json','protection_sha256'),('new-work.json','work_sha256')):
            assert digest(directory/filename)==result[key]
        target,pre,work=(load(directory/p) for p in ('target.json','pre-restore.json','new-work.json'))
        assert target['params']==work['params']=={'a':3,'b':7}
        assert pre['params']=={'a':33,'b':44}
        assert (target['observed_revision'],pre['observed_revision'],work['observed_revision'])==(0,2,3)
        assert pre['state_hash']==state_hash(33,44) and work['state_hash']==state_hash(3,7)
        assert target['context']==pre['context']==work['context']
        assert target['source_uuid']==pre['source_uuid']==work['source_uuid']
        assert all(cp['approval']=='not_approved' for cp in (target,pre,work))
        after=load(directory/'after-apply.json')
        before=load(directory/'before.json')
        scene=next(s for s in after['sources'] if s['id']=='scene')
        state=scene['settings'].pop('yx_p4_product')
        previous=next(s for s in before['sources'] if s['uuid']==scene['uuid'])['settings'].pop('yx_p4_product')
        assert after['sources']==before['sources']
        assert state['receipts']['existing-history']==previous['receipts']['existing-history']
        assert state['receipts']['restore1']['result_revision']==3
        assert (state['a'],state['b'],state['revision'])==(3,7,3)
        for phase,checks,updates in (('apply',21,1),('restart',10,0),('degraded',9,1)):
            path=directory/f'{phase}.tsv'
            assert digest(path)==result['traces'][phase]
            trace=path.read_text(encoding='utf-8-sig')
            assert f'\trestore_summary\tpassed={checks} failed=0 applied={updates}\t' in trace
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            assert trace.count('\ttx_applied\t')==updates
            if updates:
                assert trace.index('\trestore_protection\tvalidated_before_submit\t')<trace.index('\ttx_applied\t')
        assert not (directory/'missing-parent/new-work.json').exists()
        hashes.add(result['dll_sha256'])
        print(f'restore_evidence: obs={version}, checks=40/40, normal_restore_updates=1, retry_updates=0, revision=2_to_3, postcommit_failure=preserve_live_and_block')
    assert len(hashes)==1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=no_render_serialized_restore; crash_durability_renderer_atomicity_and_persistent_degraded_recovery=unverified')


if __name__=='__main__':
    main()
