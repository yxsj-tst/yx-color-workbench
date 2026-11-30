"""Check draft result consistency and coverage of existing evidence labels.

Does not start OBS or implement/validate a runtime wire protocol.
"""
import csv
from pathlib import Path
from run_context_gate_probe import ROOT,load


def check(item):
    outcome=item['outcome']
    execution=item['execution_status']
    persistence=item['persistence_status']
    if outcome=='committed':
        assert execution=='accepted' and persistence=='confirmed' and item['scope']=='process_restart_readback'
    elif outcome=='accepted':
        assert execution=='accepted' and persistence=='pending' and item['scope']=='none'
    elif outcome=='rejected':
        assert item['operation']=='submit' and execution=='rejected' and persistence=='not_applicable'
    else:
        assert outcome=='unknown' and execution in ('accepted','unknown') and persistence=='unknown'
    if item['operation']=='query' and item['request_status']=='rejected':
        assert outcome=='unknown' and execution=='unknown'
    if 'result_revision' in item:
        revision=item['result_revision']
        assert (revision is not None)==(execution=='accepted')
        if revision is not None:assert type(revision) is int and revision>=0
        if item['observed_revision'] is not None:assert type(item['observed_revision']) is int and item['observed_revision']>=0
        assert item['write_gate']=='blocked'  # These examples describe recovery, not production authorization.


def main():
    repo=Path(__file__).resolve().parents[1]
    model=load(repo/'review/command-result-v0-draft.json')
    assert model['status']=='draft_response_codec_and_isolated_adapter_implemented'
    assert set(model['binding_fields'])=={'installation_id','obs_context_id','obs_source_uuid','filter_instance_id'}
    mappings=model['prototype_mappings']
    assert len(mappings)==10 and len({m['event'] for m in mappings})==10
    for item in mappings+model['example_cases']:check(item)
    assert len(model['example_cases'])==7
    assert any(e['result_revision']==3 and e['observed_revision']==4 for e in model['example_cases'])
    rows=list(csv.DictReader((repo/'review/p4-command-result-acceptance.csv').open(encoding='utf-8',newline='')))
    assert len(rows)==18 and len({r['id'] for r in rows})==18 and {r['status'] for r in rows}=={'planned'}
    observed=set()
    for version in ('30','33'):
        directories=list(ROOT.glob(f'restore-reconcile-{version}-full2-*'))+list(ROOT.glob(f'persistence-{version}-full2-*'))
        directories.extend(ROOT/f'persistence-{version}-{label}-success' for label in ('fullMismatchinstallation','fullMismatchfilter'))
        for directory in directories:
            if not directory.is_dir():continue
            for path in directory.glob('*.tsv'):
                for line in path.read_text(encoding='utf-8-sig').splitlines():
                    fields=line.split('\t')
                    if len(fields)>=3:observed.add(fields[2])
    assert {m['event'] for m in mappings}<=observed
    print('command_result_draft: binding_fields=4, mapped_labels=10/10, example_cases=7/7, cross_field_rules=passed')
    print('acceptance_plan: cases=18, runtime_passed=0, all_planned=True')
    print('evidence_label_coverage=verified; formal_request_endpoint_and_full_acceptance=not_implemented')


if __name__=='__main__':main()
