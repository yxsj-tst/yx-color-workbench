"""Resource-backed restore against disposable real OBS filter settings only."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

import command_request_codec as request
from command_result_codec import RecoveryResultGate
from full_identity_fixture import attach_filter, product_settings
from obs_request_adapter import prepare_batch
from restore_resource_registry import RestoreResourceRegistry, checkpoint
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host

CASES = ('success', 'stale', 'protectvalues', 'protectrevision', 'targettamper', 'protecttamper',
         'missingtarget', 'missingprotect', 'workfailure', 'intentfailure', 'denied')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--case', choices=['all', *CASES], default='all')
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    scenes = host/'config/obs-studio/basic/scenes'
    deployed = (host/'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host/'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll', deployed)
    summaries = []
    for case in CASES if args.case == 'all' else (args.case,):
        directory = ROOT/f'restore-resource-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing = {p: digest(p) for p in scenes.glob('*.json')}
        fixture = load(ROOT/f'restore-{args.version}-r1/before.json')
        fixture['name'] = f'P4-Resource-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
        anchor, identity_path, binding = attach_filter(fixture, host, directory)
        protected = {anchor: digest(anchor), identity_path: digest(identity_path)}
        active = scenes/f'P4Resource{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture), encoding='utf-8')
        registry = RestoreResourceRegistry(directory/'resources', expected_binding=binding)
        target_path, protect_path = registry.root/'target.json', registry.root/'protection.json'
        target_path.write_text(json.dumps(checkpoint(binding, 3, 7, 0)), encoding='utf-8')
        protect_path.write_text(json.dumps(checkpoint(binding, 30 if case == 'protectvalues' else 33,
                                                      44, 1 if case == 'protectrevision' else 2)), encoding='utf-8')
        target = registry.register(target_path, kind='target')
        protection = registry.register(protect_path, kind='protection')
        message = dict(schema=request.SCHEMA, operation='submit', request_id=str(uuid.uuid4()),
                       command_id='resourceRestore1', requested_binding=binding,
                       input_semantics_hash=hashlib.sha256(b'scratch-input-v0').hexdigest(),
                       compatibility=copy.deepcopy(request.COMPATIBILITY), expected_revision=1 if case == 'stale' else 2,
                       action='restore_scratch', payload=dict(target_resource_id=target['resource_id'],
                       target_sha256=target['sha256'], protection_resource_id=protection['resource_id'],
                       protection_sha256=protection['sha256']))
        query = dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                     command_id=message['command_id'], requested_binding=binding,
                     expected_request_hash=request.semantic_hash(message))
        env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(scenes),
                   YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(anchor),
                   YX_P4_IDENTITY_REQUEST=str(identity_path), YX_P4_DISPATCH_READ='1',
                   YX_P4_DISPATCH_WRITE='0')

        def launch(phase, content, pin):
            batch_path = directory/f'{phase}.batch.json'
            batch_path.write_bytes(content)
            response_path, log_path = directory/f'{phase}.results.jsonl', directory/f'{phase}.tsv'
            env.update(YX_P4_DISPATCH_BATCH=str(batch_path), YX_P4_DISPATCH_PIN=pin,
                       YX_P4_DISPATCH_RESULTS=str(response_path), YX_P4_EVENT_LOG=str(log_path))
            assert run_host(host, fixture['name'], env) == 0
            trace = log_path.read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
            return response_path, trace

        warm, pin = prepare_batch([request.encode(query)])
        warm_path, trace = launch('warmup', warm, pin)
        assert 'failed=0 applied=0\t' in trace
        warm_response = json.loads(warm_path.read_text())
        assert warm_response['outcome'] == 'unknown'
        before = load(active)
        original = next(s for s in fixture['sources'] if s['id'] == 'scene')['filters'][0]
        normalized = next(s for s in before['sources'] if s['id'] == 'scene')['filters'][0]
        assert all(normalized[k] == v for k, v in original.items())
        (directory/'before.json').write_text(json.dumps(before), encoding='utf-8')
        messages = [message]
        outcomes, updates = ['rejected'], 0
        if case == 'success':
            retry = copy.deepcopy(message)
            retry['request_id'] = str(uuid.uuid4())
            other_path = registry.root/'other.json'
            other_path.write_text(json.dumps(checkpoint(binding, 4, 8, 0)), encoding='utf-8')
            other = registry.register(other_path, kind='target')
            conflict = copy.deepcopy(message)
            conflict['request_id'] = str(uuid.uuid4())
            conflict['payload'].update(target_resource_id=other['resource_id'], target_sha256=other['sha256'])
            messages = [message, retry, query, conflict, dict(query, request_id=str(uuid.uuid4()))]
            outcomes, updates = ['accepted', 'accepted', 'accepted', 'rejected', 'accepted'], 1
        elif case == 'workfailure':
            messages = [message, query]
            outcomes, updates = ['unknown', 'accepted'], 1
        content, pin = registry.prepare([request.encode(m) for m in messages])
        resource = json.loads(content)['entries'][0]['resources']
        if case in ('targettamper', 'protecttamper'):
            path = target_path if case == 'targettamper' else protect_path
            path.write_bytes(path.read_bytes()+b' ')
        if case in ('missingtarget', 'missingprotect'):
            path = target_path if case == 'missingtarget' else protect_path
            path.rename(path.with_suffix('.moved'))
        if case in ('workfailure', 'intentfailure'):
            os.mkdir(resource['working_path' if case == 'workfailure' else 'intent_path'])
        evidence_resources = {p: digest(p) for p in registry.root.glob('*.json')}
        env['YX_P4_DISPATCH_WRITE'] = '0' if case == 'denied' else '1'
        response_path, trace = launch('execute', content, pin)
        assert f'failed=0 applied={updates}\t' in trace and trace.count('\ttx_applied\t') == updates
        lines = response_path.read_text().splitlines()
        assert len(lines) == len(messages)
        responses = []
        for sent, raw, outcome in zip(messages, lines, outcomes):
            expected_hash = request.semantic_hash(sent) if sent['operation'] == 'submit' else sent['expected_request_hash']
            gate = RecoveryResultGate()
            received = gate.consume(raw, request_id=sent['request_id'], command_id=sent['command_id'],
                                    requested_binding=binding, expected_request_hash=expected_hash)
            assert received['outcome'] == outcome and gate.write_gate == 'blocked'
            if received['execution_status'] == 'accepted':
                assert received['result']['revision'] == 3
            responses.append(received)
        after = load(active)
        (directory/'after.json').write_text(json.dumps(after), encoding='utf-8')
        left, right = copy.deepcopy(before), copy.deepcopy(after)
        before_state = product_settings(next(s for s in left['sources'] if s['id'] == 'scene'), True).pop('yx_p4_product')
        after_state = product_settings(next(s for s in right['sources'] if s['id'] == 'scene'), True).pop('yx_p4_product')
        assert left['sources'] == right['sources']
        if updates:
            assert (after_state['a'], after_state['b'], after_state['revision']) == (3, 7, 3)
            ack = after_state['receipts'][message['command_id']]
            assert ack['request_hash'] == request.semantic_hash(message)
            assert load(Path(resource['intent_path']))['request_hash'] == request.semantic_hash(message)
            assert after_state['receipts']['existing-history'] == before_state['receipts']['existing-history']
            if case == 'success':
                assert load(Path(resource['working_path']))['observed_revision'] == 3
            else:
                assert responses[0]['execution_status'] == 'accepted' and responses[0]['persistence_status'] == 'unknown'
        else:
            assert after_state == before_state
            assert not os.path.isfile(resource['working_path'])
        assert all(digest(p) == value for p, value in evidence_resources.items())
        assert all(digest(p) == value for p, value in existing.items())
        assert all(digest(p) == value for p, value in protected.items())
        result = dict(case=case, updates=updates, responses=len(responses), warmup_responses=1,
                      dll_sha256=digest(deployed), batch_pin=pin, trace_sha256=digest(directory/'execute.tsv'),
                      response_sha256=digest(response_path), before_sha256=digest(directory/'before.json'),
                      after_sha256=digest(directory/'after.json'))
        (directory/'result.json').write_text(json.dumps(result, indent=2))
        summaries.append(result)
        print(f'restore_resource: obs={args.version}, case={case}, responses={len(responses)}, updates={updates}, gate=blocked', flush=True)
    output = dict(version=args.version, cases=len(summaries), results=summaries)
    (ROOT/f'restore-resource-{args.version}-{args.run}-summary.json').write_text(json.dumps(output, indent=2))
    print(f'restore_resource_summary: obs={args.version}, cases={len(summaries)}, responses={sum(r["responses"] for r in summaries)}, updates={sum(r["updates"] for r in summaries)}, negative_updates=0', flush=True)


if __name__ == '__main__':
    main()
