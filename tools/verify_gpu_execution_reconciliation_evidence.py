"""Offline audit of GPU execution-fault evidence; never queries or writes OBS."""
import argparse
import json
from pathlib import Path
import command_request_codec as codec
from command_result_codec import validate
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 path=REPO/'tests/reference/gpu-execution-reconciliation-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-execution-reconcile-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-execution-reconcile-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect'),('input_shader_sha256',REPO/'tools/gpu_filter_identity.effect'),('obs_dll_sha256',host/'bin/64bit/obs.dll')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert [(r['format'],r['case']) for r in result['results']]==[(f,c) for f in profile['formats'] for c in profile['cases']]
  queries=unknown=exits=applied=not_executed=0;maximum=0
  for row in result['results']:
   fmt=row['format'];case=row['case'];target=folder/(fmt['id']+'-'+case['id'])
   for name,h in row['files'].items():assert sha(target/name)==h,name
   baseline=load(target/'out-hello.json');assert baseline==row['baseline'] and baseline['pid']==row['pid'] and baseline['receipt'] is None
   message=codec.validate(row['message']);digest=codec.semantic_hash(message);assert message['requested_binding']==baseline['binding']
   validate(row['admission_response']);assert row['admission_response']['outcome']=='accepted' and row['admission_response']['persistence_status']=='pending'
   server=row['server_after'];assert server['revision']==server['mutation_count']==1 and server['state']=={'a':50,'b':0}
   ticket=load(target/'out-request-1.json');assert ticket['attempt_apply'] and ticket['semantic_hash']==digest and ticket['request']==message
   oracle=load(target/'out-fault-ready.json');assert oracle==row['oracle'] and oracle['oracle_only'] and oracle['ready']
   calls=0 if case['fault'] in (1,6,7) else 1;gain=1 if calls==0 else .5
   assert oracle['update_calls']==oracle['revision']==calls and oracle['gain']==gain
   crash=case['fault'] in (5,6);assert row['returncode']==(77 if crash else 0);exits+=int(crash)
   if not crash:
    final=json.loads(next(l for l in (target/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
    assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3');assert final['destroyed_all'] and final['update_calls']==calls
   if case['fault'] in (0,1,4):assert row['initial_ack']==(target/'out-response-1.json').read_text()
   else:assert row['initial_ack'] is None and not (target/'out-response-1.json').exists()
   if case['fault']==4:
    try:json.loads(row['initial_ack'])
    except ValueError:pass
    else:raise AssertionError('ack corruption missing')
   assert len(row['reports'])==1+case['queries'] and len(row['queries'])==case['queries']
   first_expected='observed_applied' if case['fault']==0 else 'not_executed' if case['fault']==1 else 'unknown'
   assert row['reports'][0]['execution']==first_expected
   for report in row['reports']:
    assert report['write_gate']=='blocked' and report['may_replay'] is False and report['persistence']=='unverified'
   raw=(target/'a.bin').read_bytes();assert raw==(target/'b.bin').read_bytes();previous_pixels=None;clocks=(baseline['frame_time'],baseline['input_ticks'],baseline['filter_ticks'])
   for index in range(2+case['queries']):
    actual=(target/f'out-{index}-first.bin').read_bytes();assert actual==(target/f'out-{index}-repeat.bin').read_bytes()
    assert len(actual)==fmt['width']*fmt['height']*(8 if fmt['format']=='rgba16f' else 4)
    rgb,alpha=pixel_errors(raw,actual,fmt,dict(gains=[1 if index==0 else gain],enabled=True))
    assert rgb<=fmt['max_rgb'] and alpha==0;assert rgb==row['pixels'][index]['rgb'] and alpha==row['pixels'][index]['alpha'];maximum=max(maximum,rgb)
    if index>=2:assert actual==previous_pixels
    previous_pixels=actual
   for offset,q in enumerate(row['queries'],2):
    queries+=1;native=load(target/f'out-response-{offset}.json');assert native==q['native'] and q['index']==offset
    t=load(target/f'out-request-{offset}.json');assert t['attempt_apply'] is False and t['trusted_can_write'] is False and t['request']==q['message']
    assert codec.validate(q['message'])['operation']=='query';validate(q['admission_response'])
    assert native['applied'] is False and native['update_calls']==native['revision']==calls
    assert native['binding']==message['requested_binding'] and native['pid']==row['pid']
    current=(native['frame_time'],native['input_ticks'],native['filter_ticks']);assert all(x>y for x,y in zip(current,clocks));clocks=current
    state=native['settings'][0];assert state['updates']==1+calls and state['gain']==state['settings_gain']==gain
    wrong_hash=case.get('bad_first_query') and offset==2
    receipt=native['receipt']
    if case['fault']==3 or wrong_hash:
     assert receipt is None;expected='unknown'
    else:
     assert receipt['command_id']==message['command_id'] and receipt['request_hash']==digest and receipt['revision']==calls and receipt['gain']==gain and receipt['update_calls']==calls
     expected='observed_applied' if calls else 'not_executed';assert receipt['execution']==expected
    assert q['report']==row['reports'][offset-1] and q['report']['execution']==expected
   assert row['reports'][-1]['execution']==case['final']
   unknown+=int(case['final']=='unknown');applied+=int(case['final']=='observed_applied');not_executed+=int(case['final']=='not_executed')
  assert (queries,unknown,exits,applied,not_executed)==(28,6,4,8,4)
  print(f'gpu_reconcile_evidence: obs={version}, cases=18/18, readonly_queries=28, query_pixel_difference=0, replay=0, observed_applied=8, not_executed=4, unknown=6, helper_self_exits=4, cpu_rgb_error={maximum}, alpha_error=0, write_gate=blocked')
 print('scope=volatile_command_receipt_live_query; durable_commit_reconnect_after_executor_exit_and_production_auth=unverified')
if __name__=='__main__':main()
