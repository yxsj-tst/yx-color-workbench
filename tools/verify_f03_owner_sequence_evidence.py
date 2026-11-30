"""Offline proof: immutable committed A is distinct from current newer B."""
import argparse,csv,hashlib,json,struct,uuid
from pathlib import Path
import command_request_codec as request
import command_result_codec as formal
import query_boundary_response_codec as native
from run_context_gate_probe import ROOT,digest,load
from verify_gpu_settings_chain_evidence import pixel_errors
REPO=Path(__file__).resolve().parents[1]
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def state_hash(m,revision,value):return sha(b'native-command-state-v0-lab\n'+canonical(dict(binding=m['requested_binding'],input_semantics_hash=m['input_semantics_hash'],result_revision=revision,result_value=value)))
def events(file):
 text=file.read_text(encoding='utf-8-sig');decoder=json.JSONDecoder();rows=[]
 while text.strip():
  text=text.lstrip();r,n=decoder.raw_decode(text);rows.append(r);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 for version in ('30','33'):
  root=ROOT/f'f03-owner-sequence-{version}-{a.run}';r=load(root/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3';phases=r['phases'];assert len(phases)==len({x['pid'] for x in phases})==11 and r['actual_updates']==2
  table=REPO/'review/c02-query-boundary-acceptance-v2-lab.csv';assert r['table_sha256']==digest(table) and len(list(csv.DictReader(table.open(encoding='utf-8'))))==7
  assert r['dll_sha256']==digest(ROOT/'c02-query-boundary-gpu.dll') and r['obs_dll_sha256']==digest(host/'bin/64bit/obs.dll') and r['frontend_dll_sha256']==digest(host/'bin/64bit/obs-frontend-api.dll')
  for f,h in r['files'].items():assert digest(root/f)==h,f
  for f,h in r['sources'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['effects'].items():assert digest(REPO/'tools'/f)==h,f
  for f,h in r['protected_existing'].items():assert digest(Path(f))==h,f
  A=load(root/'original-request.json');B=load(root/'request-B.json');request.validate(A);request.validate(B);assert A['requested_binding']==B['requested_binding'] and A['expected_revision']==0 and B['expected_revision']==1
  fingerprints={A['command_id']:request.semantic_hash(A),B['command_id']:request.semantic_hash(B)};assert len(set(fingerprints.values()))==2;binding=A['requested_binding'];proof=load(root/'completion.json');reports=load(root/'reports.json');ticket=load(root/'ticket.json')
  expected_result=dict(revision=1,value=11,state_hash=state_hash(A,1,11));assert proof==dict(schema='native-command-completion-v0-lab',binding=binding,command_id=A['command_id'],request_hash=fingerprints[A['command_id']],input_semantics_hash=A['input_semantics_hash'],result=expected_result,writer_pid=phases[0]['pid'],reader_pid=phases[1]['pid'],evidence_hashes=ticket['artifacts'],persistence_scope='process_restart_readback')
  assert digest(root/'completion.json')==reports['completion_pin']==load(root/'A-proof-pin.json')['pin']==load(root/'A-proof-pin.json')['sha256'] and digest(root/'ticket.json')==reports['ticket_pin']
  for f,h in proof['evidence_hashes'].items():assert digest(root/f)==h,f
  assert reports['confirmed']['result']==expected_result and reports['confirmed']['status']=='save_confirmed_process_restart' and not reports['confirmed']['may_replay']
  raw=(root/'input.bin').read_bytes();profile=dict(format='rgba8',filters=1,source_srgb=True,filter_srgb=True);captures=0;maximum=0;original_entry=None;B_entry=None;incarnations=[]
  for i,phase in enumerate(phases):
   target=root/phase['name'];rows=events(target/'events.json');ui=[x for x in rows if x['kind']!='gpu_capture'];gpu=[x for x in rows if x['kind']=='gpu_capture'];transcript=load(target/'transcript.json');hellos=load(target/'hellos.json');updates=1 if i in (0,3) else 0
   assert phase['exit_code']==0 and phase['updates']==updates and phase['read_only']==(i not in (0,3)) and rows[-1]['kind']=='module_unload' and not any(x['kind']=='check_FAIL' for x in rows)
   assert {x['pid'] for x in rows}=={phase['pid']} and len({x['thread'] for x in ui})==1
   assert next(x['detail'] for x in ui if x['kind']=='module_load').startswith('30.0.0' if version=='30' else '33.0.3')
   deployed=host/('obs-plugins/64bit/c02-query-boundary-gpu.dll' if version=='30' else 'plugins/c02-query-boundary-gpu/c02-query-boundary-gpu.dll');assert Path(next(x['detail'] for x in ui if x['kind']=='loaded_binary')).resolve()==deployed.resolve() and digest(deployed)==r['dll_sha256']
   if updates:
    c=load(target/'contenders.json');assert c['owner_session']==hellos[-1] and c['owner_session']['write_permit']
    assert [x['kind'] for x in c['attempts']]==['same_process','independent_process']
    for x in c['attempts']:assert x['invalid'] and x['error']==231 and x['identity']['logon_sid']==c['attempts'][0]['identity']['logon_sid']
    assert c['attempts'][0]['identity']['pid']!=c['attempts'][1]['identity']['pid']
   policy=load(target/'policy.json');assert policy['read_only']==phase['read_only'];peers=[json.loads(x['detail']) for x in ui if x['kind']=='peer_verified'];assert len(peers)==(2 if updates else 1)
   for peer in peers:assert all(peer[k]==policy['expected_peer'][k] for k in peer if k!='image_path') and peer['image_path'].casefold()==policy['expected_peer']['image_path']
   assert [h['write_permit'] for h in hellos]==([False,True] if updates else [False]);uuid.UUID(hellos[0]['server_incarnation']);incarnations.append(hellos[0]['server_incarnation'])
   assert sum(x['kind']=='session_request' and x['detail'].endswith(';executed') for x in ui)==updates
   assert len(transcript)==([14,4,3,4,19,5]+[2]*5)[i] and len(gpu)==len(transcript)+1;previous=0
   for j,frame in enumerate(gpu):
    rev=(0 if j==0 else 1) if i==0 else 1 if i in (1,2) else (1 if j==0 else 2) if i==3 else 2;gain={0:1,1:.5,2:.25}[rev];local_updates=int(j>0) if updates else 0
    assert frame['ok'] and frame['revision']==rev and frame['updates']==local_updates and frame['callbacks']==1+local_updates and frame['gain_code']==int(gain*100)
    assert frame['frame_time']>previous and frame['input_frame_time']==frame['frame_time'] and frame['video_thread']!=frame['ui_thread'] and frame['filter_calls']==frame['filter_ends'] and frame['filter_calls']>0
    actual=(target/(frame['label']+'-first.bin')).read_bytes();assert actual==(target/(frame['label']+'-repeat.bin')).read_bytes();error,alpha=pixel_errors(raw,actual,profile,dict(gains=[gain],enabled=True));assert error<=1 and alpha==0;maximum=max(maximum,error)
    if rev==1:assert actual==(root/'writer/request-1-first.bin').read_bytes()
    if rev==2:assert actual==(root/'writer_B/request-1-first.bin').read_bytes()
    captures+=1;previous=frame['frame_time']
   graph=load(target/'final.json');scene=next(s for s in graph['sources'] if s['uuid']==binding['obs_source_uuid']);filters=[f for f in scene['filters'] if f['id']=='c02-gpu-filter'];assert len(filters)==1 and filters[0]['uuid']!=binding['filter_instance_id'];assert filters[0]['settings']==dict(p4_filter_instance_id=binding['filter_instance_id'],lab_value=11 if i<3 else 33,lab_revision=1 if i<3 else 2)
   journal=graph['modules']['yx_c02_command_journal'];assert journal['schema']=='native-command-journal-v1-lab';entry=journal['entries'][A['command_id']]
   if i==0:original_entry=entry
   assert entry==original_entry==dict(original_request=A,request_hash=fingerprints[A['command_id']],result_revision=1,result_value=11,result_state_hash=state_hash(A,1,11),writer_pid=phases[0]['pid'],writer_incarnation=incarnations[0])
   if i>=3:
    entryB=journal['entries'][B['command_id']]
    assert entryB==dict(original_request=B,request_hash=fingerprints[B['command_id']],result_revision=2,result_value=33,result_state_hash=state_hash(B,2,33),writer_pid=phases[3]['pid'],writer_incarnation=incarnations[3])
    assert journal['writer_pid']==phases[3]['pid'] and set(journal['entries'])=={A['command_id'],B['command_id']}
   if i>=6:
    assert len([x for x in ui if x['kind']=='session_request'])==2
    fault=phase['name'].removeprefix('fault_');injections=[x for x in ui if x['kind']=='response_fault'];assert len(injections)==1 and injections[0]['detail']==fault
    bad=transcript[1];first=transcript[0]['normalized'];assert first['outcome']=='committed' and first['result']['revision']==1 and first['observed']['revision']==2
    assert bad['case']==fault and bad['outcome']=='unknown' and bad['write_gate']=='blocked' and bad['result'] is None and bad['observed'] is None and bad['last_verified']==first and bad['closed'] and bad['resend_error']=='consumer latched closed before send'
    raw_bad=bytes.fromhex(bad['raw_response'])
    if fault=='duplicate_key':
     pairs=json.loads(raw_bad,object_pairs_hook=lambda p:p);assert sum(k=='version' for k,v in pairs)==2
    else:
     wire=json.loads(raw_bad)
     if fault=='unknown_version':assert wire['version']==999
     elif fault=='missing_field':assert 'observation_available' not in wire
     elif fault=='contradictory_receipt':assert wire['reason']=='save_confirmed_process_restart' and wire['receipt']['persistence_status']=='save_confirmed_process_restart' and wire['receipt']['persistence_scope']=='none'
     elif fault=='wrong_request_id':assert wire['request_id']!=bad['request']['request_id']
     else:raise AssertionError(fault)
   for j,item in enumerate(transcript[:1] if i>=6 else transcript,1):
    packet=bytes.fromhex(item['raw']);magic,sid,gen,size=struct.unpack('<8s37sQI',packet[:57]);m=request.decode(packet[57:]);reply=item['reply'];wire=native.validate(bytes.fromhex(item['raw_response']),binding=binding,input_hash=A['input_semantics_hash']);assert wire==reply;normalized=formal.validate(item['normalized']);assert normalized['write_gate']=='blocked'
    if reply['kind']=='query_rejected':
     assert set(reply)=={'schema','version','kind','request_id','command_id','reason','server_incarnation','connection_session_id','binding_generation','request_index','observation_available'} and reply['version']==2 and reply['observation_available'] is False
     assert reply['request_id']==m['request_id'] and reply['command_id']==m['command_id'] and reply['request_index']==j
     assert reply['connection_session_id']==hellos[-1]['connection_session_id'] and reply['binding_generation']==hellos[-1]['binding_generation'] and reply['server_incarnation']==hellos[-1]['server_incarnation']
     assert normalized['operation']=='query' and normalized['requested_binding']==m['requested_binding'] and normalized['request_status']=='rejected' and normalized['outcome']=='unknown' and normalized['execution_status']=='unknown' and normalized['persistence_status']=='unknown' and normalized['persistence_scope']=='none' and normalized['result'] is None and normalized['observed'] is None and normalized['request_hash'] is None
     if item['case'].startswith('privacy_wrong_') and item['case'] not in ('privacy_wrong_hash_A','privacy_wrong_hash_B'):
      changed=[k for k in binding if m['requested_binding'][k]!=binding[k]];assert len(changed)==1 and item['case']=='privacy_wrong_'+changed[0] and reply['reason']=='binding_mismatch'
     elif 'hash' in item['case']:assert m['requested_binding']==binding and m['expected_request_hash']=='0'*64 and reply['reason']=='command_conflict'
     elif 'unknown_command' in item['case']:assert m['command_id']=='unknown_command' and reply['reason']=='not_found'
     # Every explicit privacy case is followed by a valid query on the same connection.
     if item['case'].startswith('privacy_'):
      follow=transcript[j];assert follow['case']=='valid_after_'+item['case'].removeprefix('privacy_') and follow['normalized']['outcome']==('accepted' if i==0 else 'committed')
     continue
    expected_outcome='committed' if reply['reason']=='save_confirmed_process_restart' else 'accepted' if reply['reason'] in ('executed','known_receipt','duplicate_receipt') else 'rejected' if reply['reason']=='blocked_readonly' and m['operation']=='submit' else 'unknown'
    assert normalized['outcome']==expected_outcome
    if reply['reason']=='saved_candidate':assert normalized['execution_status']=='unknown' and normalized['result'] is None
    assert magic==b'YXCS3B01' and size==len(packet)-57 and reply['request_id']==m['request_id'] and reply['updates']==updates and not reply['write_permit']
    observed_revision=1 if i<3 else 2;assert reply['observed_revision']==observed_revision and reply['observed_value']==(11 if i<3 else 33)
    if 'receipt' in reply:
     result=reply['receipt'];is_A=m['command_id']==A['command_id'];expected_m=A if is_A else B;rr=1 if is_A else 2;rv=11 if is_A else 33;assert result['command_id']==expected_m['command_id'] and result['request_hash']==fingerprints[expected_m['command_id']] and result['result_revision']==rr and result['result_value']==rv and result['result_state_hash']==state_hash(expected_m,rr,rv) and result['gpu_verified']
     confirmed=is_A and (i in (2,3,4) or i>=6);assert result['persistence_status']==('save_confirmed_process_restart' if confirmed else 'unconfirmed')
     if confirmed:assert result['gpu_verification_scope']=='pinned_original_result' and result['persistence_scope']=='process_restart_readback'
     else:assert result['gpu_verification_scope']==('native_execution' if (i==0 or i==3) else 'current_loaded_state') and result['persistence_scope']=='none'
   if i==3:assert [x['reply']['reason'] for x in transcript]==['executed','save_confirmed_process_restart','save_confirmed_process_restart','known_receipt']
   if i==4:assert [x['reply']['reason'] for x in transcript[:5]]==['save_confirmed_process_restart','save_confirmed_process_restart','saved_candidate','command_conflict','blocked_readonly']
   if i==5:
    assert [x['reply']['reason'] for x in transcript]==['historical_unconfirmed','historical_unconfirmed','saved_candidate','command_conflict','blocked_readonly']
    assert all('receipt' not in x['reply'] for x in transcript[:2]) and not policy['completion_pin']
  privacy=[x for p in phases for x in load(root/p['name']/'transcript.json') if x['case'].startswith('privacy_')];assert len(privacy)==13
  assert len(set(incarnations))==11 and captures==70 and (root/'writer/request-1-first.bin').read_bytes()!=(root/'writer_B/request-1-first.bin').read_bytes()
  print(f'history_evidence: obs={version}, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, competing_connections_busy=4/4, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error={maximum}, alpha_error=0')
 print('scope=one_persistent_confirmed_A_after_one_newer_B_current_native_path; runtime_races_transient_reads_and_P4_completion=unverified')
if __name__=='__main__':main()
