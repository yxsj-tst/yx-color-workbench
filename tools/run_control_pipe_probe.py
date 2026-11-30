"""Actual independent pipe peers over recorded test data, without launching OBS."""
import argparse
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import uuid

from control_session_lab import SCHEMA
from run_context_gate_probe import ROOT, digest, load

CASES = ('success', 'write_rejected', 'bad_schema', 'oversize', 'before_bind', 'wrong_key', 'peer_exit', 'reconnect')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    directory = ROOT/f'control-pipe-{args.run}'
    directory.mkdir(exist_ok=False)
    fixture = ROOT/'completion-boundary-30-completion1/baseline.results.jsonl'
    assert len(fixture.read_text().splitlines()) == 1
    fixture_sha = digest(fixture)
    binding = load(fixture)['observed']['verified_binding']
    rows = []
    for case in CASES:
        key = secrets.token_bytes(32)
        address = r'\\.\pipe\yx-cwb-lab-'+str(uuid.uuid4())
        connections = 2 if case == 'reconnect' else 1
        command = [sys.executable, '-B', str(Path(__file__).with_name('control_pipe_worker.py'))]
        server = subprocess.Popen([*command, '--mode', 'server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)
        init = dict(key=key.hex(), address=address, fixture=str(fixture), connections=connections)
        server.stdin.write(json.dumps(init)+'\n')
        server.stdin.flush()
        ready_raw = server.stdout.readline()
        ready = json.loads(ready_raw)
        assert ready['event'] == 'ready'
        clients = []
        for index in range(connections):
            client_key = secrets.token_bytes(32) if case == 'wrong_key' else key
            client_init = dict(key=client_key.hex(), address=address, binding=binding,
                               scenario='success' if case == 'reconnect' else case)
            result = subprocess.run([*command, '--mode', 'client'], input=json.dumps(client_init)+'\n',
                                    capture_output=True, timeout=10, text=True)
            (directory/f'{case}.{index}.client.stdout').write_text(result.stdout, encoding='utf-8')
            (directory/f'{case}.{index}.client.stderr').write_text(result.stderr, encoding='utf-8')
            assert result.returncode == (77 if case == 'peer_exit' else 0)
            value = json.loads(result.stdout) if case != 'peer_exit' else None
            if value:
                assert value['write_gate'] == 'blocked'
                for response in value['responses']:
                    assert response['schema'] == SCHEMA and response['write_gate'] == 'blocked'
            clients.append(dict(exit_code=result.returncode, result=value))
        server.stdin.close()
        server.wait(timeout=10)
        rest, errors = server.stdout.read(), server.stderr.read()
        assert server.returncode == 0 and not errors
        (directory/f'{case}.server.stdout').write_text(ready_raw+rest, encoding='utf-8')
        (directory/f'{case}.server.stderr').write_text(errors, encoding='utf-8')
        finished = json.loads(rest.strip())
        assert finished['write_gate'] == 'blocked' and finished['fixture_mutations'] == 0
        assert all(row.get('binding_cleared', True) for row in finished['outcomes'])
        if case in ('success', 'reconnect'):
            sessions = []
            for client in clients:
                value = client['result']
                assert value['outcome'] == 'completed'
                assert [r['status'] for r in value['responses']] == ['negotiated', 'readonly_bound', 'observation']
                assert value['responses'][-1]['payload']['observation_kind'] == 'recorded_test_observation'
                sessions.append(value['responses'][0]['session_id'])
            assert len(set(sessions)) == connections
        elif case == 'wrong_key':
            assert clients[0]['result']['outcome'] == 'authentication_denied' and finished['reads'] == 0
        elif case != 'peer_exit':
            assert clients[0]['result']['outcome'] == 'closed'
        assert digest(fixture) == fixture_sha
        # Authkey exists only in this runner/peer stdin memory; never persist it.
        rows.append(dict(case=case, ready=ready, finished=finished, clients=clients))
        print(f'control_pipe_case: case={case}, connections={connections}, gate=blocked, fixture_unchanged=True', flush=True)
    summary = dict(cases=rows, fixture_sha256=fixture_sha, backend='recorded_test_observation', obs_launches=0,
                   files={p.name:digest(p) for p in directory.iterdir() if p.is_file()})
    (directory/'result.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print('control_pipe_summary: cases=8, connections=9, wrong_key_denied=True, write_requests_denied=True, reconnect_session_reused=False, obs_launches=0', flush=True)


if __name__ == '__main__':
    main()
