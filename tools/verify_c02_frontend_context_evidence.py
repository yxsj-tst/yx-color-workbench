"""Independent offline checks of real frontend events, lifecycle and saved identity."""
import argparse,csv,json
from pathlib import Path
from collections import Counter
from run_context_gate_probe import ROOT,digest,load
REPO=Path(__file__).resolve().parents[1]
def decode(path):
 text=path.read_text(encoding='utf-8-sig');rows=[];decoder=json.JSONDecoder()
 while text.strip():
  text=text.lstrip();r,n=decoder.raw_decode(text);rows.append(r);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 table=REPO/'review/c02-frontend-context-acceptance-v0-lab.csv';expected={r['check']:int(r['expected_occurrences']) for r in csv.DictReader(table.open(encoding='utf-8'))}
 for v in ('30','33'):
  root=ROOT/f'c02-frontend-context-{v}-{a.run}';r=load(root/'result.json');assert r['table_sha256']==digest(table)
  host=ROOT if v=='30' else ROOT/'obs-33.0.3'
  assert r['exit_code']==0 and r['checks']==18 and r['actual_updates']==2
  assert r['dll_sha256']==digest(ROOT/'c02-frontend-context.dll')
  assert r['obs_dll_sha256']==digest(host/'bin/64bit/obs.dll') and r['frontend_dll_sha256']==digest(host/'bin/64bit/obs-frontend-api.dll')
  for f,h in r['files'].items():assert digest(root/f)==h,f
  for f,h in r['source_files'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['protected_existing'].items():assert digest(Path(f))==h,f
  rows=decode(root/'events.json');assert rows[0]['kind']=='module_load' and rows[-1]['kind']=='module_unload'
  assert rows[0]['detail'].startswith('30.0.0' if v=='30' else '33.0.3')
  deployed=host/('obs-plugins/64bit/c02-frontend-context.dll' if v=='30' else 'plugins/c02-frontend-context/c02-frontend-context.dll')
  assert Path(next(x['detail'] for x in rows if x['kind']=='loaded_binary')).resolve()==deployed.resolve()
  assert digest(deployed)==r['dll_sha256'] and {x['pid'] for x in rows}=={r['pid']} and len({x['thread'] for x in rows})==1
  assert Counter(x['detail'] for x in rows if x['kind']=='check_pass')==expected and not any(x['kind']=='check_FAIL' for x in rows)
  updates=0;generation=0;preloads=[];event_attempts=[]
  for x in rows:
   assert x['updates']>=updates and x['generation']>=generation
   if x['updates']>updates:
    assert x['updates']==updates+1 and x['kind']=='check_pass' and x['detail'] in ('exact_binding_actual_update','explicit_fixture_rebind_can_update')
    assert x['ready'];updates=x['updates']
   if x['kind']=='invalidate':assert not x['ready'] and not x['context'] and x['generation']>generation
   generation=x['generation']
   if x['kind']=='preload':preloads.append(x)
   if x['kind']=='event_attempt':assert not x['ready'] and x['detail']=='context_unavailable' and x['updates']==1;event_attempts.append(x)
  assert len(preloads)==3 and len(event_attempts)==4 and updates==2
  assert preloads[0]['context']==preloads[2]['context'] and not preloads[1]['context'] and preloads[2]['generation']>preloads[0]['generation']
  assert any(x['kind']=='attempt' and x['detail']=='stale_generation' and x['updates']==1 for x in rows)
  assert any(x['kind']=='inventory_count' and x['detail']=='2' for x in rows)
  assert any(x['kind']=='attempt' and x['detail']=='context_inventory_conflict' and x['updates']==1 for x in rows)
  before,after=load(root/'initial-a.json'),load(root/'final-a.json');initial=next(x for x in before['sources'] if x['id']=='scene');final=next(x for x in after['sources'] if x['id']=='scene')
  assert before['modules']['yx_c02_context']==after['modules']['yx_c02_context'] and before['modules']['yx_c02_context']['opaque_fixture']=={'preserve':[{'label':'original','number':17}]}
  assert initial['uuid']==final['uuid'] and initial['filters'][0]['uuid']==final['filters'][0]['uuid']
  assert initial['filters'][0]['settings']['lab_value']==initial['filters'][0]['settings']['lab_revision']==0
  assert final['filters'][0]['settings']==dict(p4_filter_instance_id=initial['filters'][0]['settings']['p4_filter_instance_id'],lab_value=33,lab_revision=2)
  unknown=load(root/'final-b.json');assert 'yx_c02_context' not in unknown['modules']
  assert any(x['kind']=='save_observer' and x['phase']==3 and x['detail']=='metadata_absent_not_repaired' for x in rows)
  assert r['existing_collections_unchanged']
  print(f'c02_frontend_evidence: obs={v}, checks=18/18, actual_updates=2, lifecycle_rejections=4, real_preloads=3, metadata_preserved=True, unknown_not_repaired=True, stale_return_rejected=True, normal_exit=True')
 print('scope=C02_S2b_real_frontend_context_to_native_scratch_guard; shared_GPU_executor_session_auth_inflight_races_and_P4_completion=unverified')
if __name__=='__main__':main()
