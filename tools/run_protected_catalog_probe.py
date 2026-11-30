"""Independent lab controller processes reload a DPAPI catalog after exits/crashes.

Only a disposable portable OBS is launched; helper crash terminates itself.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import command_request_codec as request
from obs_request_adapter import prepare_batch
from restore_recovery_service import RestoreRecoveryService, canonical, make_ticket
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host


def inventory(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob('*') if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--base', default='recoveryBase1')
    args = parser.parse_args()
    assert all(re.fullmatch('[a-zA-Z0-9]+', v) for v in (args.run, args.base))
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    source = ROOT/f'restore-resource-{args.version}-{args.base}-success'
    directory = ROOT/f'protected-catalog-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    root = directory/'owned'
    root.mkdir()
    resources_root = root/'resources'
    resources_root.mkdir()
    entry = load(source/'execute.batch.json')['entries'][0]
    original, resources = entry['request'], copy.deepcopy(entry['resources'])
    installation = original['requested_binding']['installation_id']
    source_inventory = inventory(source)
    for kind in ('target', 'protection'):
        path = resources_root/f'{kind}.json'
        shutil.copyfile(resources[kind]['path'], path)
        resources[kind]['path'] = str(path)
    for key, name in (('intent_path', 'intent.json'), ('working_path', 'working.json')):
        path = resources_root/name
        shutil.copyfile(resources[key], path)
        resources[key] = str(path)
    active = host/f'config/obs-studio/basic/scenes/P4Resource{args.version}{args.base}success.json'
    other_scenes = {p: digest(p) for p in active.parent.glob('*.json') if p != active}
    # Explicit setup reset of an inactive, private fixture; never a service action.
    active.write_bytes(canonical(load(source/'after.json')))
    before = load(active)
    query = dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                 command_id=original['command_id'], requested_binding=original['requested_binding'],
                 expected_request_hash=request.semantic_hash(original))
    (directory/'query.json').write_bytes(request.encode(query).encode())
    batch, pin = prepare_batch([request.encode(query)])
    (directory/'query.batch.json').write_bytes(batch)
    env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
    env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(active.parent),
               YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(host/'config/obs-studio/yx-p4-installation.json'),
               YX_P4_IDENTITY_REQUEST=str(source/'identity-request.json'), YX_P4_DISPATCH_READ='1', YX_P4_DISPATCH_WRITE='0',
               YX_P4_DISPATCH_BATCH=str(directory/'query.batch.json'), YX_P4_DISPATCH_PIN=pin,
               YX_P4_DISPATCH_RESULTS=str(directory/'query.results.jsonl'), YX_P4_EVENT_LOG=str(directory/'query.tsv'))
    assert run_host(host, before['name'], env) == 0
    trace = (directory/'query.tsv').read_text(encoding='utf-8-sig')
    assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
    assert '\ttx_applied\t' not in trace and 'failed=0 applied=0\t' in trace
    assert load(active)['sources'] == before['sources']
    (directory/'query.scene.json').write_bytes(canonical(load(active)))
    ticket, ticket_pin = make_ticket(original, resources, root=resources_root, scene_file=active)
    ticket_path = resources_root/'ticket.json'
    ticket_path.write_bytes(ticket)
    raw_response = (directory/'query.results.jsonl').read_bytes()
    service = RestoreRecoveryService(ticket_path, ticket_pin=ticket_pin)
    assert json.loads(service.confirm(raw_response, query=query, restart_verified=True, session_can_confirm=True))['outcome'] == 'committed'
    (directory/'registration-input.json').write_bytes(canonical(dict(ticket=str(ticket_path), ticket_pin=ticket_pin,
                                                                installation_id=installation)))
    rows = []
    def worker(name, operation, *, extra=(), code=0, own_root=root, own_installation=installation):
        command = [sys.executable, '-B', str(Path(__file__).with_name('protected_catalog_worker.py')),
                   '--root', str(own_root), '--installation', own_installation, '--operation', operation, *extra]
        run = subprocess.run(command, capture_output=True, timeout=15)
        (directory/f'{name}.stdout').write_bytes(run.stdout)
        (directory/f'{name}.stderr').write_bytes(run.stderr)
        assert run.returncode == code if code is not None else run.returncode != 0
        result = json.loads(run.stdout) if run.returncode == 0 else None
        rows.append(dict(case=name, exit_code=run.returncode, result=result,
                         stdout_sha256=digest(directory/f'{name}.stdout'), stderr_sha256=digest(directory/f'{name}.stderr')))
        return result
    worker('bootstrap', 'bootstrap')
    registered = worker('enroll', 'enroll', extra=['--ticket', str(ticket_path), '--pin', ticket_pin])
    ticket_id = registered['ticket_id']
    inspect_args = ['--ticket-id', ticket_id, '--query', str(directory/'query.json'),
                    '--response', str(directory/'query.results.jsonl')]
    pre = inventory(root)
    reopened = worker('restart-inspect', 'inspect', extra=inspect_args)
    assert reopened['response']['outcome'] == 'committed' and reopened['write_gate'] == 'blocked'
    assert registered['pid'] != reopened['pid'] and inventory(root) == pre
    # Second intent is registered only; its enrollment does not execute or confirm it.
    second_original = copy.deepcopy(original)
    second_original['command_id'] = 'catalogSecondIntent'
    second_ticket, second_pin = make_ticket(second_original, resources, root=resources_root, scene_file=active)
    second_path = resources_root/'second-ticket.json'
    second_path.write_bytes(second_ticket)
    extra = ['--ticket', str(second_path), '--pin', second_pin]
    old_catalog = (root/'catalog.dpapi').read_bytes()
    worker('crash-before-replace', 'enroll', extra=[*extra, '--crash-at', 'temp_written'], code=77)
    assert (root/'catalog.dpapi').read_bytes() == old_catalog
    pre = inventory(root)
    loaded = worker('load-after-before-crash', 'load')
    assert loaded['entries'] == 1 and loaded['generation'] == 1 and inventory(root) == pre
    worker('crash-after-replace', 'enroll', extra=[*extra, '--crash-at', 'replaced'], code=77)
    pre = inventory(root)
    loaded = worker('load-after-after-crash', 'load')
    assert loaded['entries'] == 2 and loaded['generation'] == 2 and inventory(root) == pre
    again = worker('inspect-after-crash', 'inspect', extra=inspect_args)
    assert again['response']['outcome'] == 'committed' and inventory(root) == pre
    protected = (root/'catalog.dpapi').read_bytes()
    changed = bytearray(protected)
    changed[len(changed)//2] ^= 1
    (root/'catalog.dpapi').write_bytes(changed)
    pre = inventory(root)
    worker('corrupted-catalog', 'load', code=None)
    assert inventory(root) == pre
    (root/'catalog.dpapi').write_bytes(protected)
    (root/'catalog.dpapi').rename(root/'catalog.missing')
    pre = inventory(root)
    worker('missing-catalog', 'load', code=None)
    assert inventory(root) == pre and not (root/'catalog.dpapi').exists()
    (root/'catalog.missing').rename(root/'catalog.dpapi')
    pre = inventory(root)
    worker('wrong-installation', 'load', own_installation=str(uuid.uuid4()), code=None)
    worker('unknown-ticket', 'inspect', extra=['--ticket-id', str(uuid.uuid4()), *inspect_args[2:]], code=None)
    assert inventory(root) == pre
    ticket_path.write_bytes(ticket+b' ')
    pre = inventory(root)
    worker('changed-ticket', 'inspect', extra=inspect_args, code=None)
    assert inventory(root) == pre
    ticket_path.write_bytes(ticket)
    relocated = directory/'relocated'
    relocated.mkdir()
    (relocated/'catalog.dpapi').write_bytes(protected)
    pre = inventory(relocated)
    worker('relocated-catalog', 'load', own_root=relocated, code=None)
    assert inventory(relocated) == pre
    assert inventory(source) == source_inventory and all(digest(p) == sha for p, sha in other_scenes.items())
    assert load(active)['sources'] == before['sources']
    summary = dict(version=args.version, controller_cases=rows, actual_controller_crashes=2,
                   obs_restart_queries=1, query_updates=0, automatic_replays=0,
                   catalog_sha256=digest(root/'catalog.dpapi'), owned_inventory=inventory(root))
    (directory/'result.json').write_bytes(canonical(summary))
    print(f'protected_catalog: obs={args.version}, controller_cases={len(rows)}, controller_crashes=2, obs_queries=1, query_updates=0, automatic_replay=0, restored_gate=blocked', flush=True)


if __name__ == '__main__':
    main()
