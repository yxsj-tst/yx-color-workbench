"""Verify saved continuation evidence without starting OBS."""
import argparse
from run_context_gate_probe import ROOT, load, digest
from run_registration_recovery_probe import context
from run_continue_registration_probe import CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='r1')
    args = parser.parse_args()
    hashes = set()
    for version in ('30', '33'):
        summary = load(ROOT / f'continue-{version}-{args.run}-summary.json')
        assert summary['cases'] == 8 and summary['checks'] == 104
        assert {r['case'] for r in summary['results']} == set(CASES)
        host = ROOT if version == '30' else ROOT / 'obs-33.0.3'
        for result in summary['results']:
            case = result['case']
            directory = ROOT / f'continue-{version}-{args.run}-{case}'
            assert load(directory / 'result.json') == result
            assert digest(directory / 'continue.tsv') == result['trace_sha256']
            trace = (directory / 'continue.tsv').read_text(encoding='utf-8-sig')
            assert '\twrite_applied\t' not in trace and '\tgate_check_FAIL\t' not in trace
            assert '\tmodule_unload\t' in trace
            before = load(directory / 'before.json')
            after = load(host / f'config/obs-studio/basic/scenes/P4Continue{version}{args.run}{case}.json')
            assert after['sources'] == before['sources']
            assert context(after) == result['resulting_context'] and result['writes'] == 0
            if result['accepted']:
                assert case in ('pending', 'saved') and result['checks'] == 19
                assert context(after) == result['transaction_new_context'] != result['old_context']
                decision = load(directory / 'decision.json')
                assert decision['context'] == context(after) and decision['state'] == 'awaiting_reconfirmation'
                assert decision['pre_continue_sha256'] == digest(directory / 'pre-continue.json')
                assert load(directory / 'pre-continue.json') == before
                restart = (directory / 'restart.tsv').read_text(encoding='utf-8-sig')
                assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in restart
                assert '\twrite_applied\t' not in restart
            else:
                assert result['checks'] == 11 and context(after) == context(before)
                assert not (directory / 'decision.json').exists()
            hashes.add(result['dll_sha256'])
        print(f'continue_evidence: obs={version}, cases=8/8, checks=104/104, parameter_writes=0, success_restart=unconfirmed')
    assert len(hashes) == 1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=isolated_metadata_continuation; mid_continuation_crash_atomicity=unverified')


if __name__ == '__main__':
    main()
