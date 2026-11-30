"""Real SDK filter-object identity gates in disposable OBS frontends."""
import argparse
import json
import os
import re
import shutil
import uuid
from run_context_gate_probe import ROOT,digest,load
from run_registration_recovery_probe import run_host,context
from full_identity_fixture import attach_filter

CASES=('allow','rename','bad_installation','bad_context','bad_source','bad_filter','copied_source',
       'missing_anchor','missing_request','rebuild','missing','duplicate_same','duplicate_distinct')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',choices=['30','33'],required=True)
    parser.add_argument('--run',required=True)
    args=parser.parse_args()
    assert re.fullmatch(r'[a-zA-Z0-9]+',args.run)
    host=ROOT if args.version=='30' else ROOT/'obs-33.0.3'
    scenes=host/'config/obs-studio/basic/scenes'
    deployed=(host/'obs-plugins/64bit/p4-context-probe.dll' if args.version=='30'
              else host/'plugins/p4-context-probe/p4-context-probe.dll')
    shutil.copy2(ROOT/'p4-context-probe.dll',deployed)
    results=[]
    for case in CASES:
        directory=ROOT/f'filter-binding-{args.version}-{args.run}-{case}'
        directory.mkdir(exist_ok=False)
        existing={p:digest(p) for p in scenes.glob('*.json')}
        fixture=load(ROOT/f'restore-{args.version}-r1/before.json')
        fixture['name']=f'P4-FilterBinding-{args.version}-{args.run}-{case}'
        fixture['modules']['yx_p4_context']['obs_context_id']=str(uuid.uuid4())
        anchor,request_path,expected=attach_filter(fixture,host,directory)
        original_request=dict(expected)
        key={'bad_installation':'installation_id','bad_context':'obs_context_id','bad_source':'obs_source_uuid',
             'bad_filter':'filter_instance_id','copied_source':'obs_source_uuid'}.get(case)
        if key:
            expected[key]=str(uuid.uuid4())
            request_path.write_text(json.dumps(expected),encoding='utf-8')
        active=scenes/f'P4FilterBinding{args.version}{args.run}{case}.json'
        assert not active.exists()
        active.write_text(json.dumps(fixture),encoding='utf-8')
        (directory/'before.json').write_text(json.dumps(fixture),encoding='utf-8')
        (directory/'original-identity.json').write_text(json.dumps(original_request),encoding='utf-8')
        protected={anchor:digest(anchor),request_path:digest(request_path)}
        snapshot=directory/'product-checkpoint.json'
        env={k:v for k,v in os.environ.items() if not k.startswith('YX_P4_')}
        env.update(YX_P4_ISOLATED='1',YX_P4_RECOVERY_SCENARIO='1',YX_P4_SCENES=str(scenes),
            YX_P4_FULL_IDENTITY='1',YX_P4_INSTALLATION_ANCHOR=str(anchor),YX_P4_IDENTITY_REQUEST=str(request_path),
            YX_P4_IDENTITY_SCENARIO=case,YX_P4_IDENTITY_SNAPSHOT=str(snapshot),
            YX_P4_EVENT_LOG=str(directory/'events.tsv'))
        if case=='missing_anchor':env['YX_P4_INSTALLATION_ANCHOR']=str(directory/'absent-anchor.json')
        if case=='missing_request':env['YX_P4_IDENTITY_REQUEST']=str(directory/'absent-request.json')
        assert run_host(host,fixture['name'],env)==0
        allowed=case in ('allow','rename')
        checks=12 if allowed else 11
        log=(directory/'events.tsv').read_text(encoding='utf-8-sig')
        assert f'\tidentity_summary\tpassed={checks} failed=0 applied={int(allowed)}\t' in log
        assert '\tgate_check_FAIL\t' not in log and '\tmodule_unload\t' in log
        after=load(active)
        scene=next(s for s in after['sources'] if s['id']=='scene')
        before_scene=next(s for s in fixture['sources'] if s['id']=='scene')
        filters=[f for f in scene.get('filters',[]) if f['id']=='p4-identity-filter']
        old_id=original_request['filter_instance_id']
        if allowed:
            assert len(filters)==1 and filters[0]['settings']['p4_filter_instance_id']==old_id
            state=filters[0]['settings']['yx_p4_product']
            assert (state['a'],state['b'],state['revision'])==(8,9,3)
            cp=load(snapshot)
            assert cp['installation_id']==original_request['installation_id'] and cp['filter_instance_id']==old_id
            assert cp['params']=={'a':33,'b':44} and cp['observed_revision']==2
            if case=='rename':assert filters[0]['name']=='P4 renamed filter'
        else:
            assert not snapshot.exists()
            if case=='missing':assert not filters
            elif case=='rebuild':assert len(filters)==1 and filters[0]['settings']['p4_filter_instance_id']!=old_id
            elif case.startswith('duplicate_'):
                assert len(filters)==2
                ids={f['settings']['p4_filter_instance_id'] for f in filters}
                assert len(ids)==(1 if case=='duplicate_same' else 2)
                assert all(f['settings']['yx_p4_product']==before_scene['filters'][0]['settings']['yx_p4_product'] for f in filters)
            else:
                assert len(filters)==1 and filters[0]['settings']==before_scene['filters'][0]['settings']
        expected_sources=json.loads(json.dumps(fixture['sources']))
        actual_sources=json.loads(json.dumps(after['sources']))
        next(s for s in expected_sources if s['id']=='scene').pop('filters')
        next(s for s in actual_sources if s['id']=='scene').pop('filters',None)
        assert expected_sources==actual_sources and context(after)==context(fixture)
        assert all(digest(p)==sha for p,sha in protected.items())
        assert all(digest(p)==sha for p,sha in existing.items())
        result=dict(case=case,checks=checks,allowed=allowed,updates=int(allowed),identity=original_request,
            resulting_filter_ids=[f['settings']['p4_filter_instance_id'] for f in filters],
            installation_anchor_sha256=digest(anchor),request_sha256=digest(request_path),
            dll_sha256=digest(deployed),trace_sha256=digest(directory/'events.tsv'))
        (directory/'result.json').write_text(json.dumps(result,indent=2))
        results.append(result)
        print(f'filter_binding: obs={args.version}, case={case}, checks={checks}/{checks}, updates={int(allowed)}, filters={len(filters)}',flush=True)
    summary=dict(version=args.version,cases=len(results),checks=sum(r['checks'] for r in results),results=results)
    (ROOT/f'filter-binding-{args.version}-{args.run}-summary.json').write_text(json.dumps(summary,indent=2))
    print(f'filter_binding_summary: obs={args.version}, cases={len(results)}, checks={summary["checks"]}',flush=True)


if __name__=='__main__':main()
