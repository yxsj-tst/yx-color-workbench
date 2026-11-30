"""Offline audit of native-owned guard, persistent product ID and unchanged pixels."""
import argparse
import csv
import json
from pathlib import Path
import command_request_codec as request
from command_result_codec import ProtocolError,identifier,binding
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 table=REPO/'review/c02-first-native-guard-acceptance-v0-lab.csv';cases=list(csv.DictReader(table.open(encoding='utf-8')))
 for version in ('30','33'):
  folder=ROOT/f'c02-native-guard-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('table_sha256',table),('executable_sha256',ROOT/'c02-native-write-guard-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect'),('obs_dll_sha256',host/'bin/64bit/obs.dll')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert len(result['results'])==2;maximum=0;nonmutating=0
  for row in result['results']:
   fmt=row['format'];root=folder/fmt['id'];raw=(root/'a.bin').read_bytes();assert raw==(root/'b.bin').read_bytes()
   for name,h in row['files'].items():assert sha(root/name)==h,name
   h=load(root/'out-hello.json');assert h==row['hello'] and h['pid']==row['pid'] and row['returncode']==0
   identifier(h['lease_id']);binding(h['binding']);assert h['gate_before']==h['gate_after']=='blocked' and h['update_calls']==0
   initial=load(root/'out-initial-graph.json');final_graph=load(root/'out-final-graph.json');product_id=initial['filters'][0]['settings']['p4_filter_instance_id'];identifier(product_id)
   assert product_id==final_graph['filters'][0]['settings']['p4_filter_instance_id']==h['binding']['filter_instance_id'] and product_id!=h['obs_filter_uuid']==initial['filters'][0]['uuid']
   assert initial['uuid']==h['binding']['obs_source_uuid']==final_graph['uuid']
   metadata=json.loads(next(l for l in (root/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert metadata==row['final'] and metadata['runtime'].startswith('30.0.0' if version=='30' else '33.0.3') and metadata['update_calls']==1 and metadata['destroyed_all']
   assert [r['case'] for r in row['checks']]==cases;previous=(root/'out-0-first.bin').read_bytes();clocks=(h['frame_time'],h['input_ticks'],h['filter_ticks'])
   for index,c in enumerate(row['checks'],1):
    n=load(root/f'out-response-{index}.json');o=load(root/f'out-{index}-oracle.json');ticket=load(root/f'out-request-{index}.json');assert n==c['native'] and o==c['oracle']
    if index==3:
     try:request.decode(c['raw_request'])
     except ProtocolError:pass
     else:raise AssertionError('client authority accepted')
     assert not c['parse_accepted'] and not ticket['attempt_apply']
    else:request.decode(c['raw_request']);assert c['parse_accepted']
    assert ticket['trusted_can_write'] is True and ticket['write_gate']=='ready' # Deliberately ineffective legacy claims.
    assert n['applied']==(index==2) and n['update_calls']==n['revision']==(1 if index>=2 else 0) and n['gate_after']=='blocked'
    assert n['binding']==h['binding'] and n['obs_filter_uuid']==h['obs_filter_uuid']
    if index==1:assert n['reason']=='blocked' and n['gate_before']=='blocked'
    if index in (4,5):assert n['reason']=='binding' and n['gate_before']=='lab_armed'
    if index==6:assert n['reason']=='revision' and n['gate_before']=='lab_armed'
    if index==7:assert n['reason']=='lease' and n['lease_epoch']>ticket['lease_epoch']
    if index==8:assert n['reason']=='observation_unavailable' and n['settings'] is None and n['observation_available'] is False
    else:assert n['settings']==o['settings'] and n['observation_available'] is True
    if index==9:assert n['reason']=='input_or_compatibility'
    if index==10:assert request.decode(c['raw_request'])['operation']=='query' and not ticket['attempt_apply'] and n['gate_before']==n['gate_after']=='blocked'
    state=o['settings'][0];gain=.5 if index>=2 else 1;assert state['gain']==state['settings_gain']==gain and state['updates']==(2 if index>=2 else 1)
    actual=(root/f'out-{index}-first.bin').read_bytes();assert actual==(root/f'out-{index}-repeat.bin').read_bytes()
    if index!=2:assert actual==previous and c['unchanged'];nonmutating+=1
    rgb,alpha=pixel_errors(raw,actual,fmt,dict(gains=[gain],enabled=True));assert rgb<=fmt['max_rgb'] and alpha==0 and rgb==c['error']['rgb'];maximum=max(maximum,rgb)
    current=(n['frame_time'],n['input_ticks'],n['filter_ticks']);assert all(x>y for x,y in zip(current,clocks));clocks=current;previous=actual
  assert nonmutating==18
  print(f'c02_guard_evidence: obs={version}, cases=20/20, actual_updates=2, nonmutating=18, default_blocked=True, client_claims_cannot_arm=True, product_id_not_OBS_uuid=True, unavailable_observation_null=True, cpu_rgb_error={maximum}, alpha_error=0')
 print('scope=C02_S1_private_native_owner_guard; real_frontend_context_session_auth_CR12_CR16_and_C02_completion=unverified')
if __name__=='__main__':main()
