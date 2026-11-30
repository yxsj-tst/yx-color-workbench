"""Actual controller failure/lost-response tests, with fresh isolated OBS queries."""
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
from restore_recovery_service import canonical, make_ticket
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host

CASES = ('fail_open', 'fail_prefix', 'fail_closed', 'blocked_path',
         'crash_prefix', 'crash_closed', 'crash_published', 'lost_response')


def inventory(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob('*') if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--base', default='recoveryBase1')
    args = parser.parse_args()
    assert all(re.fullmatch('[a-zA-Z0-9]+', s) for s in (args.run, args.base))
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    source = ROOT/f'restore-resource-{args.version}-{args.base}-success'
    directory = ROOT/f'completion-boundary-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    baseline = load(source/'after.json')
    source_inventory = inventory(source)
    entry = load(source/'execute.batch.json')['entries'][0]
    original = entry['request']
    active = host/f'config/obs-studio/basic/scenes/P4Resource{args.version}{args.base}success.json'
    other_scenes = {p: digest(p) for p in active.parent.glob('*.json') if p != active}
    active.write_bytes(canonical(baseline))  # Trusted private-fixture setup only.
    installation = original['requested_binding']['installation_id']

    def query_obs(name):
        query = dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                     command_id=original['command_id'], requested_binding=original['requested_binding'],
                     expected_request_hash=request.semantic_hash(original))
        query_path = directory/f'{name}.query.json'
        query_path.write_text(request.encode(query), encoding='utf-8')
        batch, pin = prepare_batch([request.encode(query)])
        batch_path = directory/f'{name}.batch.json'
        batch_path.write_bytes(batch)
        response_path = directory/f'{name}.results.jsonl'
        env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1', YX_P4_SCENES=str(active.parent),
                   YX_P4_FULL_IDENTITY='1', YX_P4_INSTALLATION_ANCHOR=str(host/'config/obs-studio/yx-p4-installation.json'),
                   YX_P4_IDENTITY_REQUEST=str(source/'identity-request.json'), YX_P4_DISPATCH_READ='1', YX_P4_DISPATCH_WRITE='0',
                   YX_P4_DISPATCH_BATCH=str(batch_path), YX_P4_DISPATCH_PIN=pin,
                   YX_P4_DISPATCH_RESULTS=str(response_path), YX_P4_EVENT_LOG=str(directory/f'{name}.tsv'))
        before = load(active)
        assert run_host(host, baseline['name'], env) == 0
        trace = (directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
        assert '\tgate_check_FAIL\t' not in trace and '\tmodule_unload\t' in trace
        assert '\ttx_applied\t' not in trace and 'failed=0 applied=0\t' in trace
        assert load(active)['sources'] == before['sources'] == baseline['sources']
        return query_path, response_path

    first_query, first_response = query_obs('baseline')
    cases = []
    for case in CASES:
        evidence = directory/case
        evidence.mkdir()
        root = evidence/'owned'
        root.mkdir()
        resources_root = root/'resources'
        resources_root.mkdir()
        resources = copy.deepcopy(entry['resources'])
        for kind in ('target', 'protection'):
            path = resources_root/f'{kind}.json'
            shutil.copyfile(resources[kind]['path'], path)
            resources[kind]['path'] = str(path)
        for field, name in (('intent_path', 'intent.json'), ('working_path', 'working.json')):
            path = resources_root/name
            shutil.copyfile(resources[field], path)
            resources[field] = str(path)
        raw_ticket, ticket_pin = make_ticket(original, resources, root=resources_root, scene_file=active)
        ticket_path = resources_root/'ticket.json'
        ticket_path.write_bytes(raw_ticket)
        workers = []
        def worker(name, operation, extra=(), expected=0):
            run = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('protected_catalog_worker.py')),
                '--root', str(root), '--installation', installation, '--operation', operation, *extra],
                capture_output=True, timeout=15)
            (evidence/f'{name}.stdout').write_bytes(run.stdout)
            (evidence/f'{name}.stderr').write_bytes(run.stderr)
            assert run.returncode == expected
            result = json.loads(run.stdout) if expected == 0 else None
            workers.append(dict(name=name, exit_code=run.returncode, result=result,
                                stdout_sha256=digest(evidence/f'{name}.stdout'), stderr_sha256=digest(evidence/f'{name}.stderr')))
            return result
        worker('bootstrap', 'bootstrap')
        enrolled = worker('enroll', 'enroll', ['--ticket', str(ticket_path), '--pin', ticket_pin])
        ticket_id = enrolled['ticket_id']
        flags = ['--ticket-id', ticket_id, '--query', str(first_query), '--response', str(first_response)]
        crash = case.startswith('crash') or case == 'lost_response'
        if case.startswith('fail'):
            point = {'fail_open': 'before_open', 'fail_prefix': 'prefix_written', 'fail_closed': 'record_closed'}[case]
            flags += ['--completion-fail-at', point]
        elif crash:
            point = {'crash_prefix': 'prefix_written', 'crash_closed': 'record_closed',
                     'crash_published': 'published', 'lost_response': 'before_response'}[case]
            flags += ['--completion-crash-at', point]
        else:
            (resources_root/'completion.json').mkdir()  # Real filesystem conflict, not an ACL/disk-full claim.
        confirmation = worker('confirm', 'confirm', flags, expected=77 if crash else 0)
        if crash:
            assert (evidence/'confirm.stdout').read_bytes() == b''
        else:
            result = confirmation['response']
            assert result['outcome'] == 'unknown' and result['execution_status'] == 'accepted'
            assert result['reason'] == 'completion_record_unavailable' and result['result']['revision'] == 3
        before_inspect = inventory(root)
        new_query, new_response = query_obs(case)
        observed = worker('inspect', 'inspect', ['--ticket-id', ticket_id, '--query', str(new_query), '--response', str(new_response)])
        expected = 'committed' if case in ('crash_published', 'lost_response') else 'unknown'
        assert observed['response']['outcome'] == expected
        assert observed['response']['execution_status'] == 'accepted' and observed['response']['result']['revision'] == 3
        assert observed['response']['write_gate'] == observed['write_gate'] == 'blocked'
        assert inventory(root) == before_inspect
        assert workers[-1]['result']['pid'] != enrolled['pid']
        cases.append(dict(case=case, expected=expected, controller_crash=crash,
                          workers=workers, owned_inventory=before_inspect))
        print(f'completion_boundary_case: obs={args.version}, case={case}, query={expected}, query_updates=0, restore_replays=0', flush=True)
    assert inventory(source) == source_inventory and all(digest(p) == sha for p, sha in other_scenes.items())
    assert load(active)['sources'] == baseline['sources']
    (directory/'final-scene.json').write_bytes(canonical(load(active)))
    summary = dict(version=args.version, cases=cases, obs_queries=9, query_updates=0, restore_replays=0,
                   files={p.name: digest(p) for p in directory.iterdir() if p.is_file()})
    (directory/'result.json').write_bytes(canonical(summary))
    print(f'completion_boundary_summary: obs={args.version}, cases=8, controller_crashes=4, obs_queries=9, query_updates=0, restore_replays=0', flush=True)


if __name__ == '__main__':
    main()
