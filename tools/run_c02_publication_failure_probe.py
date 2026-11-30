"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid,sys,time,errno
import windows_pipe_identity as win
from c02_native_command_client import Client
import command_request_codec as request
import hashlib
from restore_recovery_service import canonical
from native_command_publication_attempt_service import NativeCommandPublicationAttemptService as NativeCommandSaveService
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
 directory=ROOT/f'c02-publication-failure-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'c02-saved-command-gpu.dll';deployed=host/('obs-plugins/64bit/c02-saved-command-gpu.dll' if a.version=='30' else 'plugins/c02-saved-command-gpu/c02-saved-command-gpu.dll');deployed.parent.mkdir(exist_ok=True)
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
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_','YX_C02B_','YX_C02S_','YX_C02J_','YX_C02P_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 pipe='\\\\.\\pipe\\yx-c02s-'+str(uuid.uuid4());input_hash=hashlib.sha256(canonical(dict(input_sha256=digest(directory/'input.bin'),input_effect=digest(REPO/'tools/gpu_filter_identity.effect'),gain_effect=digest(REPO/'tools/gpu_settings_gain.effect'),format='rgba8_srgb_17x9_opaque'))).hexdigest();policy=dict(expected_peer=win.process_identity(os.getpid()),grant_connection_ordinal=2,second_grant_connection_ordinal=4,input_semantics_hash=input_hash);(directory/'policy.json').write_text(json.dumps(policy))
 env.update(YX_C02S_PIPE=pipe,YX_C02S_POLICY=str(directory/'policy.json'),YX_C02S_STOP=str(directory/'stop'),YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_C02P_ISOLATED='1',YX_C02S_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02S_ANCHOR=str(directory/'installation.json'),YX_C02S_REGISTRY=str(directory/'registry.json'),YX_C02S_BINDING=str(directory/'binding.json'),YX_C02S_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 shutil.copy2(REPO/'tools/gpu_filter_identity.effect',directory/'input.effect');shutil.copy2(REPO/'tools/gpu_settings_gain.effect',directory/'gain.effect');env.update(YX_C02C_INPUT_EFFECT=str(directory/'input.effect'),YX_C02C_GAIN_EFFECT=str(directory/'gain.effect'))
 binding=load(directory/'binding.json');message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id='saved_A',requested_binding=binding,input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload=dict(a=50,b=0));query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=binding,expected_request_hash=request.semantic_hash(message))
 (directory/'original-request.json').write_bytes(canonical(message));phases=[]
 def launch(name,read_only,completion_pin='',expected_reason=None,completion_path=None):
  target=directory/name;target.mkdir();completion_path=completion_path or directory/'completion.json';local=dict(env);policy.update(read_only=read_only,completion_pin=completion_pin);(target/'policy.json').write_bytes(canonical(policy));local.update(YX_C02S_PIPE='\\\\.\\pipe\\yx-c02-save-'+str(uuid.uuid4()),YX_C02S_POLICY=str(target/'policy.json'),YX_C02S_STOP=str(target/'stop'),YX_C02C_OUTPUT=str(target),YX_C02S_LOG=str(target/'events.json'),YX_C02P_COMPLETION=str(completion_path))
  if completion_path.exists():shutil.copy2(completion_path,target/'completion-at-start.bin')
  (target/'injection.json').write_bytes(canonical(dict(exists=completion_path.exists(),completion_path=str(completion_path),completion_pin=completion_pin,expected_reason=expected_reason)))
  process=subprocess.Popen(command,cwd=host/'bin/64bit',env=local,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);server=win.process_identity(process.pid);(target/'server.json').write_bytes(canonical(server));client=None;transcript=[];hellos=[]
  def send(case,m,reason):
   raw,reply=client.send_json(request.encode(m));transcript.append(dict(case=case,raw=raw,reply=reply));assert reply['reason']==reason,(name,case,reply);assert reply['capture_ok'];return reply
  try:
   client=Client(local['YX_C02S_PIPE'],server);hellos.append(client.hello)
   if not read_only:
    assert not client.hello['write_permit'];client.close();client=Client(local['YX_C02S_PIPE'],server);hellos.append(client.hello);assert client.hello['write_permit'];r=send('execute',message,'executed');assert r['updates']==1 and r['receipt']['persistence_status']=='unconfirmed';send('query_before_save',query,'known_receipt')
   else:
    assert not client.hello['write_permit'];expected=expected_reason or ('save_confirmed_process_restart' if completion_pin else 'saved_candidate');r=send('query_after_restart',query,expected);assert r['updates']==0 and r['receipt']['result_revision']==r['observed_revision']==1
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
  meta=dict(name=name,pid=process.pid,exit_code=code,read_only=read_only,updates=updates,completion_pin=completion_pin,expected_reason=expected_reason,completion_path=str(completion_path));(target/'phase.json').write_bytes(canonical(meta));phases.append(meta);print(f'publication_phase: obs={a.version}, phase={name}, updates={updates}, normal_exit=True',flush=True);return meta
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
 proof=load(directory/'completion.json');proof_bytes=(directory/'completion.json').read_bytes();attempts=[]
 cases=[('before_open',errno.ENOSPC),('prefix_written',errno.ENOSPC),('record_closed',errno.EIO),('published',errno.EIO)]
 for stage,error_number in cases:
  attempt_root=directory/('attempt_'+stage);attempt_root.mkdir();shutil.copy2(directory/'ticket.json',attempt_root/'ticket.json')
  for name in artifact_names:
   dst=attempt_root/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(directory/name,dst)
  attempt=NativeCommandSaveService(attempt_root,ticket_pin=pin);path=attempt_root/'completion.json';seen=[]
  bad=copy.deepcopy(query);bad['expected_request_hash']='0'*64
  try:attempt.confirm(bad,session_can_confirm=True,fault=lambda point:seen.append(point))
  except ValueError:pass
  else:raise AssertionError('invalid proof reclassified')
  assert not seen and not path.exists()
  def inject(point):
   seen.append(point)
   if point==stage:raise OSError(error_number,'trusted publication fault at '+stage)
  failed=attempt.confirm(query,session_can_confirm=True,fault=inject);assert seen[-1]==stage and failed['status']=='unknown' and failed['execution']=='saved_command_observed' and failed['result']==proof['result'] and failed['reason']=='completion_record_unavailable' and not failed['may_replay'] and failed['write_gate']=='blocked' and failed['publication_error']['errno']==error_number
  files=list(attempt_root.glob('completion*.tmp'));temps=[]
  for i,file in enumerate(files):
   data=file.read_bytes();snapshot=attempt_root/f'orphan-at-error-{i}.bin';snapshot.write_bytes(data);temps.append(dict(name=file.name,size=len(data),sha256=digest(file),snapshot=snapshot.name))
  exists=path.exists();assert exists==(stage=='published')
  if exists:assert path.read_bytes()==proof_bytes;shutil.copy2(path,attempt_root/'completion-at-error.bin')
  observed=attempt.inspect(query);assert observed['status']==('save_confirmed_process_restart' if exists else 'unknown') and observed['execution']=='saved_command_observed' and observed['result']==proof['result']
  expected='save_confirmed_process_restart' if exists else 'saved_candidate';launch('error_'+stage,True,completion_pin,expected,path)
  retried=attempt.confirm(query,session_can_confirm=True);assert retried['status']=='save_confirmed_process_restart' and path.read_bytes()==proof_bytes
  launch('retry_'+stage,True,completion_pin,'save_confirmed_process_restart',path)
  assert all((attempt_root/item['name']).exists() and digest(attempt_root/item['name'])==item['sha256'] for item in temps)
  attempts.append(dict(stage=stage,errno=error_number,seen=seen,failed=failed,observed=observed,retried=retried,final_existed_at_error=exists,temporaries=temps,invalid_proof_rejected_before_publication=True))
 (directory/'attempt-reports.json').write_bytes(canonical(attempts));assert (directory/'completion.json').read_bytes()==proof_bytes
 assert all(Path(f).exists() and digest(Path(f))==h for f,h in existing.items())
 (directory/'reports.json').write_bytes(canonical(dict(before=before,confirmed=confirmed,ticket_pin=pin,completion_pin=completion_pin)))
 sources=['c02_saved_command_gpu_probe.cpp','c02_frontend_gpu_render.inc','c02_saved_request_ledger.inc','c02_frontend_command_journal.inc','c02_saved_command_pipe.inc','c02_native_command_client.py','c02_native_session_client.py','windows_pipe_identity.py','native_command_save_service.py','native_command_completion_fault_service.py','native_command_publication_attempt_service.py','restore_recovery_service.py','run_c02_publication_failure_probe.py','build_c02_saved_command_gpu_probe.ps1']
 result=dict(table_sha256=digest(REPO/'review/c02-publication-failure-acceptance-v0-lab.csv'),version=a.version,phases=phases,actual_updates=1,existing_collections_unchanged=True,dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),effects={n:digest(REPO/'tools'/n) for n in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},sources={n:digest(REPO/'tools'/n) for n in sources},files={str(f.relative_to(directory)):digest(f) for f in directory.rglob('*') if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_bytes(canonical(result));print(f'publication_failure_run: obs={a.version}, publication_faults=4, native_processes=11, actual_updates=1, reader_updates=0, known_result_preserved=True, publication_retry_only=True, normal_exits=11')
if __name__=='__main__':main()
