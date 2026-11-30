"""Offline verification of retained readback snapshots and recovery responses."""
import argparse

import command_request_codec as request
import command_result_codec as response
from restore_recovery_service import strict_json
from run_context_gate_probe import ROOT, digest, load
from run_restore_recovery_probe import PROOF_CASES


def product(scene, binding):
    sources = [s for s in scene['sources'] if s.get('uuid') == binding['obs_source_uuid']]
    assert len(sources) == 1
    filters = [f for f in sources[0]['filters'] if f['id'] == 'p4-identity-filter']
    assert len(filters) == 1 and filters[0]['settings']['p4_filter_instance_id'] == binding['filter_instance_id']
    return filters[0]['settings']['yx_p4_product']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    dlls = set()
    for version in ('30', '33'):
        directory = ROOT/f'resource-recovery-{version}-{args.run}'
        summary = load(directory/'result.json')
        dlls.add(summary['dll_sha256'])
        assert summary['restart_queries'] == 3 and summary['query_parameter_updates'] == summary['automatic_replays'] == 0
        assert [r['case'] for r in summary['proof_cases']] == list(PROOF_CASES)
        query = request.validate(load(directory/'restart-query.batch.json')['entries'][0]['request'])
        raw = (directory/'restart-query.results.jsonl').read_text().strip()
        observed = response.RecoveryResultGate().consume(raw, request_id=query['request_id'], command_id=query['command_id'],
                    requested_binding=query['requested_binding'], expected_request_hash=query['expected_request_hash'])
        assert observed['execution_status'] == 'accepted'
        snapshot = product(load(directory/'restart-query.scene.json'), query['requested_binding'])
        assert snapshot['revision'] == observed['observed']['revision'] == 3
        assert snapshot['receipts'][query['command_id']]['request_hash'] == query['expected_request_hash']
        for row in summary['proof_cases']:
            root = directory/row['case']
            for name, sha in row['proof_inventory'].items():
                assert digest(root/name) == sha
            assert digest(root/'reconciled.json') == row['response_sha256']
            reconciled = response.decode((root/'reconciled.json').read_text())
            assert reconciled['request_id'] == query['request_id'] and reconciled['result'] == observed['result']
            assert reconciled['outcome'] == ('committed' if row['case'] == 'complete' else 'unknown')
            assert reconciled['execution_status'] == 'accepted' and reconciled['write_gate'] == 'blocked'
            if row['case'] == 'complete':
                proof = strict_json((root/'completion.json').read_bytes())
                assert proof['request_hash'] == query['expected_request_hash'] and proof['result'] == observed['result']
                assert proof['persistence_scope'] == 'process_restart_readback'
                for kind, path in (('target', 'target.json'), ('protection', 'protection.json'),
                                   ('intent', 'intent.json'), ('working', 'working.json')):
                    assert proof['evidence_hashes'][kind] == digest(root/path)
        assert len(summary['interruptions']) == 2
        for row in summary['interruptions']:
            name = row['case']
            assert digest(directory/name/'reconciled.json') == row['response_sha256']
            final = response.decode((directory/name/'reconciled.json').read_text())
            assert final['outcome'] == final['execution_status'] == 'unknown' and final['result'] is None
            assert final['write_gate'] == 'blocked' and final['observed']['revision'] == 2
            trace = (directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
            assert f'\tfault_injection\t{row["point"]}\t' in trace
            assert trace.count('\ttx_applied\t') == row['execution_updates']
            assert not (directory/f'{name}.results.jsonl').exists()
            saved = product(load(directory/f'{name}-query.scene.json'), query['requested_binding'])
            assert saved['revision'] == 2 and query['command_id'] not in saved['receipts']
        for name in ('restart-query', 'intent-interrupt-query', 'unsaved-interrupt-query'):
            trace = (directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            assert '\ttx_applied\t' not in trace and 'failed=0 applied=0\t' in trace
        for name, sha in summary['scene_snapshots'].items():
            assert digest(directory/name) == sha
        print(f'resource_recovery_evidence: obs={version}, proof_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, no_false_committed=True')
    assert len(dlls) == 1
    print('same_dll_sha256=' + next(iter(dlls)))
    print('confirmation_scope=process_restart_readback; production_catalog_auth_power_loss_and_historical_commit=unverified')


if __name__ == '__main__':
    main()
