"""Read-only checks of actual controller subprocess / protected catalog evidence."""
import argparse

import command_result_codec as response
from protected_restore_catalog import ProtectedRestoreCatalog
from run_context_gate_probe import ROOT, digest, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    expected = ['bootstrap', 'enroll', 'restart-inspect', 'crash-before-replace', 'load-after-before-crash',
                'crash-after-replace', 'load-after-after-crash', 'inspect-after-crash', 'corrupted-catalog',
                'missing-catalog', 'wrong-installation', 'unknown-ticket', 'changed-ticket', 'relocated-catalog']
    for version in ('30', '33'):
        directory = ROOT/f'protected-catalog-{version}-{args.run}'
        summary = load(directory/'result.json')
        assert summary['actual_controller_crashes'] == 2 and summary['obs_restart_queries'] == 1
        assert summary['query_updates'] == summary['automatic_replays'] == 0
        assert [r['case'] for r in summary['controller_cases']] == expected
        rows = {r['case']: r for r in summary['controller_cases']}
        for row in rows.values():
            for extension in ('stdout', 'stderr'):
                assert digest(directory/f'{row["case"]}.{extension}') == row[f'{extension}_sha256']
        assert rows['crash-before-replace']['exit_code'] == rows['crash-after-replace']['exit_code'] == 77
        assert rows['enroll']['result']['pid'] != rows['restart-inspect']['result']['pid']
        assert rows['load-after-before-crash']['result']['entries'] == 1
        assert rows['load-after-after-crash']['result']['entries'] == 2
        for name in ('restart-inspect', 'inspect-after-crash'):
            observed = response.validate(rows[name]['result']['response'])
            assert observed['outcome'] == 'committed' and observed['write_gate'] == 'blocked'
        for name in expected[8:]:
            assert rows[name]['exit_code'] != 0
        for name, sha in summary['owned_inventory'].items():
            assert digest(directory/'owned'/name) == sha
        assert digest(directory/'owned/catalog.dpapi') == summary['catalog_sha256']
        registration = load(directory/'registration-input.json')
        catalog = ProtectedRestoreCatalog(directory/'owned', installation_id=registration['installation_id'])
        before = digest(catalog.path)
        ticket_id = rows['enroll']['result']['ticket_id']
        assert catalog.resolve(ticket_id).ticket_pin == registration['ticket_pin']
        assert digest(catalog.path) == before
        trace = (directory/'query.tsv').read_text(encoding='utf-8-sig')
        assert '\tgate_check_FAIL\t' not in trace and '\ttx_applied\t' not in trace
        assert 'failed=0 applied=0\t' in trace and '\tmodule_unload\t' in trace
        print(f'protected_catalog_evidence: obs={version}, controller_cases=14, controller_crashes=2, obs_queries=1, read_only_reload=True, gate=blocked')
    print('scope=current_Windows_user_DPAPI_single_writer; rollback_protection=not_implemented; cross_account_acl_power_loss_and_production_auth=unverified')


if __name__ == '__main__':
    main()
