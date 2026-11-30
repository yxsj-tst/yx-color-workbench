"""Strict lab gateway -> actual isolated OBS scratch filter -> strict client gate."""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import uuid

import command_request_codec as request
from command_result_codec import RecoveryResultGate, decode, encode
from full_identity_fixture import attach_filter, product_settings
from obs_request_adapter import prepare_batch
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    assert host.resolve().is_relative_to(ROOT.resolve())
    directory = ROOT/f'dispatch-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    scenes = host/'config/obs-studio/basic/scenes'
    existing = {p: digest(p) for p in scenes.glob('*.json')}
    deployed = (host/'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host/'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll', deployed)
    fixture = load(ROOT/f'restore-{args.version}-r1/before.json')
    fixture['name'] = f'P4-Dispatch-{args.version}-{args.run}'
    fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
    anchor, identity_path, identity = attach_filter(fixture, host, directory)
    active = scenes/f'P4Dispatch{args.version}{args.run}.json'
    assert not active.exists()
    active.write_text(json.dumps(fixture), encoding='utf-8')
    (directory/'before.json').write_text(json.dumps(fixture), encoding='utf-8')
    input_hash = hashlib.sha256(b'scratch-input-v0').hexdigest()

    def submit(command='d1', base=2, a=8, b=9):
        return dict(schema=request.SCHEMA, operation='submit', request_id=str(uuid.uuid4()),
                    command_id=command, requested_binding=copy.deepcopy(identity),
                    input_semantics_hash=input_hash, compatibility=copy.deepcopy(request.COMPATIBILITY),
                    expected_revision=base, action='set_scratch', payload=dict(a=a, b=b))

    first = submit()
    second = submit('d2', 3, 15, 16)

    def query(original=first):
        return dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                    command_id=original['command_id'], requested_binding=copy.deepcopy(original['requested_binding']),
                    expected_request_hash=request.semantic_hash(original))

    def retry(original=first):
        item = copy.deepcopy(original)
        item['request_id'] = str(uuid.uuid4())
        return item

    def state(payload):
        scene = next(s for s in payload['sources'] if s['id'] == 'scene')
        return product_settings(scene, True)['yx_p4_product']

    protected = {anchor: digest(anchor), identity_path: digest(identity_path)}
    phases = []

    def run_phase(name, messages, expected, updates, *, read=True, write=True, tamper=False, warmup=False):
        before = load(active)
        batch, pin = prepare_batch([request.encode(m) for m in messages])
        batch_path = directory/f'{name}.batch.json'
        batch_path.write_bytes(batch + (b' ' if tamper else b''))
        results_path = directory/f'{name}.results.jsonl'
        log_path = directory/f'{name}.tsv'
        env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(scenes),
                   YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(anchor),
                   YX_P4_IDENTITY_REQUEST=str(identity_path), YX_P4_EVENT_LOG=str(log_path),
                   YX_P4_DISPATCH_BATCH=str(batch_path), YX_P4_DISPATCH_PIN=pin,
                   YX_P4_DISPATCH_RESULTS=str(results_path), YX_P4_DISPATCH_READ='1' if read else '0',
                   YX_P4_DISPATCH_WRITE='1' if write else '0')
        assert run_host(host, fixture['name'], env) == 0
        trace = log_path.read_text(encoding='utf-8-sig')
        assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
        assert f'failed=0 applied={updates}\t' in trace
        assert trace.count('\ttx_applied\t') == updates
        after = load(active)
        actual = [] if not results_path.exists() else results_path.read_text().splitlines()
        assert len(actual) == len(expected)
        summaries = []
        for message, raw, outcome in zip(messages, actual, expected):
            gate = RecoveryResultGate()
            expected_hash = request.semantic_hash(message) if message['operation'] == 'submit' else message['expected_request_hash']
            response = gate.consume(raw, request_id=message['request_id'], command_id=message['command_id'],
                                    requested_binding=message['requested_binding'], expected_request_hash=expected_hash)
            assert response['operation'] == message['operation'] and response['outcome'] == outcome
            assert decode(encode(response)) == response and gate.write_gate == 'blocked'
            if response['outcome'] == 'accepted':
                assert response['request_hash'] == expected_hash
                assert response['persistence_status'] == 'pending'
            if message['operation'] == 'query' and response['request_status'] == 'rejected':
                assert all(response[k] is None for k in ('result', 'observed', 'request_hash'))
            summaries.append(response)
        if warmup:
            left, right = copy.deepcopy(before), copy.deepcopy(after)
            before_scene = next(s for s in left['sources'] if s['id'] == 'scene')
            after_scene = next(s for s in right['sources'] if s['id'] == 'scene')
            original_filter, normalized_filter = before_scene['filters'][0], after_scene['filters'][0]
            assert all(normalized_filter[k] == value for k, value in original_filter.items())
            after_scene['filters'][0] = original_filter
            assert left['sources'] == right['sources'], 'normalization changed existing source fields'
        elif updates == 0:
            assert after['sources'] == before['sources'], 'zero-update phase changed source settings'
        else:
            # Only the product state of this filter may change.
            left, right = copy.deepcopy(before), copy.deepcopy(after)
            for payload in (left, right):
                scene = next(s for s in payload['sources'] if s['id'] == 'scene')
                product_settings(scene, True).pop('yx_p4_product')
            assert left['sources'] == right['sources']
        assert all(digest(p) == value for p, value in existing.items())
        assert all(digest(p) == value for p, value in protected.items())
        (directory/f'{name}.after.json').write_text(json.dumps(after), encoding='utf-8')
        phases.append(dict(phase=name, messages=len(actual), updates=updates, batch_pin=pin,
                           batch_sha256=digest(batch_path), trace_sha256=digest(log_path),
                           results_sha256=digest(results_path) if results_path.exists() else None))
        print(f'request_dispatch: obs={args.version}, phase={name}, responses={len(actual)}, updates={updates}, strict_client=passed', flush=True)
        return summaries

    # OBS adds default filter metadata on the first save. Verify old fields and
    # parameters are identical, then use that normalized fixture as the baseline.
    run_phase('warmup', [query()], ['unknown'], 0, write=False, warmup=True)
    messages = [first, retry(), submit(a=10), submit('stale'), submit('badinput', 3)]
    messages[-1]['input_semantics_hash'] = 'b'*64
    badcompat = submit('badcompat', 3)
    badcompat['compatibility']['algorithm'] = 'future'
    messages.append(badcompat)
    outcomes = ['accepted', 'accepted', 'rejected', 'rejected', 'rejected', 'rejected']
    for field in identity:
        for operation in ('submit', 'query'):
            item = submit('foreign', 3) if operation == 'submit' else query()
            item['requested_binding'][field] = str(uuid.uuid4())
            messages.append(item)
            outcomes.append('rejected' if operation == 'submit' else 'unknown')
    badquery = query()
    badquery['expected_request_hash'] = 'c'*64
    absent = query(submit('absent'))
    messages += [query(), badquery, absent, second, retry(), query(), query(second)]
    outcomes += ['accepted', 'unknown', 'unknown', 'accepted', 'accepted', 'accepted', 'accepted']
    responses = run_phase('apply', messages, outcomes, 2)
    assert responses[-2]['result']['revision'] == 3 and responses[-2]['observed']['revision'] == 4
    assert responses[-1]['result']['revision'] == 4
    assert (state(load(active))['a'], state(load(active))['b'], state(load(active))['revision']) == (15, 16, 4)
    run_phase('query', [query(), badquery, absent, query(second), retry()],
              ['accepted', 'unknown', 'unknown', 'accepted', 'rejected'], 0, write=False)
    run_phase('retry', [retry(), retry(second)], ['accepted', 'accepted'], 0)
    run_phase('denied', [submit('denied', 4), query()], ['rejected', 'unknown'], 0, read=False, write=False)
    run_phase('tamper', [submit('tampered', 4)], [], 0, tamper=True)
    # Rebind the inactive disposable fixture after gateway preparation: actual
    # execution must reject the old identity despite a valid pinned request.
    rebound = load(active)
    scene = next(s for s in rebound['sources'] if s['id'] == 'scene')
    scene['filters'][0]['settings']['p4_filter_instance_id'] = str(uuid.uuid4())
    active.write_text(json.dumps(rebound), encoding='utf-8')
    run_phase('rebound', [submit('rebound', 4), query()], ['rejected', 'unknown'], 0)
    # Invalid actual input interpretation: identity is valid again, state is not.
    changed = load(active)
    scene = next(s for s in changed['sources'] if s['id'] == 'scene')
    scene['filters'][0]['settings']['p4_filter_instance_id'] = identity['filter_instance_id']
    scene['filters'][0]['settings']['yx_p4_product']['input'] = 'changed-input'
    active.write_text(json.dumps(changed), encoding='utf-8')
    run_phase('inputchanged', [submit('inputchanged', 4), query()], ['rejected', 'unknown'], 0)
    output = dict(version=args.version, dll_sha256=digest(deployed), phases=phases,
                  messages=sum(p['messages'] for p in phases), updates=sum(p['updates'] for p in phases))
    (directory/'result.json').write_text(json.dumps(output, indent=2))
    print(f"request_dispatch_summary: obs={args.version}, phases={len(phases)}, responses={output['messages']}, updates={output['updates']}, query_retry_negative_updates=0", flush=True)


if __name__ == '__main__':
    main()
