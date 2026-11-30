"""Read-only checks of resource-backed OBS restore artifacts."""
import argparse
import copy
from pathlib import Path

import command_request_codec as request
from command_result_codec import RecoveryResultGate
from full_identity_fixture import product_settings
from run_context_gate_probe import ROOT, digest, load
from run_restore_resource_probe import CASES


def state(payload):
    return product_settings(next(s for s in payload['sources'] if s['id'] == 'scene'), True)['yx_p4_product']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    dlls = set()
    for version in ('30', '33'):
        summary = load(ROOT/f'restore-resource-{version}-{args.run}-summary.json')
        assert summary['cases'] == len(CASES)
        assert [r['case'] for r in summary['results']] == list(CASES)
        responses, updates = 0, 0
        for row in summary['results']:
            case = row['case']
            directory = ROOT/f'restore-resource-{version}-{args.run}-{case}'
            assert load(directory/'result.json') == row
            dlls.add(row['dll_sha256'])
            for filename, key in [('execute.batch.json', 'batch_pin'), ('execute.tsv', 'trace_sha256'),
                                  ('execute.results.jsonl', 'response_sha256'), ('before.json', 'before_sha256'),
                                  ('after.json', 'after_sha256')]:
                assert digest(directory/filename) == row[key]
            trace = (directory/'execute.tsv').read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            expected_updates = int(case in ('success', 'workfailure'))
            assert row['updates'] == trace.count('\ttx_applied\t') == expected_updates
            entries = load(directory/'execute.batch.json')['entries']
            lines = (directory/'execute.results.jsonl').read_text().splitlines()
            assert len(entries) == len(lines) == row['responses']
            for index, (entry, raw) in enumerate(zip(entries, lines)):
                sent = request.validate(entry['request'])
                expected_hash = request.semantic_hash(sent) if sent['operation'] == 'submit' else sent['expected_request_hash']
                gate = RecoveryResultGate()
                result = gate.consume(raw, request_id=sent['request_id'], command_id=sent['command_id'],
                                      requested_binding=sent['requested_binding'], expected_request_hash=expected_hash)
                assert gate.write_gate == 'blocked' and result['outcome'] != 'committed'
                expected_outcome = (['accepted', 'accepted', 'accepted', 'rejected', 'accepted'][index]
                                    if case == 'success' else ['unknown', 'accepted'][index]
                                    if case == 'workfailure' else 'rejected')
                assert result['outcome'] == expected_outcome
                if case == 'workfailure' and index == 0:
                    assert result['execution_status'] == 'accepted' and result['persistence_status'] == 'unknown'
                    assert result['result']['revision'] == 3
            before, after = load(directory/'before.json'), load(directory/'after.json')
            if expected_updates:
                assert (state(after)['a'], state(after)['b'], state(after)['revision']) == (3, 7, 3)
                sent = entries[0]['request']
                ack = state(after)['receipts'][sent['command_id']]
                assert ack['request_hash'] == request.semantic_hash(sent)
                assert state(after)['receipts']['existing-history'] == state(before)['receipts']['existing-history']
                intent = load(Path(entries[0]['resources']['intent_path']))
                assert intent['request_hash'] == request.semantic_hash(sent)
            else:
                assert before['sources'] == after['sources']
            left, right = copy.deepcopy(before), copy.deepcopy(after)
            for payload in (left, right):
                product_settings(next(s for s in payload['sources'] if s['id'] == 'scene'), True).pop('yx_p4_product')
            assert left['sources'] == right['sources']
            responses += row['responses']
            updates += row['updates']
        assert responses == 16 and updates == 2
        print(f'restore_resource_evidence: obs={version}, cases=11, responses={responses}, updates={updates}, negative_updates=0, work_failure_preserves_acceptance=True')
    assert len(dlls) == 1
    print('same_dll_sha256=' + next(iter(dlls)))
    print('scope=resource_admission_and_runtime_restore; committed_recovery_ipc_auth_power_loss=unverified')


if __name__ == '__main__':
    main()
