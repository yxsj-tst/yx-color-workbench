"""Pipe peers -> broker -> pinned query mailbox -> running isolated OBS UI read."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
import uuid

import command_request_codec as request
from command_result_codec import decode as result_decode
from full_identity_fixture import attach_filter, product_settings
from obs_request_adapter import prepare_batch
from run_context_gate_probe import ROOT, digest, load

CASES = ('success', 'write_denied', 'peer_exit_reconnect', 'broker_restart', 'input_changed', 'filter_changed', 'obs_exit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--verified-peers', action='store_true')
    parser.add_argument('--case', choices=['all', 'gate_smoke'], default='all')
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    scenes = host/'config/obs-studio/basic/scenes'
    deployed = host/('obs-plugins/64bit/p4-context-probe.dll' if args.version == '30' else 'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll', deployed)
    summary_path = ROOT/f'live-control-{args.version}-{args.run}-summary.json'
    assert not summary_path.exists(), 'refusing to overwrite summary'
    summaries = []
    selected = CASES if args.case == 'all' else ('success', 'write_denied')
    for case in selected:
        directory = ROOT/f'live-control-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing = {p: digest(p) for p in scenes.glob('*.json')}
        fixture = load(ROOT/f'restore-resource-{args.version}-recoveryBase1-success/after.json')
        fixture['name'] = f'P4-LiveControl-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
        scene = next(s for s in fixture['sources'] if s['id'] == 'scene')
        old_filter = scene.pop('filters')[0]
        scene['settings']['yx_p4_product'] = old_filter['settings']['yx_p4_product']
        scene['settings']['yx_p4_product']['receipts'] = {}
        anchor, identity_path, binding = attach_filter(fixture, host, directory)
        generated = copy.deepcopy(scene['filters'][0])
        scene['filters'][0] = copy.deepcopy(old_filter)
        scene['filters'][0].update(generated)
        active = scenes/f'P4LiveControl{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture), encoding='utf-8')
        (directory/'before.json').write_text(json.dumps(fixture), encoding='utf-8')
        queries = [dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                        command_id='observeOnly', requested_binding=binding, expected_request_hash='a'*64) for _ in range(16)]
        batch, pin = prepare_batch([request.encode(q) for q in queries])
        batch_path = directory/'queries.batch.json'
        batch_path.write_bytes(batch)
        ready_path, trigger, stop = directory/'ready.json', directory/'trigger.txt', directory/'stop.txt'
        native_results = directory/'obs.results.jsonl'
        env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(scenes),
                   YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(anchor), YX_P4_IDENTITY_REQUEST=str(identity_path),
                   YX_P4_DISPATCH_READ='1', YX_P4_DISPATCH_WRITE='0', YX_P4_DISPATCH_BATCH=str(batch_path),
                   YX_P4_DISPATCH_PIN=pin, YX_P4_DISPATCH_RESULTS=str(native_results), YX_P4_LIVE_OBSERVER='1',
                   YX_P4_LIVE_READY=str(ready_path), YX_P4_LIVE_TRIGGER=str(trigger), YX_P4_LIVE_STOP=str(stop),
                   YX_P4_EVENT_LOG=str(directory/'events.tsv'))
        if case in ('input_changed', 'filter_changed'):
            env.update(YX_P4_LIVE_CHANGE_AFTER='2', YX_P4_LIVE_CHANGE_MODE='input' if case == 'input_changed' else 'filter')
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        obs = subprocess.Popen([str(host/'bin/64bit/obs64.exe'), '--portable', '--multi', '--disable-updater',
            '--disable-shutdown-check', '--disable-missing-files-check', '--profile', 'P4', '--collection', fixture['name']],
            cwd=host/'bin/64bit', env=env, startupinfo=startup, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic()+15
        ready = None
        while time.monotonic() < deadline and obs.poll() is None:
            try:
                ready = load(ready_path)
                break
            except (OSError, ValueError):
                time.sleep(0.05)
        assert ready and ready['pid'] == obs.pid
        key = secrets.token_bytes(32)
        address = (r'\\.\pipe\yx-cwb-verified-' if args.verified_peers else r'\\.\pipe\yx-cwb-live-lab-')+str(uuid.uuid4())
        count = 2 if case == 'peer_exit_reconnect' else 1
        live_config = dict(pid=obs.pid, ready=str(ready_path), trigger=str(trigger), batch=str(batch_path), results=str(native_results))
        worker = [sys.executable, '-B', str(Path(__file__).with_name('control_pipe_worker.py'))]
        waiting_clients = []
        identities = []
        if args.verified_peers:
            from windows_pipe_identity import process_identity
            waiting_clients = [subprocess.Popen([*worker, '--mode', 'client'], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(count)]
            identities = [process_identity(client.pid) for client in waiting_clients]
        broker = subprocess.Popen([*worker, '--mode', 'server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
        server_init = dict(key=key.hex(), address=address, connections=count, live_observer=live_config)
        if args.verified_peers:
            server_init['peer_policies'] = identities
        broker.stdin.write(json.dumps(server_init)+'\n')
        broker.stdin.flush()
        broker_ready_line = broker.stdout.readline()
        broker_ready = json.loads(broker_ready_line)
        clients = []
        for index in range(count):
            scenario = ('peer_exit' if index == 0 else 'success') if case == 'peer_exit_reconnect' else {
                'success': 'repeat_observe', 'broker_restart': 'success', 'write_denied': 'write_rejected', 'input_changed': 'success',
                'filter_changed': 'success', 'obs_exit': 'obs_exit'}[case]
            init = dict(key=key.hex(), address=address, binding=binding, scenario=scenario,
                        expected_kind='live_obs_settings_observation', lab_stop_path=str(stop))
            if args.verified_peers:
                init['expected_peer'] = process_identity(broker.pid)
                process = waiting_clients[index]
                output, error = process.communicate(json.dumps(init)+'\n', timeout=12)
                client = subprocess.CompletedProcess(worker, process.returncode, output, error)
            else:
                client = subprocess.run([*worker, '--mode', 'client'], input=json.dumps(init)+'\n', capture_output=True, text=True, timeout=12)
            (directory/f'client{index}.stdout').write_text(client.stdout, encoding='utf-8')
            (directory/f'client{index}.stderr').write_text(client.stderr, encoding='utf-8')
            assert client.returncode == (77 if scenario == 'peer_exit' else 0)
            value = json.loads(client.stdout) if client.returncode == 0 else None
            clients.append(dict(exit_code=client.returncode, result=value))
            if scenario == 'peer_exit':
                assert obs.poll() is None, 'client exit closed the independent OBS'
        broker.stdin.close()
        broker.wait(timeout=10)
        tail, errors = broker.stdout.read(), broker.stderr.read()
        assert broker.returncode == 0 and not errors
        (directory/'broker.stdout').write_text(broker_ready_line+tail, encoding='utf-8')
        (directory/'broker.stderr').write_text(errors, encoding='utf-8')
        finished = json.loads(tail)
        restarted = None
        if case == 'broker_restart':
            assert obs.poll() is None
            waiting_second = None
            if args.verified_peers:
                waiting_second = subprocess.Popen([*worker, '--mode', 'client'], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            broker2 = subprocess.Popen([*worker, '--mode', 'server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True)
            second_config = dict(key=key.hex(), address=address, connections=1, live_observer=live_config)
            if args.verified_peers:
                second_config['peer_policies'] = [process_identity(waiting_second.pid)]
            broker2.stdin.write(json.dumps(second_config)+'\n')
            broker2.stdin.flush()
            ready2_line = broker2.stdout.readline()
            ready2 = json.loads(ready2_line)
            init = dict(key=key.hex(), address=address, binding=binding, scenario='success', expected_kind='live_obs_settings_observation')
            if args.verified_peers:
                init['expected_peer'] = process_identity(broker2.pid)
                output, error = waiting_second.communicate(json.dumps(init)+'\n', timeout=12)
                second = subprocess.CompletedProcess(worker, waiting_second.returncode, output, error)
            else:
                second = subprocess.run([*worker, '--mode', 'client'], input=json.dumps(init)+'\n', capture_output=True, text=True, timeout=12)
            assert second.returncode == 0
            value = json.loads(second.stdout)
            (directory/'client-restart.stdout').write_text(second.stdout, encoding='utf-8')
            broker2.stdin.close()
            broker2.wait(timeout=10)
            tail2, errors2 = broker2.stdout.read(), broker2.stderr.read()
            assert broker2.returncode == 0 and not errors2
            (directory/'broker-restart.stdout').write_text(ready2_line+tail2, encoding='utf-8')
            assert ready2['server_instance_id'] != broker_ready['server_instance_id']
            assert value['responses'][0]['session_id'] != clients[0]['result']['responses'][0]['session_id']
            assert value['responses'][-1]['status'] == 'observation'
            restarted = dict(ready=ready2, finished=json.loads(tail2), client=value)
        assert finished['backend_kind'] == 'live_obs_settings_observation' and finished['protocol_mutations'] == 0
        if obs.poll() is None:
            stop.write_text('stop', encoding='ascii')
        assert obs.wait(timeout=10) == 0
        trace = (directory/'events.tsv').read_text(encoding='utf-8-sig')
        assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace and '\ttx_applied\t' not in trace
        assert 'applied=0\t' in trace
        native = [] if not native_results.exists() else [result_decode(line) for line in native_results.read_bytes().splitlines()]
        assert len(native) == trace.count('\tlive_observer_query\t')
        ids = [v['observed']['observation_id'] for v in native if v['observed'] is not None]
        assert len(ids) == len(set(ids))
        for index, result in enumerate(native):
            assert result['request_id'] == queries[index]['request_id'] and result['operation'] == 'query'
        if case in ('success', 'peer_exit_reconnect', 'broker_restart'):
            responses = clients[-1]['result']['responses']
            assert responses[-1]['status'] == 'observation'
            if restarted:
                assert restarted['client']['responses'][-1]['payload']['observation']['observation_id'] == native[-1]['observed']['observation_id']
                assert len(native) == 4
            else:
                assert responses[-1]['payload']['observation']['observation_id'] == native[-1]['observed']['observation_id']
                assert len(native) == 3
        elif case == 'write_denied':
            assert clients[0]['result']['outcome'] == 'closed' and len(native) == 0
        else:
            last = clients[0]['result']['responses'][-1]
            assert last['status'] == 'rejected' and last['reason'] == 'observation_unavailable'
            assert last['binding_epoch'] is None and last['payload'] is None
        after = load(active)
        (directory/'after.json').write_text(json.dumps(after), encoding='utf-8')
        expected = copy.deepcopy(fixture)
        expected_scene = next(s for s in expected['sources'] if s['id'] == 'scene')
        actual_scene = next(s for s in after['sources'] if s['id'] == 'scene')
        if case == 'input_changed':
            product_settings(expected_scene, True)['yx_p4_product']['input'] = 'lab-external-input-change'
        if case == 'filter_changed':
            new_id = actual_scene['filters'][0]['settings']['p4_filter_instance_id']
            assert new_id != binding['filter_instance_id']
            expected_scene['filters'][0]['settings']['p4_filter_instance_id'] = new_id
        assert expected['sources'] == after['sources']
        assert all(digest(p) == sha for p, sha in existing.items())
        summary = dict(case=case, binding=binding, obs_pid=obs.pid, broker_ready=broker_ready, clients=clients,
                       broker_finished=finished, broker_restart=restarted, verified_peers=args.verified_peers,
                       native_queries=len(native), observations=len(ids),
                       dll_sha256=digest(deployed), files={p.name:digest(p) for p in directory.iterdir() if p.is_file()})
        (directory/'result.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        summaries.append(summary)
        print(f'live_control_case: obs={args.version}, case={case}, native_queries={len(native)}, control_writes=0, fresh_ids={len(ids)}, gate=blocked', flush=True)
    summary_path.write_text(json.dumps(summaries, indent=2), encoding='utf-8')
    print(f'live_control_summary: obs={args.version}, cases={len(selected)}, native_queries={sum(r["native_queries"] for r in summaries)}, control_writes=0, recorded_fallback=0', flush=True)


if __name__ == '__main__':
    main()
