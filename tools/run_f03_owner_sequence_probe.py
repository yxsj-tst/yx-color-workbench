"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid,sys,time
import windows_pipe_identity as win
from c02_query_boundary_client import Client
from command_result_codec import ProtocolError
import command_request_codec as request
import hashlib
from restore_recovery_service import canonical
from native_historical_command_save_service import NativeHistoricalCommandSaveService as NativeCommandSaveService
from collections import Counter
from pathlib import Path
from run_context_gate_probe import ROOT,digest,load
REPO=Path(__file__).resolve().parents[1]
def events(path):
 text=path.read_text(encoding='utf-8-sig');decoder=json.JSONDecoder();rows=[]
 while text.strip():
  text=text.lstrip();row,n=decoder.raw_decode(text);rows.append(row);text=text[n:]
 return rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';assert host.resolve().is_relative_to(ROOT.resolve())
 directory=ROOT/f'f03-owner-sequence-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'c02-query-boundary-gpu.dll';deployed=host/('obs-plugins/64bit/c02-query-boundary-gpu.dll' if a.version=='30' else 'plugins/c02-query-boundary-gpu/c02-query-boundary-gpu.dll');deployed.parent.mkdir(exist_ok=True)
 # Refuse deployment while this disposable host is already running.
 processes=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',"ConvertTo-Json -InputObject @(Get-CimInstance Win32_Process -Filter \"Name='obs64.exe'\" | Select-Object ProcessId,ExecutablePath) -Compress"],text=True))
 assert all(Path(x['ExecutablePath']).resolve()!= (host/'bin/64bit/obs64.exe').resolve() for x in processes if x.get('ExecutablePath'))
 if not deployed.exists() or digest(deployed)!=digest(dll):shutil.copy2(dll,deployed)
 fixture=load(ROOT/f'restore-{a.version}-r1/before.json');fixture['name']=f'C02-GpuA-{a.version}-{a.run}'
 installation,context,source,product=[str(uuid.uuid4()) for _ in range(4)]
 fixture['modules']={'yx_c02_context':dict(installation_id=installation,obs_context_id=context,opaque_fixture={'preserve':[{'label':'original','number':17}]})}
 scene=next(s for s in fixture['sources'] if s['id']=='scene');scene['uuid']=source;scene['settings'].pop('yx_p4_product',None)
 scene['settings'].update(custom_size=True,cx=17,cy=9,id_counter=1);input_uuid=str(uuid.uuid4());scene['settings']['items']=[dict(name='C02 Generated Input',source_uuid=input_uuid,id=1,visible=True,pos={'x':0.0,'y':0.0},scale={'x':1.0,'y':1.0},rot=0.0,align=5)]
 fixture['sources'].insert(0,dict(id='c02-gpu-input',versioned_id='c02-gpu-input',name='C02 Generated Input',uuid=input_uuid,settings={},enabled=True))
 scene['filters']=[dict(id='c02-gpu-filter',versioned_id='c02-gpu-filter',name='C02 original context filter',uuid=str(uuid.uuid4()),enabled=True,settings=dict(p4_filter_instance_id=product,lab_value=0,lab_revision=0))]
 other=copy.deepcopy(fixture);other['name']=f'C02-GpuB-{a.version}-{a.run}';other['modules']={};other_scene=next(x for x in other['sources'] if x['id']=='scene');other_scene['uuid']=str(uuid.uuid4());other_scene['filters']=[];other_input=next(x for x in other['sources'] if x['id']=='c02-gpu-input');other_input['uuid']=str(uuid.uuid4());other_scene['settings']['items'][0]['source_uuid']=other_input['uuid']
 active=scenes/f'C02GpuA{a.version}{a.run}.json';unknown=scenes/f'C02GpuB{a.version}{a.run}.json';clone=scenes/f'C02GpuClone{a.version}{a.run}.json'
 for f in (active,unknown,clone):assert not f.exists()
 active.write_text(json.dumps(fixture),encoding='utf-8');unknown.write_text(json.dumps(other),encoding='utf-8')
 for name,data in [('initial-a.json',fixture),('initial-b.json',other),('installation.json',dict(installation_id=installation)),('registry.json',dict(installation_id=installation,obs_context_id=context)),('binding.json',dict(installation_id=installation,obs_context_id=context,obs_source_uuid=source,filter_instance_id=product))]:(directory/name).write_text(json.dumps(data),encoding='utf-8')
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_','YX_C02B_','YX_C02S_','YX_C02J_','YX_C02P_','YX_C02H_','YX_C02V_','YX_C02Q_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 pipe='\\\\.\\pipe\\yx-c02s-'+str(uuid.uuid4());input_hash=hashlib.sha256(canonical(dict(input_sha256=digest(directory/'input.bin'),input_effect=digest(REPO/'tools/gpu_filter_identity.effect'),gain_effect=digest(REPO/'tools/gpu_settings_gain.effect'),format='rgba8_srgb_17x9_opaque'))).hexdigest();policy=dict(expected_peer=win.process_identity(os.getpid()),grant_connection_ordinal=2,second_grant_connection_ordinal=4,input_semantics_hash=input_hash);(directory/'policy.json').write_text(json.dumps(policy))
 env.update(YX_C02S_PIPE=pipe,YX_C02S_POLICY=str(directory/'policy.json'),YX_C02S_STOP=str(directory/'stop'),YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_C02Q_ISOLATED='1',YX_C02S_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02S_ANCHOR=str(directory/'installation.json'),YX_C02S_REGISTRY=str(directory/'registry.json'),YX_C02S_BINDING=str(directory/'binding.json'),YX_C02S_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 shutil.copy2(REPO/'tools/gpu_filter_identity.effect',directory/'input.effect');shutil.copy2(REPO/'tools/gpu_settings_gain.effect',directory/'gain.effect');env.update(YX_C02C_INPUT_EFFECT=str(directory/'input.effect'),YX_C02C_GAIN_EFFECT=str(directory/'gain.effect'))
 binding=load(directory/'binding.json');message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id='saved_A',requested_binding=binding,input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload=dict(a=50,b=0));query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=binding,expected_request_hash=request.semantic_hash(message))
 (directory/'original-request.json').write_bytes(canonical(message));phases=[]
 def launch(name,read_only,completion_pin='',history_mode=None,response_fault=''):
  target=directory/name;target.mkdir();local=dict(env);policy.update(read_only=read_only,completion_pin=completion_pin,history_mode=history_mode,response_fault=response_fault,response_fault_request=2);(target/'policy.json').write_bytes(canonical(policy));local.update(YX_C02S_PIPE='\\\\.\\pipe\\yx-c02-save-'+str(uuid.uuid4()),YX_C02S_POLICY=str(target/'policy.json'),YX_C02S_STOP=str(target/'stop'),YX_C02C_OUTPUT=str(target),YX_C02S_LOG=str(target/'events.json'),YX_C02P_COMPLETION=str(directory/'completion.json'))
  process=subprocess.Popen(command,cwd=host/'bin/64bit',env=local,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);server=win.process_identity(process.pid);(target/'server.json').write_bytes(canonical(server));client=None;transcript=[];hellos=[]
  def send(case,m,reason):
   raw,reply=client.send_json(request.encode(m));transcript.append(dict(case=case,raw=raw,reply=reply,raw_response=client.last_raw,normalized=client.last_normalized));assert reply['reason']==reason,(name,case,reply);assert reply.get('capture_ok',reply['kind']=='query_rejected');return reply
  def contend():
   # Same identity and an independent process both meet the single-instance boundary.
   import ctypes
   attempts=[]
   h=win.create_file(local['YX_C02S_PIPE'],win.ACCESS,0,None,3,0,None);error=ctypes.get_last_error()
   if h!=win.INVALID:win.close(h)
   attempts.append(dict(kind='same_process',identity=win.process_identity(os.getpid()),invalid=h==win.INVALID,error=error))
   code="import os,sys,json,ctypes;import windows_pipe_identity as w;h=w.create_file(sys.argv[1],w.ACCESS,0,None,3,0,None);e=ctypes.get_last_error();r=dict(kind='independent_process',identity=w.process_identity(os.getpid()),invalid=h==w.INVALID,error=e);w.close(h) if h!=w.INVALID else None;print(json.dumps(r))"
   run=subprocess.run([sys.executable,'-c',code,local['YX_C02S_PIPE']],cwd=REPO/'tools',capture_output=True,text=True,timeout=8,check=True);attempts.append(json.loads(run.stdout))
   assert all(x['invalid'] and x['error']==231 for x in attempts),attempts
   assert attempts[1]['identity']['pid']!=os.getpid()
   (target/'contenders.json').write_bytes(canonical(dict(owner_session=client.hello,attempts=attempts)))
  def privacy_cases(expected,include_B=False):
   cases=[]
   for key in binding:
    q=copy.deepcopy(query);q['requested_binding'][key]=str(uuid.uuid4());cases.append(('wrong_'+key,q,'binding_mismatch'))
   q=copy.deepcopy(query);q['expected_request_hash']='0'*64;cases.append(('wrong_hash_A',q,'command_conflict'))
   if include_B:
    q=copy.deepcopy(query_B);q['expected_request_hash']='0'*64;cases.append(('wrong_hash_B',q,'command_conflict'))
   q=copy.deepcopy(query);q['command_id']='unknown_command';cases.append(('unknown_command',q,'not_found'))
   for label,q,reason in cases:
    q['request_id']=str(uuid.uuid4());r=send('privacy_'+label,q,reason);m=client.last_normalized
    assert r['kind']=='query_rejected' and m['request_status']=='rejected' and m['outcome']=='unknown' and m['result'] is None and m['observed'] is None and m['request_hash'] is None and not client.gate.failed
    valid=copy.deepcopy(query);valid['request_id']=str(uuid.uuid4());send('valid_after_'+label,valid,expected)
  try:
   client=Client(local['YX_C02S_PIPE'],server,expected_binding=binding,expected_input_hash=input_hash);hellos.append(client.hello)
   if response_fault:
    send('valid_historical_before_fault',query,'save_confirmed_process_restart');verified=copy.deepcopy(client.gate.last_verified);assert verified['outcome']=='committed'
    q=copy.deepcopy(query);q['request_id']=str(uuid.uuid4())
    try:client.send_json(request.encode(q))
    except ProtocolError as error:
     assert client.gate.failed and client.gate.result is None and client.gate.observed is None and client.gate.outcome=='unknown' and client.gate.write_gate=='blocked' and client.handle is None and client.gate.last_verified==verified
     bad=dict(case=response_fault,request=q,raw_response=client.last_raw,error=str(error),outcome=client.gate.outcome,write_gate=client.gate.write_gate,result=client.gate.result,observed=client.gate.observed,last_verified=client.gate.last_verified,closed=client.handle is None)
    else:raise AssertionError('corrupted response accepted')
    try:client.send_json(request.encode(message_B))
    except ProtocolError as error:bad['resend_error']=str(error)
    else:raise AssertionError('poisoned client sent new write')
    transcript.append(bad)
   elif history_mode=='edit_B':
    assert not client.hello['write_permit'];client.close();client=Client(local['YX_C02S_PIPE'],server,expected_binding=binding,expected_input_hash=input_hash);hellos.append(client.hello);assert client.hello['write_permit'];contend()
    r=send('execute_B',message_B,'executed');assert r['updates']==1 and r['receipt']['result_revision']==r['observed_revision']==2 and r['receipt']['result_value']==r['observed_value']==33
    r=send('historical_A_after_B',query,'save_confirmed_process_restart');assert r['receipt']['result_revision']==1 and r['receipt']['result_value']==11 and r['observed_revision']==2 and r['observed_value']==33
    send('retry_A_not_rollback',message,'save_confirmed_process_restart');send('query_B_pending',query_B,'known_receipt')
   elif history_mode in ('restart_B','missing_A_pin'):
    assert not client.hello['write_permit'];expected='save_confirmed_process_restart' if completion_pin else 'historical_unconfirmed'
    r=send('historical_A_reloaded',query,expected);assert r['updates']==0 and r['observed_revision']==2 and r['observed_value']==33
    if completion_pin:assert r['receipt']['result_revision']==1 and r['receipt']['result_value']==11
    else:assert 'receipt' not in r
    send('retry_A_never_rolls_back',message,expected)
    r=send('B_not_confirmed_by_A_proof',query_B,'saved_candidate');assert r['receipt']['result_revision']==2 and r['receipt']['persistence_status']=='unconfirmed'
    q=copy.deepcopy(query);q['expected_request_hash']='0'*64;send('conflicting_A_fingerprint',q,'command_conflict')
    m=copy.deepcopy(message);m.update(command_id='blocked_C',expected_revision=2);send('new_write_blocked',m,'blocked_readonly')
    if history_mode=='restart_B':privacy_cases('save_confirmed_process_restart',True)
   elif not read_only:
    assert not client.hello['write_permit'];client.close();client=Client(local['YX_C02S_PIPE'],server,expected_binding=binding,expected_input_hash=input_hash);hellos.append(client.hello);assert client.hello['write_permit'];contend();r=send('execute',message,'executed');assert r['updates']==1 and r['receipt']['persistence_status']=='unconfirmed';send('query_before_save',query,'known_receipt');privacy_cases('known_receipt')
   else:
    assert not client.hello['write_permit'];expected='save_confirmed_process_restart' if completion_pin else 'saved_candidate';r=send('query_after_restart',query,expected);assert r['updates']==0 and r['receipt']['result_revision']==r['observed_revision']==1
    send('retry_never_replays',message,expected)
    if completion_pin:
     m=copy.deepcopy(message);m.update(command_id='new_blocked',expected_revision=1);send('new_command_readonly',m,'blocked_readonly')
    else:
     q=copy.deepcopy(query);q['expected_request_hash']='0'*64;send('wrong_hash',q,'command_conflict');q=copy.deepcopy(query);q['command_id']='missing_equal_state';send('no_parameter_inference',q,'not_found')
  finally:
   if client:client.close()
   (target/'transcript.json').write_bytes(canonical(transcript));(target/'hellos.json').write_bytes(canonical(hellos));(target/'stop').write_text('trusted launcher stop')
   try:code=process.wait(timeout=40)
   except subprocess.TimeoutExpired:
    subprocess.run(['powershell','-NoProfile','-Command',f'$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; if($p){{$p.CloseMainWindow()}}'],check=True);raise
  assert code==0;shutil.copy2(active,target/'final.json');rows=events(target/'events.json');assert not any(r['kind']=='check_FAIL' for r in rows)
  assert rows[-1]['kind']=='module_unload';updates=0 if read_only else 1;assert all(r['updates']==updates for r in rows if r['kind']=='summary')
  meta=dict(name=name,pid=process.pid,exit_code=code,read_only=read_only,updates=updates,completion_pin=completion_pin,history_mode=history_mode,response_fault=response_fault,response_fault_request=2);(target/'phase.json').write_bytes(canonical(meta));phases.append(meta);print(f'history_phase: obs={a.version}, phase={name}, updates={updates}, normal_exit=True',flush=True);return meta
 writer=launch('writer',False);reader=launch('reader_unconfirmed',True)
 artifact_names=['input.bin','input.effect','gain.effect','original-request.json']+[f'{phase}/{file}' for phase in ('writer','reader_unconfirmed') for file in ['final.json','events.json','transcript.json','phase.json','server.json','request-1-first.bin','request-1-repeat.bin']]
 ticket=dict(schema='native-command-save-ticket-v0-lab',original_request=message,writer_pid=writer['pid'],reader_pid=reader['pid'],writer_exit_code=writer['exit_code'],reader_exit_code=reader['exit_code'],artifacts={n:digest(directory/n) for n in artifact_names});(directory/'ticket.json').write_bytes(canonical(ticket));pin=digest(directory/'ticket.json');service=NativeCommandSaveService(directory,ticket_pin=pin)
 before=service.inspect(query);assert before['status']=='unknown' and before['execution']=='saved_command_observed' and not (directory/'completion.json').exists()
 try:service.confirm(query)
 except ValueError:pass
 else:raise AssertionError('unauthorized confirmation')
 assert not (directory/'completion.json').exists()
 confirmed=service.confirm(query,session_can_confirm=True);assert confirmed['status']=='save_confirmed_process_restart' and not confirmed['may_replay'];completion_pin=digest(directory/'completion.json');assert service.confirm(query,session_can_confirm=True)==confirmed and digest(directory/'completion.json')==completion_pin
 launch('reader_confirmed',True,completion_pin)
 message_B=copy.deepcopy(message);message_B.update(command_id='newer_B',request_id=str(uuid.uuid4()),expected_revision=1,payload=dict(a=25,b=0));query_B=copy.deepcopy(query);query_B.update(command_id=message_B['command_id'],expected_request_hash=request.semantic_hash(message_B),request_id=str(uuid.uuid4()));(directory/'request-B.json').write_bytes(canonical(message_B));(directory/'A-proof-pin.json').write_bytes(canonical(dict(pin=completion_pin,sha256=digest(directory/'completion.json'))))
 launch('writer_B',False,completion_pin,'edit_B')
 launch('reader_after_B',True,completion_pin,'restart_B')
 launch('reader_without_A_pin',True,'','missing_A_pin')
 for fault in ('unknown_version','missing_field','contradictory_receipt','wrong_request_id','duplicate_key'):launch('fault_'+fault,True,completion_pin,response_fault=fault)
 assert digest(directory/'completion.json')==completion_pin
 assert all(Path(f).exists() and digest(Path(f))==h for f,h in existing.items())
 (directory/'reports.json').write_bytes(canonical(dict(before=before,confirmed=confirmed,ticket_pin=pin,completion_pin=completion_pin)))
 sources=['query_boundary_response_codec.py','command_result_codec.py','command_request_codec.py','c02_query_boundary_client.py','c02_query_boundary_gpu_probe.cpp','c02_frontend_gpu_render.inc','c02_query_boundary_ledger.inc','c02_historical_command_journal.inc','c02_query_boundary_pipe.inc','c02_native_command_client.py','c02_native_session_client.py','windows_pipe_identity.py','native_command_save_service.py','native_historical_command_save_service.py','restore_recovery_service.py','run_f03_owner_sequence_probe.py','build_c02_query_boundary_gpu_probe.ps1']
 result=dict(table_sha256=digest(REPO/'review/c02-query-boundary-acceptance-v2-lab.csv'),version=a.version,phases=phases,actual_updates=2,existing_collections_unchanged=True,dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),effects={n:digest(REPO/'tools'/n) for n in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},sources={n:digest(REPO/'tools'/n) for n in sources},files={str(f.relative_to(directory)):digest(f) for f in directory.rglob('*') if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_bytes(canonical(result));print(f'history_run: obs={a.version}, native_processes=11, actual_updates=2, readonly_updates=0, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, normal_exits=11, corrupted_responses_rejected=5, poisoned_resends_blocked=5')
if __name__=='__main__':main()
