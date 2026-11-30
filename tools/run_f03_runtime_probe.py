"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid,sys,time
import windows_pipe_identity as win
from f03_runtime_client import Client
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
 directory=ROOT/f'f03-runtime-cases-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'f03-runtime-gpu.dll';deployed=host/('obs-plugins/64bit/f03-runtime-gpu.dll' if a.version=='30' else 'plugins/f03-runtime-gpu/f03-runtime-gpu.dll');deployed.parent.mkdir(exist_ok=True)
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
 other_uuid=str(uuid.uuid4());fixture['sources'].append(dict(id='scene',versioned_id='scene',name='F03 Other Target',uuid=other_uuid,settings=dict(custom_size=True,cx=17,cy=9,id_counter=0,items=[]),filters=[]));fixture.setdefault('scene_order',[]).append({'name':'F03 Other Target'})
 other=copy.deepcopy(fixture);other['name']=f'C02-GpuB-{a.version}-{a.run}';other['modules']={};other_scene=next(x for x in other['sources'] if x['id']=='scene');other_scene['uuid']=str(uuid.uuid4());other_scene['filters']=[];other_input=next(x for x in other['sources'] if x['id']=='c02-gpu-input');other_input['uuid']=str(uuid.uuid4());other_scene['settings']['items'][0]['source_uuid']=other_input['uuid']
 active=scenes/f'C02GpuA{a.version}{a.run}.json';unknown=scenes/f'C02GpuB{a.version}{a.run}.json';clone=scenes/f'C02GpuClone{a.version}{a.run}.json'
 for f in (active,unknown,clone):assert not f.exists()
 active.write_text(json.dumps(fixture),encoding='utf-8');unknown.write_text(json.dumps(other),encoding='utf-8')
 for name,data in [('initial-a.json',fixture),('initial-b.json',other),('installation.json',dict(installation_id=installation)),('registry.json',dict(installation_id=installation,obs_context_id=context)),('binding.json',dict(installation_id=installation,obs_context_id=context,obs_source_uuid=source,filter_instance_id=product))]:(directory/name).write_text(json.dumps(data),encoding='utf-8')
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_','YX_C02B_','YX_C02S_','YX_C02J_','YX_C02P_','YX_C02H_','YX_C02V_','YX_C02Q_','YX_F03_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 pipe='\\\\.\\pipe\\yx-c02s-'+str(uuid.uuid4());input_hash=hashlib.sha256(canonical(dict(input_sha256=digest(directory/'input.bin'),input_effect=digest(REPO/'tools/gpu_filter_identity.effect'),gain_effect=digest(REPO/'tools/gpu_settings_gain.effect'),format='rgba8_srgb_17x9_opaque'))).hexdigest();policy=dict(expected_peer=win.process_identity(os.getpid()),grant_connection_ordinal=2,second_grant_connection_ordinal=4,input_semantics_hash=input_hash,input_source_uuid=input_uuid,other_scene_uuid=other_uuid,pause_request=0);(directory/'policy.json').write_text(json.dumps(policy))
 env.update(YX_C02S_PIPE=pipe,YX_C02S_POLICY=str(directory/'policy.json'),YX_C02S_STOP=str(directory/'stop'),YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_F03_ISOLATED='1',YX_C02S_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02S_ANCHOR=str(directory/'installation.json'),YX_C02S_REGISTRY=str(directory/'registry.json'),YX_C02S_BINDING=str(directory/'binding.json'),YX_C02S_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 shutil.copy2(REPO/'tools/gpu_filter_identity.effect',directory/'input.effect');shutil.copy2(REPO/'tools/gpu_settings_gain.effect',directory/'gain.effect');env.update(YX_C02C_INPUT_EFFECT=str(directory/'input.effect'),YX_C02C_GAIN_EFFECT=str(directory/'gain.effect'))
 binding=load(directory/'binding.json');message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id='saved_A',requested_binding=binding,input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload=dict(a=50,b=0));query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=binding,expected_request_hash=request.semantic_hash(message))

 (directory/'original-request.json').write_bytes(canonical(message));phases=[]
 from concurrent.futures import ThreadPoolExecutor
 import ctypes
 def wait_file(path):
  end=time.monotonic()+5
  while time.monotonic()<end:
   if path.exists():return
   time.sleep(.01)
  raise TimeoutError(str(path))
 for case in ('normal','target','input','read_failure'):
  active.write_text(json.dumps(fixture),encoding='utf-8');target=directory/case;target.mkdir();local=dict(env);phase_policy=dict(policy,pause_request=1 if case in ('target','input') else 0,read_only=False,completion_pin='',response_fault='');(target/'policy.json').write_bytes(canonical(phase_policy));local.update(YX_C02S_POLICY=str(target/'policy.json'),YX_C02S_PIPE='\\\\.\\pipe\\yx-f03-'+str(uuid.uuid4()),YX_C02S_STOP=str(target/'stop'),YX_C02C_OUTPUT=str(target),YX_C02S_LOG=str(target/'events.json'),YX_C02P_COMPLETION=str(target/'absent-completion.json'))
  process=subprocess.Popen(command,cwd=host/'bin/64bit',env=local,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);server=win.process_identity(process.pid);(target/'server.json').write_bytes(canonical(server));client=None;transcript=[];hellos=[];details={};lock=None
  def connect():
   c=Client(local['YX_C02S_PIPE'],server,expected_binding=binding,expected_input_hash=input_hash);hellos.append(copy.deepcopy(c.hello));return c
  def send(label,m,reason):
   m=copy.deepcopy(m);m['request_id']=str(uuid.uuid4());raw,r=client.send_json(request.encode(m));transcript.append(dict(case=label,raw=raw,raw_response=client.last_raw,reply=r,normalized=copy.deepcopy(client.last_normalized)));assert r['reason']==reason,(case,label,r);return r
  try:
   client=connect();assert not client.hello['write_permit'];client.close();client=connect();assert client.hello['write_permit']
   if case in ('target','input'):
    with ThreadPoolExecutor(max_workers=1) as pool:
     future=pool.submit(send,'pending_old_request',message,'target_changed' if case=='target' else 'write_revoked');wait_file(target/'queued-1');queued=json.loads((target/'queued-1').read_text());assert queued['requested_binding']==message['requested_binding'] and request.semantic_hash(queued)==request.semantic_hash(message)
     (target/('apply-'+case)).write_text('trusted host transition');wait_file(target/(case+'-applied'));details['transition']=(target/(case+'-applied')).read_text()
     if case=='input':
      (target/'restore').write_text('restore identical input before dequeue');wait_file(target/'restored');details['aba_before_dequeue']=True
     (target/'resume').write_text('owner may dequeue');r=future.result(timeout=10)
    assert r['updates']==0 and client.last_normalized['outcome']=='rejected' and client.last_normalized['result'] is None and (client.last_normalized['observed'] is None if case=='target' else client.last_normalized['observed']['revision']==0) and not client.gate.failed
    (target/'restore').write_text('trusted host restore scope');wait_file(target/'restored');details['restored']=(target/'restored').read_text();send('unexecuted_command_query',query,'not_found')
    m=copy.deepcopy(message);m['command_id']='blocked_after_restore';r=send('new_write_after_restore',m,'write_revoked');assert r['observed_revision']==0 and r['observed_value']==0 and not r['write_permit']
   else:
    r=send('execute_A',message,'executed');assert r['updates']==1 and r['observed_revision']==1;send('known_A_before_failure',query,'known_receipt')
    if case=='read_failure':
     lock=win.create_file(str(directory/'registry.json'),0x80000000,0,None,3,0,None);assert lock!=win.INVALID
     probe=win.create_file(str(directory/'registry.json'),0x80000000,7,None,3,0,None);err=ctypes.get_last_error()
     if probe!=win.INVALID:win.close(probe)
     details['exclusive_lock']=dict(probe_invalid=probe==win.INVALID,error=err);assert probe==win.INVALID and err==32
     try:
      r=send('query_during_real_read_failure',query,'known_receipt');m=client.last_normalized;assert not r['observation_available'] and m['observed'] is None and m['outcome']=='accepted' and m['result']['revision']==1 and not r['write_permit'] and not client.gate.failed
     finally:win.close(lock);lock=None
     r=send('query_after_read_recovery',query,'known_receipt');assert r['observed_revision']==1 and r['observed_value']==11 and not r['write_permit']
    m=copy.deepcopy(message);m.update(command_id='new_B',expected_revision=1,payload=dict(a=25,b=0));send('new_write_blocked',m,'write_revoked' if case=='read_failure' else 'blocked')
   for ordinal in (3,4):
    client.close();client=connect();assert not client.hello['write_permit'];m=copy.deepcopy(message);m.update(command_id='reconnect_blocked_'+str(ordinal),expected_revision=0 if case in ('target','input') else 1)
    send('reconnect_write_'+str(ordinal),m,'write_revoked' if case!='normal' else 'blocked')
  finally:
   if lock is not None:win.close(lock)
   if client:client.close()
   (target/'resume').write_text('cleanup release pause');(target/'stop').write_text('trusted host stop')
   (target/'transcript.json').write_bytes(canonical(transcript));(target/'hellos.json').write_bytes(canonical(hellos));(target/'details.json').write_bytes(canonical(details))
   try:code=process.wait(timeout=40)
   except subprocess.TimeoutExpired:
    subprocess.run(['powershell','-NoProfile','-Command',f'$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; if($p){{$p.CloseMainWindow()}}'],check=True);raise
  assert code==0;shutil.copy2(active,target/'final.json');rows=events(target/'events.json');assert rows[-1]['kind']=='module_unload' and not any(x['kind']=='check_FAIL' for x in rows)
  updates=0 if case in ('target','input') else 1;assert all(x['updates']==updates for x in rows if x['kind']=='summary');phase=dict(name=case,pid=process.pid,exit_code=code,updates=updates);phases.append(phase);print(f'f03_case: obs={a.version}, case={case}, updates={updates}, normal_exit=True',flush=True)
 assert all(Path(p).exists() and digest(Path(p))==h for p,h in existing.items())
 sources=['f03_runtime_gpu_probe.cpp','f03_runtime_control.inc','f03_runtime_ledger.inc','f03_runtime_pipe.inc','f03_runtime_client.py','f03_runtime_response_codec.py','c02_frontend_gpu_render.inc','c02_historical_command_journal.inc','command_request_codec.py','command_result_codec.py','c02_native_command_client.py','c02_native_session_client.py','windows_pipe_identity.py','run_f03_runtime_probe.py','build_f03_runtime_gpu_probe.ps1']
 result=dict(version=a.version,phases=phases,actual_updates=2,dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),sources={p:digest(REPO/'tools'/p) for p in sources},effects={p:digest(REPO/'tools'/p) for p in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},files={str(f.relative_to(directory)):digest(f) for f in directory.rglob('*') if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_bytes(canonical(result));print(f'f03_run: obs={a.version}, actual_inflight_target=1, actual_input_replacement=1, actual_read_failure=1, automatic_regrant=0, normal_exits=4')
if __name__=='__main__':main()
