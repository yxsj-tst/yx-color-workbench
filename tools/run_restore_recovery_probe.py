"""Actual restart queries and isolated interruption tests for resource recovery.

Evidence-file fault cases reuse one fresh OBS observation per endpoint and are
reported as proof checks, not separate runtime observations.
"""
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
from command_result_codec import ProtocolError
from obs_request_adapter import prepare_batch
from restore_recovery_service import RestoreRecoveryService, canonical, make_ticket
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host

PROOF_CASES = ('complete', 'norecord', 'lostcatalog', 'changedticket', 'missingtarget',
               'missingprotection', 'missingintent', 'missingwork', 'changedcompletion', 'diskdivergence')


def inventory(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob('*') if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert all(re.fullmatch('[a-zA-Z0-9]+', s) for s in (args.run, args.base))
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    source = ROOT/f'restore-resource-{args.version}-{args.base}-success'
    directory = ROOT/f'resource-recovery-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    active = host/f'config/obs-studio/basic/scenes/P4Resource{args.version}{args.base}success.json'
    original = load(source/'execute.batch.json')['entries'][0]['request']
    old_resources = load(source/'execute.batch.json')['entries'][0]['resources']
    # Explicit disposable-fixture reset from the retained successful test
    # snapshot; this is never a recovery action performed by the service.
    active.write_bytes(canonical(load(source/'after.json')))
    baseline_scene = load(active)
    env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
    env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(active.parent),
               YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(host/'config/obs-studio/yx-p4-installation.json'),
               YX_P4_IDENTITY_REQUEST=str(source/'identity-request.json'),
               YX_P4_DISPATCH_READ='1', YX_P4_DISPATCH_WRITE='0')
    other_scenes = {p: digest(p) for p in active.parent.glob('*.json') if p != active}
    base_evidence = inventory(source)

    def query_message():
        return dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                    command_id=original['command_id'], requested_binding=original['requested_binding'],
                    expected_request_hash=request.semantic_hash(original))

    def launch(name, content, pin, *, fault=None):
        (directory/f'{name}.batch.json').write_bytes(content)
        local = dict(env)
        local.update(YX_P4_DISPATCH_BATCH=str(directory/f'{name}.batch.json'), YX_P4_DISPATCH_PIN=pin,
                     YX_P4_DISPATCH_RESULTS=str(directory/f'{name}.results.jsonl'),
                     YX_P4_EVENT_LOG=str(directory/f'{name}.tsv'), YX_P4_DISPATCH_WRITE='1' if fault else '0')
        if fault:
            local.update(YX_P4_INTERRUPT_AT=fault, YX_P4_INTERRUPT_MODE='terminate')
        code = run_host(host, baseline_scene['name'], local)
        assert code == (77 if fault else 0)
        trace = (directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
        assert '\tgate_check_FAIL\t' not in trace
        if fault:
            assert f'\tfault_injection\t{fault}\t' in trace
            assert not (directory/f'{name}.results.jsonl').exists()
            return None
        assert '\tmodule_unload\t' in trace and 'failed=0 applied=0\t' in trace
        assert '\ttx_applied\t' not in trace
        lines = (directory/f'{name}.results.jsonl').read_text().splitlines()
        assert len(lines) == 1
        return lines[0]

    def ticket_for(root, *, completed_artifacts=True):
        root.mkdir()
        resources = copy.deepcopy(old_resources)
        for kind in ('target', 'protection'):
            path = root/f'{kind}.json'
            shutil.copyfile(old_resources[kind]['path'], path)
            resources[kind]['path'] = str(path)
        for key, name in (('intent_path', 'intent.json'), ('working_path', 'working.json')):
            path = root/name
            if completed_artifacts:
                shutil.copyfile(old_resources[key], path)
            resources[key] = str(path)
        ticket, pin = make_ticket(original, resources, root=root, scene_file=active)
        path = root/'ticket.json'
        path.write_bytes(ticket)
        return RestoreRecoveryService(path, ticket_pin=pin), resources, pin

    query = query_message()
    batch, pin = prepare_batch([request.encode(query)])
    before = load(active)
    raw = launch('restart-query', batch, pin)
    assert load(active)['sources'] == before['sources']
    (directory/'restart-query.scene.json').write_bytes(canonical(load(active)))
    proof_rows = []
    for case in PROOF_CASES:
        root = directory/case
        service, resources, ticket_pin = ticket_for(root)
        if case not in ('norecord', 'lostcatalog', 'changedticket'):
            confirmed = json.loads(service.confirm(raw, query=query, restart_verified=True, session_can_confirm=True))
            assert confirmed['outcome'] == 'committed'
        if case == 'lostcatalog':
            (root/'ticket.json').rename(root/'lost-ticket.json')
        elif case == 'changedticket':
            with (root/'ticket.json').open('ab') as output:
                output.write(b' ')
        elif case.startswith('missing'):
            key = case.removeprefix('missing')
            path = resources[key]['path'] if key in ('target', 'protection') else resources['intent_path' if key == 'intent' else 'working_path']
            Path(path).rename(Path(path).with_suffix('.missing'))
        elif case == 'changedcompletion':
            (root/'completion.json').write_bytes(b'{}')
        elif case == 'diskdivergence':
            # Offline saved-evidence fault: do not modify the actual OBS scene.
            changed = copy.deepcopy(load(active))
            scene = next(s for s in changed['sources'] if s['uuid'] == original['requested_binding']['obs_source_uuid'])
            scene['filters'][0]['settings']['yx_p4_product']['revision'] += 1
            copy_path = root/'divergent-scene.json'
            copy_path.write_bytes(canonical(changed))
            ticket, ticket_pin = make_ticket(original, resources, root=root, scene_file=copy_path)
            (root/'ticket.json').write_bytes(ticket)
            service = RestoreRecoveryService(root/'ticket.json', ticket_pin=ticket_pin)
        pre = inventory(root)
        result_raw = service.inspect(raw, query=query, restart_verified=True)
        assert inventory(root) == pre, 'query changed evidence'
        result = json.loads(result_raw)
        assert result['outcome'] == ('committed' if case == 'complete' else 'unknown')
        assert result['execution_status'] == 'accepted' and result['write_gate'] == 'blocked'
        (root/'reconciled.json').write_text(result_raw, encoding='utf-8')
        proof_rows.append(dict(case=case, outcome=result['outcome'], ticket_pin=ticket_pin,
                               proof_inventory=pre, response_sha256=digest(root/'reconciled.json')))
    faults = []
    for name, point in (('intent-interrupt', 'restore_intent'), ('unsaved-interrupt', 'restore_accepted_unsaved')):
        root = directory/name
        service, resources, ticket_pin = ticket_for(root, completed_artifacts=False)
        # Reuse this disposable scene file, avoiding duplicate context IDs.
        # Original test snapshots stay unchanged; only its private active fixture resets.
        active.write_bytes(canonical(load(source/'before.json')))
        before = load(active)
        sent = dict(original, request_id=str(uuid.uuid4()))
        entry = dict(request=sent, semantic_hash=request.semantic_hash(sent), resources=resources)
        batch = canonical(dict(schema='scratch-pinned-batch-v0', entries=[entry]))
        launch(name, batch, hashlib.sha256(batch).hexdigest(), fault=point)
        assert load(active)['sources'] == before['sources']
        (directory/f'{name}-query.scene.json').write_bytes(canonical(load(active)))
        query = query_message()
        batch, pin = prepare_batch([request.encode(query)])
        raw_unknown = launch(name+'-query', batch, pin)
        assert load(active)['sources'] == before['sources']
        pre = inventory(root)
        result_raw = service.inspect(raw_unknown, query=query, restart_verified=True)
        result = json.loads(result_raw)
        assert result['outcome'] == 'unknown' and result['execution_status'] == 'unknown'
        assert result['result'] is None and result['write_gate'] == 'blocked'
        assert inventory(root) == pre
        try:
            service.confirm(raw_unknown, query=query, restart_verified=True, session_can_confirm=True)
        except (ProtocolError, OSError, KeyError):
            pass
        else:
            raise AssertionError('missing durable receipt was confirmed')
        assert inventory(root) == pre
        (root/'reconciled.json').write_text(result_raw, encoding='utf-8')
        faults.append(dict(case=name, point=point, execution_updates=int(name == 'unsaved-interrupt'),
                           ticket_pin=ticket_pin, response_sha256=digest(root/'reconciled.json')))
        print(f'resource_recovery_fault: obs={args.version}, case={name}, outcome=unknown, query_updates=0, automatic_replay=0', flush=True)
    assert inventory(source) == base_evidence
    assert all(digest(p) == value for p, value in other_scenes.items())
    deployed = host/('obs-plugins/64bit/p4-context-probe.dll' if args.version == '30' else 'plugins/p4-context-probe/p4-context-probe.dll')
    snapshots = {p.name: digest(p) for p in directory.glob('*.scene.json')}
    summary = dict(version=args.version, base=args.base, scene_snapshots=snapshots,
                   dll_sha256=digest(deployed), proof_cases=proof_rows, interruptions=faults,
                   restart_queries=3, query_parameter_updates=0, automatic_replays=0)
    (directory/'result.json').write_bytes(canonical(summary))
    print(f'resource_recovery_summary: obs={args.version}, evidence_fault_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, automatic_replay=0', flush=True)


if __name__ == '__main__':
    main()
