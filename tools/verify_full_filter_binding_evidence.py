"""Verify actual filter identity gating and full-tuple completion artifacts."""
import hashlib
import uuid
from run_context_gate_probe import ROOT,digest,load
from run_full_filter_binding_probe import CASES


def main():
    hashes=set()
    for version in ('30','33'):
        summary=load(ROOT/f'filter-binding-{version}-r1-summary.json')
        assert summary['cases']==13 and summary['checks']==145
        assert {r['case'] for r in summary['results']}==set(CASES)
        for result in summary['results']:
            directory=ROOT/f'filter-binding-{version}-r1-{result["case"]}'
            assert load(directory/'result.json')==result
            assert digest(directory/'events.tsv')==result['trace_sha256']
            assert digest(directory/'identity-request.json')==result['request_sha256']
            log=(directory/'events.tsv').read_text(encoding='utf-8-sig')
            expected=12 if result['allowed'] else 11
            assert f'\tidentity_summary\tpassed={expected} failed=0 applied={result["updates"]}\t' in log
            assert '\tgate_check_FAIL\t' not in log and '\tmodule_unload\t' in log
            assert result['updates']==int(result['case'] in ('allow','rename'))
            for value in result['identity'].values():uuid.UUID(value)
            for value in result['resulting_filter_ids']:uuid.UUID(value)
            if result['allowed']:
                cp=load(directory/'product-checkpoint.json')
                assert cp['installation_id']==result['identity']['installation_id']
                assert cp['filter_instance_id']==result['identity']['filter_instance_id']
            else:assert not (directory/'product-checkpoint.json').exists()
            hashes.add(result['dll_sha256'])
        for label,mismatch in (('fullSuccess1',None),('fullMismatchinstallation','installation'),('fullMismatchfilter','filter')):
            directory=ROOT/f'persistence-{version}-{label}-success'
            result=load(directory/'result.json')
            assert result['full_identity'] and result['identity_query_mismatch']==mismatch
            assert result['committed_emitted'] and result['query_updates']==0
            identity=result['identity']
            report=load(directory/'completion.json')
            assert report['installation_id']==identity['installation_id']
            assert report['filter_instance_id']==identity['filter_instance_id']
            assert report['context']==identity['obs_context_id'] and report['source_uuid']==identity['obs_source_uuid']
            canonical=(f'installation={identity["installation_id"]};context={identity["obs_context_id"]};'
                       f'source={identity["obs_source_uuid"]};filter={identity["filter_instance_id"]};'
                       'input=scratch-input-v0;base=2;a=3;b=7')
            assert report['request_hash']==hashlib.sha256(canonical.encode('ascii')).hexdigest()
            expected='identity_mismatch' if mismatch else 'committed_unconfirmed'
            assert result['query_status']==expected
            for attempt in (1,2):
                log=(directory/f'query{attempt}.tsv').read_text(encoding='utf-8-sig')
                assert f'\tpersist_query\t{expected}\t' in log
                assert '\tpersist_summary\tpassed=10 failed=0 applied=0\t' in log
                assert '\ttx_applied\t' not in log
            for filename,sha in result['evidence_hashes'].items():assert digest(directory/filename)==sha
            hashes.add(result['dll_sha256'])
        for mismatch in ('filter','duplicate'):
            directory=ROOT/f'persistence-{version}-fullDisk{mismatch}-success'
            result=load(directory/'result.json')
            assert result['full_identity'] and result['disk_identity_mismatch']==mismatch
            assert not result['committed_emitted'] and result['query_status']=='disk_live_mismatch'
            assert result['checks']==31 and result['query_updates']==0
            assert not (directory/'completion.json').exists()
            observed=load(directory/'wrong-filter-observation.json')
            actual=load(directory/'loaded-before-query.json')
            observed_filters=next(s for s in observed['sources'] if s['id']=='scene')['filters']
            actual_filters=next(s for s in actual['sources'] if s['id']=='scene')['filters']
            assert observed_filters[0]['settings']['yx_p4_product']==actual_filters[0]['settings']['yx_p4_product']
            if mismatch=='filter':
                assert observed_filters[0]['settings']['p4_filter_instance_id']!=actual_filters[0]['settings']['p4_filter_instance_id']
            else:assert len(observed_filters)==2 and len(actual_filters)==1
            for name in ('begin','query1','query2'):
                log=(directory/f'{name}.tsv').read_text(encoding='utf-8-sig')
                assert '\tpersist_committed\t' not in log and '\tgate_check_FAIL\t' not in log
                if name!='begin':assert '\ttx_applied\t' not in log
            for filename,sha in result['evidence_hashes'].items():assert digest(directory/filename)==sha
            hashes.add(result['dll_sha256'])
        print(f'full_filter_identity: obs={version}, identity_cases=13/13, checks=145/145, full_tuple_save_paths=3/3, foreign_result_queries=rejected, wrong_filter_disk_cases=2/2')
    assert len(hashes)==1
    print(f'same_dll_sha256={hashes.pop()}')
    print('scope=real_SDK_scratch_filter_objects; production_installation_lifecycle_auth_renderer_and_concurrency=unverified')


if __name__=='__main__':main()
