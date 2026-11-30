"""Kernel peer/ACL checks over real local pipes and independent helper peers.

Expected identities are pinned by this trusted launcher before feeding peer stdin.
Only recorded scratch observations are exposed; this driver never launches OBS.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import uuid

from run_context_gate_probe import ROOT, digest, load
from windows_pipe_identity import ACCESS, process_identity

CASES = ('success', 'wrong_client_pid', 'wrong_client_creation', 'wrong_server_pid', 'wrong_server_creation',
         'wrong_client_sid', 'wrong_client_logon', 'wrong_client_integrity', 'wrong_key', 'claim_role',
         'default_server_acl', 'reconnect', 'reject_then_reconnect')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--case', choices=['all', *CASES], default='all')
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    directory = ROOT/f'windows-peer-{args.run}'
    directory.mkdir(exist_ok=False)
    fixture = ROOT/'completion-boundary-30-completion1/baseline.results.jsonl'
    fixture_sha = digest(fixture)
    binding = load(fixture)['observed']['verified_binding']
    command = [sys.executable, '-B', str(Path(__file__).with_name('control_pipe_worker.py'))]
    rows = []
    for case in CASES if args.case == 'all' else (args.case,):
        count = 2 if case in ('reconnect', 'reject_then_reconnect') else 1
        clients = [subprocess.Popen([*command, '--mode', 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True) for _ in range(count)]
        server = None
        try:
            identities = [process_identity(client.pid) for client in clients]
            expected_clients = copy.deepcopy(identities)
            if case == 'wrong_client_pid':
                expected_clients[0]['pid'] = __import__('os').getpid()
            if case == 'wrong_client_creation':
                expected_clients[0]['creation_time'] += 1
            if case == 'wrong_client_sid':
                expected_clients[0]['user_sid'] = 'S-1-0-0'
            if case == 'wrong_client_logon':
                expected_clients[0]['authentication_id'] = '0'*16
            if case == 'wrong_client_integrity':
                expected_clients[0]['integrity_rid'] = 0
            address = r'\\.\pipe\yx-cwb-verified-'+str(uuid.uuid4())
            key = secrets.token_bytes(32)
            server = subprocess.Popen([*command, '--mode', 'server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, text=True)
            server_identity = process_identity(server.pid)
            init = dict(address=address, key=key.hex(), fixture=str(fixture), connections=count)
            if case != 'default_server_acl':
                init['peer_policies'] = expected_clients
            server.stdin.write(json.dumps(init)+'\n')
            server.stdin.flush()
            ready_line = server.stdout.readline()
            ready = json.loads(ready_line)
            assert ready['pid'] == server_identity['pid']
            if case != 'default_server_acl':
                acl = ready['pipe_security']
                assert acl == dict(protected=True, entries=[dict(type=0, mask=ACCESS, sid=server_identity['logon_sid'])])
                assert not acl['entries'][0]['mask'] & 4
            expected_server = copy.deepcopy(server_identity)
            if case == 'wrong_server_pid':
                expected_server['pid'] = __import__('os').getpid()
            if case == 'wrong_server_creation':
                expected_server['creation_time'] += 1
            results = []
            for index, client in enumerate(clients):
                wrong_key = case == 'wrong_key' or (case == 'reject_then_reconnect' and index == 0)
                client_init = dict(address=address, key=(secrets.token_bytes(32) if wrong_key else key).hex(),
                                   expected_peer=expected_server, binding=binding,
                                   scenario='claim_role' if case == 'claim_role' else 'success')
                stdout, stderr = client.communicate(json.dumps(client_init)+'\n', timeout=12)
                (directory/f'{case}.{index}.client.stdout').write_text(stdout, encoding='utf-8')
                (directory/f'{case}.{index}.client.stderr').write_text(stderr, encoding='utf-8')
                assert client.returncode == 0 and not stderr
                value = json.loads(stdout)
                assert value['write_gate'] == 'blocked'
                results.append(value)
            server.stdin.close()
            assert server.wait(timeout=12) == 0
            tail, errors = server.stdout.read(), server.stderr.read()
            (directory/f'{case}.server.stdout').write_text(ready_line+tail, encoding='utf-8')
            (directory/f'{case}.server.stderr').write_text(errors, encoding='utf-8')
            assert not errors
            finished = json.loads(tail)
            assert finished['protocol_mutations'] == 0 and finished['write_gate'] == 'blocked'
            if case == 'reject_then_reconnect':
                assert results[0]['outcome'] == 'authentication_denied' and results[1]['outcome'] == 'completed'
                assert finished['reads'] == 2 and finished['outcomes'][0]['outcome'] == 'authentication_denied'
                assert finished['outcomes'][1]['peer_identity'] == identities[1]
            elif case in ('success', 'reconnect'):
                assert finished['reads'] == 2*count
                for index, result in enumerate(results):
                    assert result['outcome'] == 'completed' and result['peer_identity'] == server_identity
                    assert finished['outcomes'][index]['peer_identity'] == identities[index]
                    assert result['responses'][-1]['status'] == 'observation'
                assert len({r['responses'][0]['session_id'] for r in results}) == count
            else:
                assert finished['reads'] == 0
                assert all(not any(r['status'] == 'observation' for r in result['responses']) for result in results)
                if case.startswith('wrong_client_'):
                    assert finished['outcomes'] == [dict(outcome='peer_identity_denied')]
                if case.startswith('wrong_server_'):
                    assert results[0]['outcome'] == 'peer_identity_denied'
            assert digest(fixture) == fixture_sha
            rows.append(dict(case=case, ready=ready, finished=finished, clients=results,
                             actual_clients=identities, actual_server=server_identity))
            print(f'windows_peer_case: case={case}, provider_reads={finished["reads"]}, writes=0, gate=blocked', flush=True)
        finally:
            # Only handles of helpers created here; never enumerate/kill OBS.
            for process in [*clients, *([server] if server else [])]:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
    result = dict(cases=rows, fixture_sha256=fixture_sha, obs_launches=0, role_grants=0,
                  files={p.name:digest(p) for p in directory.iterdir() if p.is_file()})
    (directory/'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'windows_peer_summary: cases={len(rows)}, kernel_identity_verified=True, explicit_logon_dacl=True, role_grants=0, writes=0, obs_launches=0', flush=True)


if __name__ == '__main__':
    main()
