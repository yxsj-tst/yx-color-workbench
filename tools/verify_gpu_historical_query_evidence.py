"""Independent offline audit of CR07 historical-vs-current GPU evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import command_request_codec as codec
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def encoded(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def hashed(v):return hashlib.sha256(encoded(v)).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 path=REPO/'tests/reference/gpu-historical-query-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-history-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-historical-query-probe.exe'),('original_executable_sha256',ROOT/'gpu-command-save-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert [(r['format'],r['case']) for r in result['results']]==[(f,c) for f in profile['formats'] for c in profile['cases']]
  good=unknown=queries=0;maximum=0
  for row in result['results']:
   fmt=row['format'];case=row['case'];root=folder/(fmt['id']+'-'+case['id']);old=root/'historical';new=root/'current';phases=row['phases'];context=row['context']
   for name,h in row['files'].items():assert sha(root/name)==h,name
   assert len({v['pid'] for v in phases.values()})==5
   A=codec.validate(phases['A']['message']);B=codec.validate(phases['B']['message']);query=codec.validate(row['query'])
   assert A['command_id']=='command-A' and B['command_id']=='command-B' and A['expected_revision']==0 and B['expected_revision']==1
   assert A['payload']=={'a':50,'b':0} and B['payload']=={'a':case['new_value'],'b':0}
   assert A['requested_binding']==B['requested_binding']==query['requested_binding'] and A['input_semantics_hash']==B['input_semantics_hash']==hashed(context)
   assert context['obs_dll_sha256']==sha(host/'bin/64bit/obs.dll') and context['input_sha256']==sha(old/'a.bin')==sha(new/'a.bin')
   graphA=load(old/'saved.json');graphB=load(new/'saved.json');assert graphA['uuid']==graphB['uuid']==A['requested_binding']['obs_source_uuid']
   assert graphA['filters'][0]['uuid']==graphB['filters'][0]['uuid']==A['requested_binding']['filter_instance_id']
   assert graphA['filters'][0]['settings']['lab_command']==dict(request=A,request_hash=codec.semantic_hash(A),result_revision=1)
   assert graphB['filters'][0]['settings']['lab_command']==dict(request=B,request_hash=codec.semantic_hash(B),result_revision=2)
   archive_path=root/'history-before-fault.json' if case['id']=='invalid_history_index' else old/'history.json';index=load(archive_path);assert sha(archive_path)==row['archive_pin']
   completion_path=root/'completion-before-fault.json' if case['id']=='invalid_history_completion' else old/'completion.json';completion=load(completion_path);assert index['completion_sha256']==sha(completion_path)
   assert index['archived_observation']==phases['A_reader']['observation'] and index['archived_reader_pid']==phases['A_reader']['pid'] and index['archived_reader_returncode']==0
   old_result=dict(revision=1,state_hash=hashed(dict(schema='gpu-lab-command-state-v0',revision=1,gain=.5,render_context=context)))
   new_result=dict(revision=2,state_hash=hashed(dict(schema='gpu-lab-command-state-v0',revision=2,gain=case['new_value']/100,render_context=context)))
   assert completion['command_id']==A['command_id'] and completion['request_hash']==codec.semantic_hash(A) and completion['binding']==A['requested_binding'] and completion['result']==old_result==index['result']==row['confirmed']['result']
   assert completion['evidence_hashes']==dict(graph=sha(old/'saved.json'),input=sha(old/'a.bin'),saved_pixels=sha(old/'save-1-first.bin'),reloaded_pixels=sha(old/'read1-0-first.bin'))
   raw=(old/'a.bin').read_bytes()
   for name,base,prefix,expected_gain,expected_revision,writes in [('A',old,'save',.5,1,1),('A_reader',old,'read1',.5,1,0),('B',new,'save',case['new_value']/100,2,1),('current1',new,'current1',case['new_value']/100,2,0),('current2',new,'current2',case['new_value']/100,2,0)]:
    info=phases[name];assert info['returncode']==0
    final=json.loads(next(l for l in (base/f'{prefix}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert final==info['final'] and final['destroyed_all'] and final['update_calls']==writes and final['source_creations']==final['filter_creations']==1
    assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
    observed=load(base/(f'{prefix}-response-1.json' if writes else f'{prefix}-hello.json'));assert observed==info['observation'] and observed['pid']==info['pid'] and observed['binding']==A['requested_binding'] and observed['revision']==expected_revision
    state=observed['settings'][0];assert state['gain']==state['settings_gain']==expected_gain and state['updates']==(2 if writes else 1)
    pixels=(base/f'{prefix}-{1 if writes else 0}-first.bin').read_bytes();assert pixels==(base/f'{prefix}-{1 if writes else 0}-repeat.bin').read_bytes()
    rgb,alpha=pixel_errors(raw,pixels,fmt,dict(gains=[expected_gain],enabled=True));assert rgb<=fmt['max_rgb'] and alpha==0;maximum=max(maximum,rgb)
    if name.startswith('current'):assert pixels==(new/'save-1-first.bin').read_bytes()
   for report,guard,reader in zip(row['reports'],row['guards'],['current1','current2']):
    queries+=1;assert guard['before']==guard['after'];assert report['write_gate']=='blocked' and report['may_replay'] is False
    if case['history_valid'] and case['query_valid']:
     assert report['status']=='historical_save_confirmed_process_restart' and report['result']==old_result and report['persistence_scope']=='process_restart_readback';good+=1
    else:assert report['status']=='unknown' and report['result'] is None;unknown+=1
    if case['query_valid']:
     observed=report['observed'];assert observed['revision']==2 and observed['state_hash']==new_result['state_hash'] and observed['gain']==case['new_value']/100 and observed['reader_pid']==phases[reader]['pid']
    else:assert report['observed'] is None and query['expected_request_hash']!=codec.semantic_hash(A)
   if case['id']=='invalid_history_index':assert sha(old/'history.json')!=row['archive_pin']
   if case['id']=='invalid_history_completion':assert sha(old/'completion.json')!=index['completion_sha256']
   for name,h in row['old_before_edit'].items():
    if (case['id']=='invalid_history_index' and name=='history.json') or (case['id']=='invalid_history_completion' and name=='completion.json'):continue
    assert sha(old/name)==h
   assert not (new/'completion.json').exists()
   same=(old/'save-1-first.bin').read_bytes()==(new/'save-1-first.bin').read_bytes();assert same==row['same_pixels']==(case['new_value']==50)
   assert old_result['state_hash']!=new_result['state_hash']
  assert (good,unknown,queries)==(8,12,20)
  print(f'gpu_history_evidence: obs={version}, cases=10/10, workers=50, readonly_queries=20, historical_revision=1, current_revision=2, query_updates=0, rollback=0, cpu_rgb_error={maximum}, alpha_error=0, historical_result_and_current_separate=True')
 print('scope=CR07_single_historical_confirmation_plus_one_newer_edit; production_wire_identity_concurrency_and_retention=unverified')
if __name__=='__main__':main()
