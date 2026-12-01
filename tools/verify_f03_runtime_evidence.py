"""Independent runtime event, wire, retained-state and pixel proof for F03."""
import argparse,json,struct,re
from pathlib import Path
import command_request_codec as request
import command_result_codec as formal
import f03_runtime_response_codec as native
from run_context_gate_probe import ROOT,digest,load
from verify_gpu_settings_chain_evidence import pixel_errors
REPO=Path(__file__).resolve().parents[1]
def events(path):
 text=path.read_text(encoding='utf-8-sig');decoder=json.JSONDecoder();rows=[]
 while text.strip():
  text=text.lstrip();r,n=decoder.raw_decode(text);rows.append(r);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 for version in ('30','33'):
  root=ROOT/f'f03-runtime-cases-{version}-{a.run}';manifest=load(root/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3';assert manifest['actual_updates']==2
  for n,h in manifest['files'].items():assert digest(root/n)==h,n
  for n,h in manifest['sources'].items():assert digest(REPO/'tools'/n)==h,n
  for n,h in manifest['effects'].items():assert digest(REPO/'tools'/n)==h,n
  for n,h in manifest['protected_existing'].items():assert digest(Path(n))==h,n
  assert digest(ROOT/'f03-runtime-gpu.dll')==manifest['dll_sha256'] and digest(host/'bin/64bit/obs.dll')==manifest['obs_dll_sha256'] and digest(host/'bin/64bit/obs-frontend-api.dll')==manifest['frontend_dll_sha256']
  phases=manifest['phases'];assert [x['name'] for x in phases]==['normal','target','input','read_failure'] and len({x['pid'] for x in phases})==4
  original=load(root/'original-request.json');binding=original['requested_binding'];fingerprint=request.semantic_hash(original);pixels=(root/'input.bin').read_bytes();captures=0;maximum=0
  for phase in phases:
   name=phase['name'];target=root/name;rows=events(target/'events.json');transcript=load(target/'transcript.json');hellos=load(target/'hellos.json');details=load(target/'details.json');policy=load(target/'policy.json');final=load(target/'final.json');expected_updates=1 if name in ('normal','read_failure') else 0
   assert phase['exit_code']==0 and phase['updates']==expected_updates and rows[-1]['kind']=='module_unload' and not any(x['kind']=='check_FAIL' for x in rows)
   assert {x['pid'] for x in rows}=={phase['pid']} and len({x['thread'] for x in rows if x['kind']!='gpu_capture'})==1
   assert [h['write_permit'] for h in hellos]==[False,True,False,False]
   assert all(h['version']==3 and h['schema']==native.SCHEMA for h in hellos)
   assert sum(x['kind']=='peer_verified' for x in rows)==4 and len(transcript)==(7 if name=='read_failure' else 5)
   peers=[json.loads(x['detail']) for x in rows if x['kind']=='peer_verified']
   for peer in peers:assert all(peer[k]==policy['expected_peer'][k] for k in peer if k!='image_path') and peer['image_path'].casefold()==policy['expected_peer']['image_path']
   binary=Path(next(x['detail'] for x in rows if x['kind']=='loaded_binary'));deployed=host/('obs-plugins/64bit/f03-runtime-gpu.dll' if version=='30' else 'plugins/f03-runtime-gpu/f03-runtime-gpu.dll');assert binary.name==deployed.name and digest(binary)==manifest['dll_sha256'] and digest(deployed)==manifest['dll_sha256']
   assert next(x['detail'] for x in rows if x['kind']=='module_load').startswith('30.0.0' if version=='30' else '33.0.3')
   enqueues=[i for i,x in enumerate(rows) if x['kind']=='owner_enqueue'];dequeues=[i for i,x in enumerate(rows) if x['kind']=='owner_dequeue'];replies=[i for i,x in enumerate(rows) if x['kind']=='session_request'];mutations=[i for i,x in enumerate(rows) if x['kind']=='first_authoritative_mutation']
   assert len(enqueues)==len(dequeues)==len(replies)==len(transcript) and len(mutations)==expected_updates
   for j,item in enumerate(transcript):
    assert enqueues[j]<dequeues[j]<replies[j] and (j==len(transcript)-1 or replies[j]<enqueues[j+1])
    packet=bytes.fromhex(item['raw']);magic,sid,gen,length=struct.unpack('<8s37sQI',packet[:57]);m=request.decode(packet[57:]);r=native.validate(bytes.fromhex(item['raw_response']),binding=binding,input_hash=original['input_semantics_hash']);out=formal.validate(item['normalized']);assert r==item['reply'] and magic==b'YXCS3B01' and length==len(packet)-57 and r['request_id']==m['request_id'] and r['command_id']==m['command_id'] and r['request_index']==j+1
    assert r['request_binding_generation']==gen and r['binding_generation']>=gen and r['connection_session_id'].encode()==sid.rstrip(b'\0') and out['write_gate']=='blocked'
    assert rows[replies[j]]['detail']==str(j+1)+';'+r['reason']
    if r['kind']=='query_rejected':
     assert set(r)==native.REJECTED and r['reason']=='not_found' and not r['observation_available'] and out['outcome']=='unknown' and out['request_status']=='rejected' and out['result'] is None and out['observed'] is None
    else:
     assert r['updates']==(1 if expected_updates else 0) and not r['write_permit']
     if r['reason'] in ('executed','known_receipt'):assert out['outcome']=='accepted' and out['result']['revision']==1 and r['receipt']['request_hash']==fingerprint
     else:assert out['outcome']=='rejected' and out['execution_status']=='rejected' and out['result'] is None and 'receipt' not in r
     if not r['observation_available']:assert not (set(r)&native.OBS) and out['observed'] is None
     else:assert out['observed']['revision']==expected_updates and r['observed_value']==(11 if expected_updates else 0)
   if expected_updates:assert dequeues[0]<mutations[0]<replies[0]
   graph_scene=next(x for x in final['sources'] if x['uuid']==binding['obs_source_uuid']);f=next(x for x in graph_scene['filters'] if x['id']=='c02-gpu-filter');assert f['settings']==dict(p4_filter_instance_id=binding['filter_instance_id'],lab_value=11 if expected_updates else 0,lab_revision=expected_updates)
   assert graph_scene['settings']['items'][0]['source_uuid']==policy['input_source_uuid']
   other=next(x for x in final['sources'] if x['uuid']==policy['other_scene_uuid']);assert not other.get('filters') and not other['settings']['items']
   if name in ('target','input'):
    queued=request.decode((target/'queued-1').read_bytes());sent=request.decode(bytes.fromhex(transcript[0]['raw'])[57:]);assert queued==sent and request.semantic_hash(queued)==fingerprint
    assert not mutations and transcript[0]['normalized']['result'] is None
    if name=='target':
     changed=next(i for i,x in enumerate(rows) if x['kind']=='actual_target_transition');assert enqueues[0]<changed<dequeues[0] and rows[changed]['updates']==0
     bad=transcript[0];assert bad['reply']['reason']=='target_changed' and not bad['reply']['observation_available'] and bad['normalized']['observed'] is None
     assert any(x['kind']=='runtime_revoke' and x['detail'].startswith('target_changed;') for x in rows)
    else:
     changes=[i for i,x in enumerate(rows) if x['kind']=='actual_input_transition'];assert len(changes)==2 and enqueues[0]<changes[0]<changes[1]<dequeues[0] and details['aba_before_dequeue']
     initial=rows[enqueues[0]]['detail'];changed=rows[changes[0]]['detail'];restored=rows[changes[1]]['detail'];assert initial==restored and initial!=changed and initial.split('|')[0]==changed.split('|')[0] and initial.split('|')[2:]==changed.split('|')[2:]
     assert any(x['kind']=='runtime_revoke' and 'input_events=4' in x['detail'] for x in rows[:dequeues[0]]) and transcript[0]['reply']['reason']=='write_revoked' and transcript[0]['reply']['binding_generation']>transcript[0]['reply']['request_binding_generation']
   if name=='read_failure':
    assert details['exclusive_lock']==dict(probe_invalid=True,error=32)
    first=transcript[1];failed=transcript[2];recovered=transcript[3]
    assert first['normalized']['observed'] is not None and failed['normalized']['observed'] is None and recovered['normalized']['observed'] is not None
    assert first['normalized']['result']==failed['normalized']['result']==recovered['normalized']['result'] and failed['normalized']['outcome']=='accepted' and failed['normalized']['persistence_status']=='pending'
    assert any(x['kind']=='provenance_read_failed' and 'registry=null' in x['detail'] for x in rows[replies[1]:replies[2]])
    assert any(x['kind']=='runtime_revoke' and x['detail'].startswith('provenance_unavailable;') for x in rows)
    assert all(not x['reply'].get('write_permit',False) for x in transcript[2:])
   gpu=[x for x in rows if x['kind']=='gpu_capture'];assert len(gpu)==dict(normal=6,target=5,input=6,read_failure=8)[name];previous=0
   for frame in gpu:
    rev=0 if frame['label']=='session-baseline' else expected_updates;gain=.5 if rev else 1.0
    assert frame['ok'] and frame['revision']==rev and frame['updates']==rev and frame['callbacks']==1+rev and frame['gain_code']==int(gain*100) and frame['frame_time']>previous and frame['input_frame_time']==frame['frame_time'] and frame['video_thread']!=frame['ui_thread'] and frame['filter_calls']==frame['filter_ends'] and frame['filter_calls']>0
    actual=(target/(frame['label']+'-first.bin')).read_bytes();assert actual==(target/(frame['label']+'-repeat.bin')).read_bytes();error,alpha=pixel_errors(pixels,actual,dict(format='rgba8',filters=1,source_srgb=True,filter_srgb=True),dict(gains=[gain],enabled=True));assert error<=1 and alpha==0;maximum=max(maximum,error);previous=frame['frame_time'];captures+=1
  assert captures==25
  print(f'f03_evidence: obs={version}, normal_exits=4/4, queued_target_change_rejected=True, input_ABA_rejected=True, real_provenance_read_failure_null=True, known_result_preserved=True, recovery_and_reconnect_regrant=0, actual_updates=2, pixel_captures=25/25, cpu_rgb_error={maximum}, alpha_error=0')
 print('scope=single_UI_owner_controlled_SDR_input_identity_epoch_and_real_binding_provenance_read_failure; camera_hotplug_general_external_writers_preview_performance_and_P4_signoff=unverified')
if __name__=='__main__':main()
