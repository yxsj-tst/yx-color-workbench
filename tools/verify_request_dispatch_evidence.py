"""Offline verification of the actual isolated OBS request-adapter evidence."""
import argparse
import json

import command_request_codec as request
from command_result_codec import RecoveryResultGate, decode, encode
from obs_request_adapter import prepare_batch
from run_context_gate_probe import ROOT, digest, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    hashes = set()
    for version in ('30', '33'):
        directory = ROOT/f'dispatch-{version}-{args.run}'
        summary = load(directory/'result.json')
        hashes.add(summary['dll_sha256'])
        messages, applied = 0, 0
        assert [p['phase'] for p in summary['phases']] == [
            'warmup', 'apply', 'query', 'retry', 'denied', 'tamper', 'rebound', 'inputchanged']
        for phase in summary['phases']:
            name = phase['phase']
            batch_path, trace_path = directory/f'{name}.batch.json', directory/f'{name}.tsv'
            assert digest(batch_path) == phase['batch_sha256']
            assert digest(trace_path) == phase['trace_sha256']
            trace = trace_path.read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            assert trace.count('\ttx_applied\t') == phase['updates']
            assert phase['updates'] == (2 if name == 'apply' else 0)
            entries = load(batch_path)['entries']
            if name == 'tamper':
                assert digest(batch_path) != phase['batch_pin']
                assert '\tdispatch_batch\trejected_before_execution\t' in trace
                assert not (directory/f'{name}.results.jsonl').exists()
                continue
            assert digest(batch_path) == phase['batch_pin']
            canonical, pin = prepare_batch([request.encode(e['request']) for e in entries])
            assert batch_path.read_bytes() == canonical and pin == phase['batch_pin']
            response_path = directory/f'{name}.results.jsonl'
            assert digest(response_path) == phase['results_sha256']
            lines = response_path.read_text().splitlines()
            assert len(lines) == phase['messages'] == len(entries)
            decoded = []
            for entry, raw in zip(entries, lines):
                message = entry['request']
                expected = request.semantic_hash(message) if message['operation'] == 'submit' else message['expected_request_hash']
                gate = RecoveryResultGate()
                response = gate.consume(raw, request_id=message['request_id'], command_id=message['command_id'],
                                        requested_binding=message['requested_binding'], expected_request_hash=expected)
                assert encode(decode(encode(response))) == encode(response)
                assert response['operation'] == message['operation'] and gate.write_gate == 'blocked'
                assert response['outcome'] != 'committed'
                if message['operation'] == 'query' and response['request_status'] == 'rejected':
                    assert all(response[k] is None for k in ('observed', 'result', 'request_hash'))
                if response['outcome'] == 'accepted':
                    assert response['request_hash'] == expected and response['persistence_status'] == 'pending'
                decoded.append(response)
            if name == 'apply':
                assert [r['outcome'] for r in decoded] == [
                    'accepted', 'accepted', 'rejected', 'rejected', 'rejected', 'rejected',
                    'rejected', 'unknown', 'rejected', 'unknown', 'rejected', 'unknown', 'rejected', 'unknown',
                    'accepted', 'unknown', 'unknown', 'accepted', 'accepted', 'accepted', 'accepted']
                assert decoded[-2]['result']['revision'] == 3 and decoded[-2]['observed']['revision'] == 4
            messages += len(lines)
            applied += phase['updates']
        assert summary['messages'] == messages == 35 and summary['updates'] == applied == 2
        print(f'request_dispatch_evidence: obs={version}, phases=8, responses={messages}, updates={applied}, historical_revision=3/observed=4, query_retry_negative_updates=0')
    assert len(hashes) == 1
    print('same_dll_sha256=' + next(iter(hashes)))
    print('scope=trusted_pinned_file_gateway_and_actual_scratch_filter; ipc_auth_power_loss_and_color=unverified')


if __name__ == '__main__':
    main()
