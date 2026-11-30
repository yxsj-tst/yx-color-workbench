"""Independent offline audit: native writer, readonly restarts, C01 proof, GPU bytes."""
import argparse,csv,hashlib,json,struct,uuid
from pathlib import Path
import command_request_codec as request
from run_context_gate_probe import ROOT,digest,load
from verify_gpu_settings_chain_evidence import pixel_errors
REPO=Path(__file__).resolve().parents[1]
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def sha(v):return hashlib.sha256(v).hexdigest()
def events(path):
 text=path.read_text(encoding='utf-8-sig');rows=[];decoder=json.JSONDecoder()
 while text.strip():
  text=text.lstrip();row,n=decoder.raw_decode(text);rows.append(row);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 for version in ('30','33'):
  root=ROOT/f'c02-publication-failure-{version}-{a.run}';r=load(root/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  assert len(r['phases'])==11 and len({phase['pid'] for phase in r['phases']})==11 and r['actual_updates']==1
  assert r['dll_sha256']==digest(ROOT/'c02-saved-command-gpu.dll') and r['obs_dll_sha256']==digest(host/'bin/64bit/obs.dll') and r['frontend_dll_sha256']==digest(host/'bin/64bit/obs-frontend-api.dll')
  for f,h in r['files'].items():assert digest(root/f)==h,f
  for f,h in r['sources'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['effects'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['protected_existing'].items():assert digest(Path(f))==h,f
  m=load(root/'original-request.json');request.validate(m);binding=m['requested_binding'];fingerprint=request.semantic_hash(m);assert m['payload']=={'a':50,'b':0}
  state=dict(binding=binding,input_semantics_hash=m['input_semantics_hash'],result_revision=1,result_value=11);state_hash=sha(b'native-command-state-v0-lab\n'+canonical(state))
  context=dict(input_sha256=digest(root/'input.bin'),input_effect=digest(root/'input.effect'),gain_effect=digest(root/'gain.effect'),format='rgba8_srgb_17x9_opaque');assert sha(canonical(context))==m['input_semantics_hash']
  ticket=load(root/'ticket.json');reports=load(root/'reports.json');proof=load(root/'completion.json');assert digest(root/'ticket.json')==reports['ticket_pin'] and digest(root/'completion.json')==reports['completion_pin'];assert proof==dict(schema='native-command-completion-v0-lab',binding=binding,command_id=m['command_id'],request_hash=fingerprint,input_semantics_hash=m['input_semantics_hash'],result=dict(revision=1,value=11,state_hash=state_hash),writer_pid=r['phases'][0]['pid'],reader_pid=r['phases'][1]['pid'],evidence_hashes=ticket['artifacts'],persistence_scope='process_restart_readback')
  for file,h in proof['evidence_hashes'].items():assert digest(root/file)==h,file
  assert reports['before']['status']=='unknown' and reports['before']['execution']=='saved_command_observed' and reports['before']['reason']=='completion_missing' and not reports['before']['may_replay']
  assert reports['confirmed']['status']=='save_confirmed_process_restart' and reports['confirmed']['result']==proof['result'] and reports['confirmed']['write_gate']=='blocked' and not reports['confirmed']['may_replay']
  raw=(root/'input.bin').read_bytes();profile=dict(format='rgba8',filters=1,source_srgb=True,filter_srgb=True);maximum=0;captures=0;incarnations=[];writer_pixels=(root/'writer/request-1-first.bin').read_bytes()
  table=REPO/'review/c02-publication-failure-acceptance-v0-lab.csv';assert r['table_sha256']==digest(table);cases=list(csv.DictReader(table.open(encoding='utf-8')));attempts=load(root/'attempt-reports.json');assert len(cases)==len(attempts)==4
  for index,phase in enumerate(r['phases']):
   target=root/phase['name'];rows=events(target/'events.json');gpu=[row for row in rows if row['kind']=='gpu_capture'];ui=[row for row in rows if row['kind']!='gpu_capture'];transcript=load(target/'transcript.json');hellos=load(target/'hellos.json');expected_requests=2 if index==0 else 4 if index==1 else 3;expected_updates=1 if index==0 else 0
   assert phase['exit_code']==0 and phase['updates']==expected_updates and phase['read_only']==bool(index) and len(transcript)==expected_requests and len(gpu)==expected_requests+1
   assert rows[-1]['kind']=='module_unload' and not any(row['kind']=='check_FAIL' for row in rows) and {row['pid'] for row in rows}=={phase['pid']} and len({row['thread'] for row in ui})==1
   assert next(row['detail'] for row in ui if row['kind']=='module_load').startswith('30.0.0' if version=='30' else '33.0.3')
   policy=load(target/'policy.json');assert policy['read_only']==bool(index);peers=[json.loads(row['detail']) for row in ui if row['kind']=='peer_verified'];assert len(peers)==(2 if index==0 else 1)
   for peer in peers:
    assert all(peer[k]==policy['expected_peer'][k] for k in peer if k!='image_path') and peer['image_path'].casefold()==policy['expected_peer']['image_path']
   server=load(target/'server.json');assert server['pid']==phase['pid'] and server['image_path']==str(host/'bin/64bit/obs64.exe').casefold()
   deployed=host/('obs-plugins/64bit/c02-saved-command-gpu.dll' if version=='30' else 'plugins/c02-saved-command-gpu/c02-saved-command-gpu.dll');assert Path(next(row['detail'] for row in ui if row['kind']=='loaded_binary')).resolve()==deployed.resolve() and digest(deployed)==r['dll_sha256']
   assert sum(row['kind']=='session_request' and row['detail'].endswith(';executed') for row in ui)==expected_updates
   incarnation=hellos[0]['server_incarnation'];uuid.UUID(incarnation);incarnations.append(incarnation)
   assert [h['write_permit'] for h in hellos]==([False,True] if index==0 else [False])
   previous=0
   for i,capture in enumerate(gpu):
    assert capture['ok'] and capture['frame_time']>previous and capture['input_frame_time']==capture['frame_time'] and capture['filter_calls']==capture['filter_ends'] and capture['filter_calls']>0
    updates=0 if index else int(i>0);assert capture['updates']==updates and capture['callbacks']==updates+1 and capture['revision']==(0 if index==0 and i==0 else 1)
    actual=(target/(capture['label']+'-first.bin')).read_bytes();assert actual==(target/(capture['label']+'-repeat.bin')).read_bytes()
    gain=1 if index==0 and i==0 else .5;rgb,alpha=pixel_errors(raw,actual,profile,dict(gains=[gain],enabled=True));assert rgb<=1 and alpha==0;maximum=max(maximum,rgb)
    if gain==.5:assert actual==writer_pixels
    captures+=1;previous=capture['frame_time']
   graph=load(target/'final.json');scene=next(s for s in graph['sources'] if s['uuid']==binding['obs_source_uuid']);filters=[f for f in scene['filters'] if f['id']=='c02-gpu-filter'];assert len(filters)==1 and filters[0]['uuid']!=binding['filter_instance_id'] and filters[0]['settings']==dict(p4_filter_instance_id=binding['filter_instance_id'],lab_value=11,lab_revision=1)
   own=graph['modules']['yx_c02_context'];assert own['obs_context_id']==binding['obs_context_id'] and own['installation_id']==binding['installation_id'];journal=graph['modules']['yx_c02_command_journal'];assert journal['writer_pid']==proof['writer_pid'] and journal['entries'][m['command_id']]==dict(original_request=m,request_hash=fingerprint,result_revision=1,result_value=11,result_state_hash=state_hash)
   for item in transcript:
    packet=bytes.fromhex(item['raw']);magic,sid,generation,size=struct.unpack('<8s37sQI',packet[:57]);message=request.decode(packet[57:]);assert magic==b'YXCS3B01' and len(packet)==57+size
    reply=item['reply'];assert reply['updates']==expected_updates and reply['observed_revision']==1 and reply['observed_value']==11 and not reply['write_permit']
    if 'receipt' in reply:
     receipt=reply['receipt'];assert receipt['request_hash']==fingerprint and receipt['result_revision']==1 and receipt['result_value']==11 and receipt['result_state_hash']==state_hash and receipt['gpu_verified']
     confirmed_here=index==2 or phase['expected_reason']=='save_confirmed_process_restart';assert receipt['persistence_status']==('save_confirmed_process_restart' if confirmed_here else 'unconfirmed') and receipt['persistence_scope']==('process_restart_readback' if confirmed_here else 'none')
     assert receipt['execution_status']==('native_update_applied' if index==0 else 'saved_command_observed')
   if index==1:assert [x['reply']['reason'] for x in transcript]==['saved_candidate','saved_candidate','command_conflict','not_found']
   if index==2:assert [x['reply']['reason'] for x in transcript]==['save_confirmed_process_restart','save_confirmed_process_restart','blocked_readonly'] and phase['completion_pin']==reports['completion_pin']
   if index>=3:
    attempt_index=(index-3)//2;retry=(index-3)%2==1;case=cases[attempt_index];attempt=attempts[attempt_index];stage=case['stage'];assert attempt['stage']==stage and attempt['errno']==int(case['errno'])
    assert phase['name']==('retry_' if retry else 'error_')+stage
    exists_at_error=case['final_at_error']=='1';expected_reason='save_confirmed_process_restart' if retry or exists_at_error else 'saved_candidate'
    assert phase['expected_reason']==expected_reason and [x['reply']['reason'] for x in transcript]==[expected_reason,expected_reason,'blocked_readonly']
    attempt_root=root/('attempt_'+stage);assert Path(phase['completion_path']).resolve()==(attempt_root/'completion.json').resolve()
    injection=load(target/'injection.json');assert injection['exists']==(retry or exists_at_error) and injection['completion_pin']==reports['completion_pin']==phase['completion_pin']
    if injection['exists']:assert (target/'completion-at-start.bin').read_bytes()==(root/'completion.json').read_bytes()
    else:assert not (target/'completion-at-start.bin').exists()
  canonical_proof=(root/'completion.json').read_bytes();expected_stages=['before_open','prefix_written','record_closed','published']
  for i,(case,attempt) in enumerate(zip(cases,attempts)):
   stage=case['stage'];assert stage==expected_stages[i] and attempt['seen']==expected_stages[:i+1]
   failed=attempt['failed'];assert failed['status']=='unknown' and failed['execution']=='saved_command_observed' and failed['result']==proof['result'] and failed['reason']=='completion_record_unavailable' and failed['persistence_scope']=='none' and failed['write_gate']=='blocked' and not failed['may_replay'] and failed['publication_error']==dict(type='OSError',errno=int(case['errno']))
   assert attempt['invalid_proof_rejected_before_publication']
   exists=stage=='published';assert attempt['final_existed_at_error']==exists
   observed=attempt['observed'];assert observed['status']==('save_confirmed_process_restart' if exists else 'unknown') and observed['execution']=='saved_command_observed' and observed['result']==proof['result'] and not observed['may_replay']
   assert attempt['retried']['status']=='save_confirmed_process_restart' and attempt['retried']['result']==proof['result'] and not attempt['retried']['may_replay']
   ar=root/('attempt_'+stage);assert (ar/'completion.json').read_bytes()==canonical_proof and digest(ar/'ticket.json')==reports['ticket_pin']
   for file,h in proof['evidence_hashes'].items():assert digest(ar/file)==h
   temps=attempt['temporaries'];assert len(temps)==(0 if stage=='before_open' else 1)
   for temp in temps:
    data=(ar/temp['name']).read_bytes();assert sha(data)==temp['sha256'] and len(data)==temp['size'] and data==(ar/temp['snapshot']).read_bytes()
    assert data==(canonical_proof[:len(canonical_proof)//2] if stage=='prefix_written' else canonical_proof)
    if stage=='published':assert (ar/temp['name']).samefile(ar/'completion.json')
   if exists:assert (ar/'completion-at-error.bin').read_bytes()==canonical_proof
   else:assert not (ar/'completion-at-error.bin').exists()
  assert len(set(incarnations))==11 and captures==44 and writer_pixels!=(root/'writer/session-baseline-first.bin').read_bytes()
  print(f'publication_failure_evidence: obs={version}, fault_stages=4/4, native_processes=11/11, actual_updates=1, reader_updates=0, pixel_captures=44/44, known_result_preserved=True, partial_file_not_confirmed=True, published_file_reconciled=True, publication_retry_updates=0, cpu_rgb_error={maximum}, alpha_error=0')
 print('scope=trusted_publication_OSError_hooks_after_known_native_execution; actual_disk_full_powerloss_OBS_save_failure_wire_response_loss_and_P4_completion=unverified')
if __name__=='__main__':main()
