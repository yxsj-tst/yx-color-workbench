"""Offline audit of CR06/CR11 isolated-service boundary evidence."""
import argparse

import command_request_codec as request
import command_result_codec as response
from protected_restore_catalog import ProtectedRestoreCatalog
from restore_recovery_service import strict_json
from run_completion_boundary_probe import CASES
from run_context_gate_probe import ROOT, digest, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    for version in ('30', '33'):
        directory = ROOT/f'completion-boundary-{version}-{args.run}'
        summary = load(directory/'result.json')
        assert summary['obs_queries'] == 9 and summary['query_updates'] == summary['restore_replays'] == 0
        assert [r['case'] for r in summary['cases']] == list(CASES)
        for name, sha in summary['files'].items():
            assert digest(directory/name) == sha
        assert sum(row['controller_crash'] for row in summary['cases']) == 4
        for row in summary['cases']:
            case = row['case']
            evidence = directory/case
            root = evidence/'owned'
            for name, sha in row['owned_inventory'].items():
                assert digest(root/name) == sha
            assert [r['name'] for r in row['workers']] == ['bootstrap', 'enroll', 'confirm', 'inspect']
            workers = {r['name']: r for r in row['workers']}
            for worker in workers.values():
                for extension in ('stdout', 'stderr'):
                    assert digest(evidence/f'{worker["name"]}.{extension}') == worker[f'{extension}_sha256']
            confirmed = workers['confirm']
            if row['controller_crash']:
                assert confirmed['exit_code'] == 77 and (evidence/'confirm.stdout').read_bytes() == b''
            else:
                failure = response.validate(confirmed['result']['response'])
                assert failure['outcome'] == 'unknown' and failure['execution_status'] == 'accepted'
                assert failure['persistence_status'] == 'unknown' and failure['reason'] == 'completion_record_unavailable'
            inspected = response.validate(workers['inspect']['result']['response'])
            assert inspected['outcome'] == row['expected']
            assert inspected['execution_status'] == 'accepted' and inspected['result']['revision'] == 3
            assert inspected['write_gate'] == 'blocked'
            query = request.validate(load(directory/f'{case}.query.json'))
            assert inspected['request_id'] == query['request_id'] and inspected['request_hash'] == query['expected_request_hash']
            assert query['operation'] == 'query'
            assert all(e['request']['operation'] == 'query' for e in load(directory/f'{case}.batch.json')['entries'])
            if row['expected'] == 'committed':
                proof = strict_json((root/'resources/completion.json').read_bytes())
                assert proof['request_hash'] == query['expected_request_hash'] and proof['result'] == inspected['result']
            else:
                assert not (root/'resources/completion.json').is_file()
            ticket_id = workers['enroll']['result']['ticket_id']
            installation = query['requested_binding']['installation_id']
            catalog = ProtectedRestoreCatalog(root, installation_id=installation)
            before = digest(catalog.path)
            service = catalog.resolve(ticket_id)
            rechecked = response.decode(service.inspect((directory/f'{case}.results.jsonl').read_bytes(), query=query, restart_verified=True))
            assert rechecked['outcome'] == row['expected'] and digest(catalog.path) == before
        for name in ('baseline', *CASES):
            trace = (directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
            assert '\tgate_check_FAIL\t' not in trace and '\ttx_applied\t' not in trace
            assert 'failed=0 applied=0\t' in trace and '\tmodule_unload\t' in trace
        print(f'completion_boundary_evidence: obs={version}, cases=8, controller_crashes=4, obs_queries=9, unpublished=unknown, published_response_lost=committed, gate=blocked')
    print('scope=isolated_current_state_service_and_NTFS_publish; production_transport_disk_full_power_loss_and_concurrent_writers=unverified')


if __name__ == '__main__':
    main()
