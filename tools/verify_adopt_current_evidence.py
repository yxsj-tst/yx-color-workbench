"""Read-only checks of saved two-host adoption and restart evidence."""
import argparse
from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='r1')
    args = parser.parse_args()
    hashes = set()
    for version in ('30', '33'):
        directory = ROOT / f'adopt-{version}-{args.run}'
        result = load(directory / 'result.json')
        before = load(directory / 'before.json')
        scene = next(s for s in before['sources'] if s['id'] == 'scene')
        cp = load(directory / 'work-checkpoint.json')
        decision = load(directory / 'decision.json')
        assert result['checks'] == 27 and result['writes'] == 0
        assert result['checkpoint_sha256'] == digest(directory / 'work-checkpoint.json')
        assert result['decision_sha256'] == digest(directory / 'decision.json')
        assert decision['checkpoint_sha256'] == result['checkpoint_sha256']
        assert decision['state'] == result['state'] == 'awaiting_reconfirmation'
        assert cp['context'] == decision['context'] == context(before)
        assert cp['source_uuid'] == decision['source_uuid'] == scene['uuid']
        assert cp['scratch_settings'] == scene['settings'] and cp['scratch_value'] == 37
        assert (directory / 'old-checkpoint.json').read_text() == '{ invalid old checkpoint'
        assert (directory / 'old-registration.json').read_text() == '{ invalid old registration'
        for mode, count in (('adopt', 18), ('restart', 9)):
            trace = (directory / f'{mode}.tsv').read_text(encoding='utf-8-sig')
            assert f'\trecovery_summary\tpassed={count} failed=0 applied=0\t' in trace
            assert '\twrite_applied\t' not in trace and '\tgate_check_FAIL\t' not in trace
            assert '\tmodule_unload\t' in trace
        hashes.add(result['dll_sha256'])
        print(f'adopt_evidence: obs={version}, checks=27/27, writes=0, checkpoint_and_decision=valid, restart=unconfirmed')
    assert len(hashes) == 1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=scratch_scene_settings; production_identity_auth_revision_and_reconfirmation=not_implemented')


if __name__ == '__main__':
    main()
