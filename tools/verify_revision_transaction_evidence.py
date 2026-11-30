"""Read-only verification of no-render transaction and snapshot evidence."""
import argparse
from run_context_gate_probe import ROOT, digest, load
from run_revision_transaction_probe import state_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='r1')
    args = parser.parse_args()
    hashes = set()
    for version in ('30', '33'):
        directory = ROOT / f'transaction-{version}-{args.run}'
        result = load(directory / 'result.json')
        assert result['checks'] == 40 and result['applied_updates'] == 2 and result['final_revision'] == 2
        assert digest(directory / 'product-checkpoint.json') == result['snapshot_sha256']
        cp = load(directory / 'product-checkpoint.json')
        assert set(cp) == {'schema','approval','context','source_uuid','algorithm','input',
                           'parameter_schema','state_hash','observed_revision','params'}
        assert cp['params'] == {'a':3, 'b':7} and cp['state_hash'] == state_hash(3,7)
        assert cp['observed_revision'] == 0 and cp['approval'] == 'not_approved'
        assert cp['context'] == result['context'] and cp['source_uuid'] == result['source_uuid']
        assert not (directory / 'invalid-checkpoint.json').exists()
        after = load(directory / 'after-apply.json')
        before = load(directory / 'before.json')
        state = next(s for s in after['sources'] if s['uuid'] == result['source_uuid'])['settings'].pop('yx_p4_product')
        next(s for s in before['sources'] if s['uuid'] == result['source_uuid'])['settings'].pop('yx_p4_product')
        assert before['sources'] == after['sources']
        assert (state['a'],state['b'],state['revision']) == (33,44,2)
        assert state['state_hash'] == state_hash(33,44) == result['final_state_hash']
        assert set(state['receipts']) == {'c1','c2'}
        for phase, checks, updates in (('apply',23,2),('restart',10,0),('corrupt',7,0)):
            path = directory / f'{phase}.tsv'
            assert digest(path) == result['traces'][phase]
            trace = path.read_text(encoding='utf-8-sig')
            assert f'\ttx_summary\tpassed={checks} failed=0 applied={updates}\t' in trace
            assert trace.count('\ttx_applied\t') == updates
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
        hashes.add(result['dll_sha256'])
        print(f'revision_evidence: obs={version}, checks=40/40, accepted_updates=2, retries_and_corrupt_updates=0, checkpoint=product_only_unapproved')
    assert len(hashes) == 1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=serialized_no_render_scratch_state; renderer_concurrency_crash_durability_and_real_filter_identity=unverified')


if __name__ == '__main__':
    main()
