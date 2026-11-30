"""Offline proof of kernel-peer session ownership and actual unchanged GPU pixels."""
import argparse,csv,json,struct,uuid
from pathlib import Path
from verify_gpu_settings_chain_evidence import pixel_errors
from run_context_gate_probe import ROOT,digest,load
REPO=Path(__file__).resolve().parents[1]
def decode(path):
 text=path.read_text(encoding='utf-8-sig');decoder=json.JSONDecoder();rows=[]
 while text.strip():
  text=text.lstrip();r,n=decoder.raw_decode(text);rows.append(r);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 table=REPO/'review/c02-native-session-acceptance-v0-lab.csv';cases=list(csv.DictReader(table.open(encoding='utf-8')))
 profile_path=REPO/'review/c02-native-session-gpu-pixels-v0-lab.json';profile=load(profile_path)
 for v in ('30','33'):
  root=ROOT/f'c02-native-session-gpu-{v}-{a.run}';r=load(root/'result.json');host=ROOT if v=='30' else ROOT/'obs-33.0.3'
  assert r['exit_code']==0 and r['actual_updates']==1 and r['checks']==9 and r['table_sha256']==digest(table) and r['pixel_profile_sha256']==digest(profile_path)
  assert r['dll_sha256']==digest(ROOT/'c02-native-session-gpu.dll') and r['obs_dll_sha256']==digest(host/'bin/64bit/obs.dll') and r['frontend_dll_sha256']==digest(host/'bin/64bit/obs-frontend-api.dll')
  for f,h in r['files'].items():assert digest(root/f)==h,f
  for f,h in r['source_files'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['effects'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['protected_existing'].items():assert digest(Path(f))==h,f
  rows=decode(root/'events.json');gpu=[x for x in rows if x['kind']=='gpu_capture'];ui=[x for x in rows if x['kind']!='gpu_capture']
  assert ui[-1]['kind']=='module_unload' and len({x['thread'] for x in ui})==1 and {x['pid'] for x in rows}=={r['pid']}
  assert not any(x['kind']=='check_FAIL' for x in rows) and sum(x['kind']=='check_pass' for x in rows)==9
  assert next(x['detail'] for x in rows if x['kind']=='module_load').startswith('30.0.0' if v=='30' else '33.0.3')
  deployed=host/('obs-plugins/64bit/c02-native-session-gpu.dll' if v=='30' else 'plugins/c02-native-session-gpu/c02-native-session-gpu.dll')
  assert Path(next(x['detail'] for x in rows if x['kind']=='loaded_binary')).resolve()==deployed.resolve() and digest(deployed)==r['dll_sha256']
  policy=load(root/'policy.json');expected=policy['expected_peer'];assert policy['grant_connection_ordinal']==2
  verified=[json.loads(x['detail']) for x in rows if x['kind']=='peer_verified'];rejected=[json.loads(x['detail']) for x in rows if x['kind']=='peer_rejected'];assert len(verified)==3 and len(rejected)==1
  for actual in verified:
   assert actual.keys()==expected.keys()
   assert all(actual[k]==expected[k] for k in actual if k!='image_path') and actual['image_path'].casefold()==expected['image_path']
  assert rejected[0]['pid']!=expected['pid'] and rejected[0]['user_sid']==expected['user_sid'] and rejected[0]['logon_sid']==expected['logon_sid']
  assert load(root/'intruder.json')['hello']['reason']=='peer_mismatch'
  transcript=load(root/'transcript.json');hellos=[x['value'] for x in transcript if 'kind' in x];assert len(hellos)==3
  ids=[h['connection_session_id'] for h in hellos];assert len(set(ids))==3
  for identity in ids+[hellos[0]['server_incarnation']]:uuid.UUID(identity)
  assert all(h['server_incarnation']==hellos[0]['server_incarnation'] for h in hellos) and [h['write_permit'] for h in hellos]==[False,True,False]
  security=transcript[0]['security'];assert security==dict(protected=True,entries=[dict(type=0,mask=0x120183,sid=expected['logon_sid'])])
  server=load(root/'server.json');assert server['pid']==r['pid'] and server['image_path']==str(host/'bin/64bit/obs64.exe').casefold()
  frames=[x for x in transcript if 'case' in x];assert [x['case'] for x in frames]==[x['scenario'] for x in cases]
  native=[x for x in ui if x['kind']=='session_request'];assert len(native)==8
  for i,(frame,case,event) in enumerate(zip(frames,cases,native),1):
   raw=bytes.fromhex(frame['raw']);assert len(raw)==77;magic,op,flags,sid,gen,rev,value=struct.unpack('<8sII37sQqq',raw);sid=sid.rstrip(b'\0').decode();reply=frame['reply']
   assert reply['reason']==case['expected'] and reply['request_index']==i and reply['updates']==int(i>=4) and reply['capture_ok'] and not reply['write_permit']
   assert event['detail']==f'{i};{case["expected"]}' and event['updates']==int(i>=4)
   assert sid==ids[0 if i<=3 else 1 if i<=6 else 2]
   assert reply['connection_session_id']==ids[0 if i<=3 else 1 if i<=5 else 2]
   if i==2:assert flags==1
   else:assert flags==0
   if i==3:assert magic==b'BADMAGIC'
   else:assert magic==b'YXCS3A01'
   assert op==(2 if i==8 else 1) and gen==hellos[0]['binding_generation']
  assert len(gpu)==9;raw=(root/'input.bin').read_bytes();previous_time=0;maximum=0;unchanged=0
  assert raw==bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255))
  for capture,step in zip(gpu,profile['captures']):
   label=step['label'];assert capture['label']==label and capture['ok'] and capture['updates']==step['updates'] and capture['revision']==step['revision'] and capture['gain_code']==int(100*step['gain'])
   assert capture['frame_time']>previous_time and capture['input_frame_time']==capture['frame_time'] and capture['video_thread']!=capture['ui_thread'] and capture['ui_thread']==ui[0]['thread']
   assert capture['filter_calls']==capture['filter_ends'] and capture['filter_calls']>0 and capture['callbacks']>0
   actual=(root/(label+'-first.bin')).read_bytes();assert actual==(root/(label+'-repeat.bin')).read_bytes();rgb,alpha=pixel_errors(raw,actual,profile,dict(gains=[step['gain']],enabled=True));assert rgb<=1 and alpha==0;maximum=max(maximum,rgb)
   if step['unchanged_from']:assert actual==(root/(step['unchanged_from']+'-first.bin')).read_bytes();unchanged+=1
   previous_time=capture['frame_time']
  assert unchanged==7 and (root/'request-4-first.bin').read_bytes()!=(root/'session-baseline-first.bin').read_bytes()
  initial,final=load(root/'initial-a.json'),load(root/'final-a.json');s=next(x for x in initial['sources'] if x['id']=='scene');f=next(x for x in final['sources'] if x['id']=='scene');assert s['uuid']==f['uuid'] and initial['modules']['yx_c02_context']==final['modules']['yx_c02_context']
  assert f['filters'][0]['settings']==dict(p4_filter_instance_id=s['filters'][0]['settings']['p4_filter_instance_id'],lab_value=11,lab_revision=1)
  assert next(x['detail'] for x in rows if x['kind']=='gpu_live_filters')=='0'
  print(f'native_session_evidence: obs={v}, frames=8/8, kernel_verified_sessions=3, same_user_foreign_process_rejected=1, actual_updates=1, pixels=9/9, unchanged_pairs=7/7, reconnect_blocked=True, cpu_rgb_error={maximum}, alpha_error=0')
 print('scope=trusted_launcher_pinned_native_local_session_to_GPU; product_roles_formal_JSON_receipts_real_input_inflight_races_and_P4_completion=unverified')
if __name__=='__main__':main()
