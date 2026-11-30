"""Offline audit of recorded kernel identity/ACL gate results."""
import argparse

from run_context_gate_probe import ROOT, digest, load
from run_windows_peer_probe import CASES
from windows_pipe_identity import ACCESS, verify_acl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    directory = ROOT/f'windows-peer-{args.run}'
    summary = load(directory/'result.json')
    assert summary['obs_launches'] == summary['role_grants'] == 0
    assert [r['case'] for r in summary['cases']] == list(CASES)
    for name, sha in summary['files'].items():
        assert digest(directory/name) == sha
    for row in summary['cases']:
        case = row['case']
        if case != 'default_server_acl':
            verify_acl(row['ready']['pipe_security'], row['actual_server']['logon_sid'])
            assert not row['ready']['pipe_security']['entries'][0]['mask'] & 4
        else:
            assert row['ready']['pipe_security'] is None
        assert row['finished']['protocol_mutations'] == 0 and row['finished']['write_gate'] == 'blocked'
        if case in ('success', 'reconnect'):
            assert row['finished']['reads'] == 2*len(row['clients'])
            for index, client in enumerate(row['clients']):
                assert client['peer_identity'] == row['actual_server']
                assert row['finished']['outcomes'][index]['peer_identity'] == row['actual_clients'][index]
                assert [r['status'] for r in client['responses']] == ['negotiated', 'readonly_bound', 'observation']
        elif case == 'reject_then_reconnect':
            assert row['finished']['reads'] == 2
            assert row['clients'][0]['outcome'] == 'authentication_denied'
            assert row['clients'][1]['outcome'] == 'completed'
            assert row['finished']['outcomes'][1]['peer_identity'] == row['actual_clients'][1]
        else:
            assert row['finished']['reads'] == 0
            assert all(not any(r['status'] == 'observation' for r in client['responses']) for client in row['clients'])
        if case.startswith('wrong_client_'):
            assert row['finished']['outcomes'] == [dict(outcome='peer_identity_denied')]
        if case.startswith('wrong_server_'):
            assert row['clients'][0]['outcome'] == 'peer_identity_denied'
    assert ACCESS == 0x120183
    assert digest(ROOT/'completion-boundary-30-completion1/baseline.results.jsonl') == summary['fixture_sha256']
    print('windows_peer_evidence: cases=13, kernel_pid_creation_token_checked=True, explicit_logon_acl_checked=True, peer_mismatch_reads=0, roles_granted=0')
    print('scope=trusted_launcher_pinned_local_peers; real_cross_account_remote_UAC_injection_and_product_role_authorization=unverified')


if __name__ == '__main__':
    main()
