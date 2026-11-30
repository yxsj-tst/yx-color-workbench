"""Read-only checks of control-session spec and actual pipe-peer evidence."""
import argparse
from pathlib import Path

from control_session_lab import SCHEMA, VERSION, validate_reply, encode
from run_context_gate_probe import ROOT, digest, load
from run_control_pipe_probe import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    repo = Path(__file__).resolve().parents[1]
    spec = load(repo/'review/control-session-v0-lab.json')
    assert spec['message_schema'] == SCHEMA and spec['protocol_version'] == VERSION
    assert spec['allowed_operations'] == ['hello', 'bind', 'observe'] and spec['write_gate'] == 'blocked'
    assert spec['backend'] == 'recorded_test_observation' and spec['production_peer_identity'] == 'not_implemented'
    directory = ROOT/f'control-pipe-{args.run}'
    summary = load(directory/'result.json')
    assert [r['case'] for r in summary['cases']] == list(CASES)
    assert summary['obs_launches'] == 0 and summary['backend'] == spec['backend']
    for name, sha in summary['files'].items():
        assert digest(directory/name) == sha
    expected_reads = dict(success=2, write_rejected=0, bad_schema=0, oversize=0,
                          before_bind=0, wrong_key=0, peer_exit=1, reconnect=4)
    for row in summary['cases']:
        case = row['case']
        assert row['finished']['reads'] == expected_reads[case]
        assert row['finished']['fixture_mutations'] == 0 and row['finished']['write_gate'] == 'blocked'
        assert all(r.get('binding_cleared', True) for r in row['finished']['outcomes'])
        for client in row['clients']:
            if case == 'peer_exit':
                assert client['exit_code'] == 77 and client['result'] is None
                continue
            value = client['result']
            assert client['exit_code'] == 0 and value['pid'] != row['ready']['pid']
            assert value['write_gate'] == 'blocked'
            for reply in value['responses']:
                operation = dict(negotiated='hello', readonly_bound='bind', observation='observe')[reply['status']]
                validate_reply(encode(reply), request_id=reply['request_id'], operation=operation,
                               binding_epoch=reply['binding_epoch'])
        if case == 'wrong_key':
            assert row['clients'][0]['result']['outcome'] == 'authentication_denied'
            assert row['finished']['outcomes'] == [dict(outcome='authentication_denied')]
        if case == 'reconnect':
            sessions = [c['result']['responses'][0]['session_id'] for c in row['clients']]
            assert len(set(sessions)) == 2
            assert all(c['result']['responses'][0]['binding_epoch'] is None for c in row['clients'])
    assert digest(ROOT/'completion-boundary-30-completion1/baseline.results.jsonl') == summary['fixture_sha256']
    print('control_pipe_evidence: cases=8, connections=9, writes_denied=True, wrong_key_denied=True, reconnect_reuses_session=False')
    print('backend=recorded_test_observation; live_obs_peer_identity_dacl_remote_rejection_and_production_framing=not_verified')


if __name__ == '__main__':
    main()
