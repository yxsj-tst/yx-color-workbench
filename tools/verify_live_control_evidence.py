"""Offline cross-check of pipe observations against fresh native OBS responses."""
import argparse
import copy

import command_request_codec as request
from command_result_codec import decode
from control_session_lab import validate_reply, encode
from full_identity_fixture import product_settings
from run_context_gate_probe import ROOT, digest, load
from run_live_control_pipe_probe import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--gate-smoke', action='store_true')
    args = parser.parse_args()
    assert args.run.isalnum()
    hashes = set()
    expected_counts = dict(success=3, write_denied=0, peer_exit_reconnect=3, broker_restart=4,
                           input_changed=2, filter_changed=2, obs_exit=1)
    for version in ('30', '33'):
        rows = load(ROOT/f'live-control-{version}-{args.run}-summary.json')
        selected = ('success', 'write_denied') if args.gate_smoke else CASES
        assert [r['case'] for r in rows] == list(selected)
        total = 0
        for row in rows:
            case = row['case']
            directory = ROOT/f'live-control-{version}-{args.run}-{case}'
            assert load(directory/'result.json') == row
            hashes.add(row['dll_sha256'])
            for name, sha in row['files'].items():
                assert digest(directory/name) == sha
            trace = (directory/'events.tsv').read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            assert '\ttx_applied\t' not in trace and 'applied=0\t' in trace
            entries = load(directory/'queries.batch.json')['entries']
            for entry in entries:
                assert request.validate(entry['request'])['operation'] == 'query'
            native_path = directory/'obs.results.jsonl'
            native = [] if not native_path.exists() else [decode(line) for line in native_path.read_bytes().splitlines()]
            assert len(native) == row['native_queries'] == expected_counts[case]
            assert trace.count('\tlive_observer_query\t') == len(native)
            for index, observed in enumerate(native):
                assert observed['operation'] == 'query' and observed['request_id'] == entries[index]['request']['request_id']
                assert observed['requested_binding'] == row['binding'] and observed['write_gate'] == 'blocked'
            ids = [r['observed']['observation_id'] for r in native if r['observed'] is not None]
            assert len(set(ids)) == len(ids) == row['observations']
            broker = row['broker_finished']
            assert broker['backend_kind'] == 'live_obs_settings_observation' and broker['protocol_mutations'] == 0
            assert all(r.get('binding_cleared', False) for r in broker['outcomes'])
            assert row['obs_pid'] == load(directory/'ready.json')['pid']
            if args.gate_smoke:
                assert row['verified_peers']
                assert row['broker_ready']['pipe_security']['protected']
                assert all(outcome['peer_identity'] is not None for outcome in broker['outcomes'])
            for client in row['clients']:
                if client['result']:
                    for reply in client['result']['responses']:
                        status = reply['status']
                        operation = dict(negotiated='hello', readonly_bound='bind', observation='observe', rejected='observe')[status]
                        validate_reply(encode(reply), request_id=reply['request_id'], operation=operation,
                                       binding_epoch=reply['binding_epoch'], expected_binding=row['binding'],
                                       expected_kind='live_obs_settings_observation')
                        if status == 'observation':
                            assert reply['payload']['observation']['observation_id'] in ids
            if case == 'broker_restart':
                restarted = row['broker_restart']
                assert restarted['ready']['server_instance_id'] != row['broker_ready']['server_instance_id']
                assert restarted['client']['responses'][-1]['payload']['observation']['observation_id'] == ids[-1]
                assert ids[-1] not in ids[:2]
            if case in ('input_changed', 'filter_changed', 'obs_exit'):
                rejected = row['clients'][0]['result']['responses'][-1]
                assert rejected['status'] == 'rejected' and rejected['payload'] is None and rejected['binding_epoch'] is None
            before, after = load(directory/'before.json'), load(directory/'after.json')
            expected = copy.deepcopy(before)
            scene = next(s for s in expected['sources'] if s['id'] == 'scene')
            actual = next(s for s in after['sources'] if s['id'] == 'scene')
            if case == 'input_changed':
                product_settings(scene, True)['yx_p4_product']['input'] = 'lab-external-input-change'
                assert trace.count('\tlive_observer_external_change\t') == 1
            if case == 'filter_changed':
                assert actual['filters'][0]['settings']['p4_filter_instance_id'] != row['binding']['filter_instance_id']
                scene['filters'][0]['settings']['p4_filter_instance_id'] = actual['filters'][0]['settings']['p4_filter_instance_id']
                assert trace.count('\tlive_observer_external_change\t') == 1
            assert expected['sources'] == after['sources']
            total += len(native)
        assert total == (3 if args.gate_smoke else 15)
        if args.gate_smoke:
            print(f'live_control_peer_gate: obs={version}, cases=2, native_queries=3, kernel_peer_verified=True, control_writes=0')
        else:
            print(f'live_control_evidence: obs={version}, cases=7, native_queries=15, control_writes=0, broker_restart_fresh=True, input_filter_exit_invalidates=True')
    assert len(hashes) == 1
    print('same_dll_sha256=' + next(iter(hashes)))
    print('scope=live_scratch_filter_settings_readonly; preview_pixels_production_peer_identity_permissions_and_arbitrary_device_inputs=unverified')


if __name__ == '__main__':
    main()
