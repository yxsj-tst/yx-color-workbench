"""Run metadata-only continuation cases in disposable portable OBS hosts."""
import argparse
import json
import os
import re
import shutil
import uuid
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context

CASES = ('pending', 'saved', 'corrupt', 'missing', 'tampered', 'divergent', 'duplicate_new', 'no_registry')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--interrupt-at', choices=['continue_protected', 'continue_save_requested', 'continue_saved', 'continue_decision_saved'])
    parser.add_argument('--retry-tamper', choices=['protection', 'receipt', 'decision'])
    args = parser.parse_args()
    if args.retry_tamper and not args.interrupt_at:
        parser.error('--retry-tamper requires --interrupt-at')
    assert re.fullmatch(r'[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT / 'obs-33.0.3'
    scenes = host / 'config/obs-studio/basic/scenes'
    deployed = (host / 'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host / 'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT / 'p4-context-probe.dll', deployed)
    results = []
    for case in (('pending',) if args.interrupt_at else CASES):
        directory = ROOT / f'continue-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing = {p: digest(p) for p in scenes.glob('*.json')}
        fixture = load(ROOT / f'gui-{args.version}-imported-snapshot.json')
        old, new = str(uuid.uuid4()), str(uuid.uuid4())
        fixture['name'] = f'P4-Continue-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id'] = old
        scene = next(s for s in fixture['sources'] if s['id'] == 'scene')
        scene['settings']['yx_p4_gate_probe_value'] = 43
        checkpoint = directory / 'original-checkpoint.json'
        checkpoint.write_text(json.dumps(fixture), encoding='utf-8')
        entry = dict(previous_context=old, new_context=new, checkpoint=str(checkpoint),
                     checkpoint_sha256=digest(checkpoint), binding_state='bound_unconfirmed')
        registry = directory / 'original-registration.json'
        registry.write_text(json.dumps(entry), encoding='utf-8')
        if case == 'saved':
            fixture['modules']['yx_p4_context']['obs_context_id'] = new
        elif case == 'divergent':
            fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
        elif case == 'corrupt':
            registry.write_text('{ broken registration')
        elif case == 'missing':
            checkpoint.rename(directory / 'checkpoint-held.json')
        elif case == 'tampered':
            checkpoint.write_bytes(checkpoint.read_bytes() + b'\n')
        elif case == 'no_registry':
            registry.rename(directory / 'registry-held.json')
        elif case == 'duplicate_new':
            duplicate = json.loads(json.dumps(fixture))
            duplicate['name'] += '-conflict'
            duplicate['modules']['yx_p4_context']['obs_context_id'] = new
            clone = scenes / f'P4ContinueConflict{args.version}{args.run}.json'
            assert not clone.exists()
            clone.write_text(json.dumps(duplicate), encoding='utf-8')
            existing[clone] = digest(clone)
        active = scenes / f'P4Continue{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture), encoding='utf-8')
        (directory / 'before.json').write_text(json.dumps(fixture), encoding='utf-8')
        protected = {p: digest(p) for p in (checkpoint, registry) if p.exists()}
        decision = directory / 'decision.json'
        protection = directory / 'pre-continue.json'
        accepted = case in ('pending', 'saved')
        expected = 14 if accepted else 11
        env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1',
                   YX_P4_SCENES=str(scenes), YX_P4_ACTIVE_FILE=str(active),
                   YX_P4_CHECKPOINT=str(checkpoint), YX_P4_REGISTRY=str(registry),
                   YX_P4_CONTINUE_SCENARIO='accept' if accepted else 'reject',
                   YX_P4_CONTINUE_DECISION=str(decision), YX_P4_CONTINUE_PROTECT=str(protection),
                   YX_P4_EVENT_LOG=str(directory / 'continue.tsv'))
        if args.interrupt_at:
            env['YX_P4_INTERRUPT_MODE'] = 'terminate'
            env['YX_P4_INTERRUPT_AT'] = args.interrupt_at
            env['YX_P4_EVENT_LOG'] = str(directory / 'interrupted.tsv')
            assert run_host(host, fixture['name'], env) == 77
            interrupted = (directory / 'interrupted.tsv').read_text(encoding='utf-8-sig')
            assert f'\tfault_injection\t{args.interrupt_at}\t' in interrupted
            assert '\tmodule_unload\t' not in interrupted and '\twrite_applied\t' not in interrupted
            assert context(load(active)) in (old, new) and load(active)['sources'] == fixture['sources']
            retry_context = context(load(active))
            if args.retry_tamper:
                tamper = {'protection': protection, 'receipt': directory / 'pre-continue.json.receipt',
                          'decision': decision}[args.retry_tamper]
                assert tamper.exists()
                shutil.copy2(tamper, directory / 'before-retry-tamper.json')
                tamper.write_text('{ deliberately corrupt retry evidence')
                accepted, expected = False, 11
                env['YX_P4_CONTINUE_SCENARIO'] = 'reject'
            for path in (protection, decision, directory / 'pre-continue.json.receipt'):
                if path.exists():
                    protected[path] = digest(path)
            env.pop('YX_P4_INTERRUPT_AT')
            env['YX_P4_EVENT_LOG'] = str(directory / 'continue.tsv')
        assert run_host(host, fixture['name'], env) == 0
        trace = (directory / 'continue.tsv').read_text(encoding='utf-8-sig')
        assert f'\tcontinue_summary\tpassed={expected} failed=0 applied=0\t' in trace
        assert '\tgate_check_FAIL\t' not in trace and '\twrite_applied\t' not in trace
        assert '\tmodule_unload\t' in trace
        assert load(active)['sources'] == fixture['sources']
        assert context(load(active)) == (new if accepted else (retry_context if args.interrupt_at else context(fixture)))
        assert all(digest(p) == sha for p, sha in protected.items())
        assert all(digest(p) == sha for p, sha in existing.items())
        if accepted:
            assert load(protection) == fixture
            record = load(decision)
            assert record['context'] == new and record['source_uuid'] == scene['uuid']
            assert record['pre_continue_sha256'] == digest(protection)
            assert record['state'] == 'awaiting_reconfirmation'
            if case == 'saved':
                assert '\tcontinue_action\talready_saved_reconcile_only\t' in trace
                assert '\tcontinue_action\tsave_original_transaction_context\t' not in trace
            protected.update({p: digest(p) for p in (decision, protection)})
            env.pop('YX_P4_CONTINUE_SCENARIO')
            env['YX_P4_EVENT_LOG'] = str(directory / 'restart.tsv')
            assert run_host(host, fixture['name'], env) == 0
            restart = (directory / 'restart.tsv').read_text(encoding='utf-8-sig')
            assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in restart
            assert '\tmodule_unload\t' in restart and '\twrite_applied\t' not in restart
            assert context(load(active)) == new and load(active)['sources'] == fixture['sources']
            assert all(digest(p) == sha for p, sha in protected.items())
            expected += 5
        elif not args.interrupt_at:
            assert not decision.exists() and not protection.exists()
        result = dict(case=case, accepted=accepted, checks=expected, writes=0,
                      interrupted_at=args.interrupt_at,
                      retry_tamper=args.retry_tamper,
                      old_context=old, transaction_new_context=new, resulting_context=context(load(active)),
                      source_uuid=scene['uuid'], dll_sha256=digest(deployed),
                      trace_sha256=digest(directory / 'continue.tsv'))
        (directory / 'result.json').write_text(json.dumps(result, indent=2))
        results.append(result)
        print(f'continue_registration: obs={args.version}, case={case}, accepted={accepted}, checks={expected}/{expected}, writes=0', flush=True)
    summary = dict(version=args.version, cases=len(results), checks=sum(r['checks'] for r in results), results=results)
    destination = ROOT / f'continue-{args.version}-{args.run}-summary.json'
    assert not destination.exists()
    destination.write_text(json.dumps(summary, indent=2))
    print(f'continue_summary: obs={args.version}, cases={len(results)}, checks={summary["checks"]}, writes=0', flush=True)


if __name__ == '__main__':
    main()
