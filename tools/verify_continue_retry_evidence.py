"""Verify saved secondary interruption/retry traces; does not start OBS."""
from run_context_gate_probe import ROOT, load, digest
from run_registration_recovery_probe import context

STAGES = ('continue_protected', 'continue_save_requested', 'continue_saved', 'continue_decision_saved')


def main():
    hashes = set()
    for version in ('30', '33'):
        host = ROOT if version == '30' else ROOT / 'obs-33.0.3'
        runs = [('retryMatrix' + stage.replace('continue_', '').replace('_', ''), stage, None) for stage in STAGES]
        runs += [('retryBad' + bad, 'continue_decision_saved' if bad == 'decision' else 'continue_protected', bad)
                 for bad in ('protection', 'receipt', 'decision')]
        for label, stage, bad in runs:
            directory = ROOT / f'continue-{version}-{label}-pending'
            result = load(directory / 'result.json')
            assert result['interrupted_at'] == stage and result['retry_tamper'] == bad
            assert result['accepted'] == (bad is None) and result['writes'] == 0
            interrupted = (directory / 'interrupted.tsv').read_text(encoding='utf-8-sig')
            retry = (directory / 'continue.tsv').read_text(encoding='utf-8-sig')
            assert f'\tfault_injection\t{stage}\t' in interrupted
            assert '\tmodule_unload\t' not in interrupted and '\twrite_applied\t' not in interrupted
            assert '\tgate_check_FAIL\t' not in retry and '\twrite_applied\t' not in retry
            assert digest(directory / 'continue.tsv') == result['trace_sha256']
            after = load(host / f'config/obs-studio/basic/scenes/P4Continue{version}{label}pending.json')
            assert after['sources'] == load(directory / 'before.json')['sources']
            assert context(after) == result['resulting_context']
            assert context(after) in (result['old_context'], result['transaction_new_context'])
            if bad is None:
                assert result['checks'] == 19 and context(after) == result['transaction_new_context']
                assert '\tcontinue_summary\tpassed=14 failed=0 applied=0\t' in retry
                decision = load(directory / 'decision.json')
                receipt = load(directory / 'pre-continue.json.receipt')
                assert decision['state'] == 'awaiting_reconfirmation'
                assert decision['pre_continue_sha256'] == receipt['protection_sha256'] == digest(directory / 'pre-continue.json')
                assert receipt['registry_sha256'] == digest(directory / 'original-registration.json')
                restart = (directory / 'restart.tsv').read_text(encoding='utf-8-sig')
                assert '\trecovery_summary\tpassed=5 failed=0 applied=0\t' in restart
                if stage == 'continue_decision_saved':
                    assert '\tcontinue_action\texisting_decision_reconciled\t' in retry
            else:
                assert result['checks'] == 11
                assert '\tcontinue_summary\tpassed=11 failed=0 applied=0\t' in retry
            hashes.add(result['dll_sha256'])
        print(f'continue_retry_evidence: obs={version}, interrupted_retries=4/4, checks=76/76, corrupt_retry_rejections=3/3, rejection_checks=33/33, parameter_writes=0')
    assert len(hashes) == 1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=self_process_termination_at_completed_steps; atomicity_power_loss_and_concurrency=unverified')


if __name__ == '__main__':
    main()
