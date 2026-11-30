"""Exercise scratch manual adoption and restart in isolated OBS 30/33 only."""
import argparse
import json
import os
import re
import shutil
import uuid

from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import run_host, context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert re.fullmatch(r'[a-zA-Z0-9]+', args.run)
    host = ROOT if args.version == '30' else ROOT / 'obs-33.0.3'
    directory = ROOT / f'adopt-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    scenes = host / 'config/obs-studio/basic/scenes'
    existing = {p: digest(p) for p in scenes.glob('*.json')}
    deployed = (host / 'obs-plugins/64bit/p4-context-probe.dll' if args.version == '30'
                else host / 'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT / 'p4-context-probe.dll', deployed)
    fixture = load(ROOT / f'gui-{args.version}-imported-snapshot.json')
    name = f'P4-Adopt-{args.version}-{args.run}'
    fixture['name'] = name
    fixture['modules']['yx_p4_context']['obs_context_id'] = str(uuid.uuid4())
    # Seed the test field in an offline fixture, never in a customer source.
    scene = next(s for s in fixture['sources'] if s['id'] == 'scene')
    scene['settings']['yx_p4_gate_probe_value'] = 37
    active = scenes / f'P4Adopt{args.version}{args.run}.json'
    assert not active.exists()
    active.write_text(json.dumps(fixture), encoding='utf-8')
    (directory / 'before.json').write_text(json.dumps(fixture), encoding='utf-8')
    oldcp = directory / 'old-checkpoint.json'
    oldregistry = directory / 'old-registration.json'
    oldcp.write_text('{ invalid old checkpoint')
    oldregistry.write_text('{ invalid old registration')
    protected = {p: digest(p) for p in (oldcp, oldregistry)}
    checkpoint = directory / 'work-checkpoint.json'
    decision = directory / 'decision.json'
    env = {k: v for k, v in os.environ.items() if not k.startswith('YX_P4_')}
    env.update(YX_P4_ISOLATED='1', YX_P4_RECOVERY_SCENARIO='1',
               YX_P4_SCENES=str(scenes), YX_P4_CHECKPOINT=str(oldcp),
               YX_P4_REGISTRY=str(oldregistry), YX_P4_ADOPT_CHECKPOINT=str(checkpoint),
               YX_P4_ADOPT_DECISION=str(decision))
    counts = []
    for mode, expected in (('adopt', 18), ('restart', 9)):
        env['YX_P4_ADOPT_SCENARIO'] = mode
        tracepath = directory / f'{mode}.tsv'
        env['YX_P4_EVENT_LOG'] = str(tracepath)
        assert run_host(host, name, env) == 0
        trace = tracepath.read_text(encoding='utf-8-sig')
        assert f'\trecovery_summary\tpassed={expected} failed=0 applied=0\t' in trace
        assert '\tgate_check_FAIL\t' not in trace and '\twrite_applied\t' not in trace
        assert '\tmodule_unload\t' in trace
        after = load(active)
        assert context(after) == context(fixture) and after['sources'] == fixture['sources']
        cp = load(checkpoint)
        entry = load(decision)
        assert cp['scratch_settings'] == scene['settings'] and cp['scratch_value'] == 37
        assert cp['context'] == context(fixture) and cp['source_uuid'] == scene['uuid']
        assert entry['state'] == 'awaiting_reconfirmation'
        assert entry['checkpoint_sha256'] == digest(checkpoint)
        assert entry['source_uuid'] == scene['uuid'] and entry['context'] == context(fixture)
        assert all(digest(p) == sha for p, sha in protected.items())
        assert all(digest(p) == sha for p, sha in existing.items())
        if mode == 'adopt':
            protected.update({p: digest(p) for p in (checkpoint, decision)})
        counts.append(expected)
        print(f'adopt_current: obs={args.version}, phase={mode}, checks={expected}/{expected}, writes=0, sources_and_evidence=preserved', flush=True)
    result = dict(version=args.version, checks=sum(counts), writes=0,
                  state='awaiting_reconfirmation', dll_sha256=digest(deployed),
                  checkpoint_sha256=digest(checkpoint), decision_sha256=digest(decision),
                  context=context(fixture), source_uuid=scene['uuid'])
    (directory / 'result.json').write_text(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
