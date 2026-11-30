"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid,sys,time
import windows_pipe_identity as win
from c02_native_session_client import Client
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
 directory=ROOT/f'c02-native-session-gpu-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'c02-native-session-gpu.dll';deployed=host/('obs-plugins/64bit/c02-native-session-gpu.dll' if a.version=='30' else 'plugins/c02-native-session-gpu/c02-native-session-gpu.dll');deployed.parent.mkdir(exist_ok=True)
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
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_','YX_C02B_','YX_C02S_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 pipe='\\\\.\\pipe\\yx-c02s-'+str(uuid.uuid4());policy=dict(expected_peer=win.process_identity(os.getpid()),grant_connection_ordinal=2);(directory/'policy.json').write_text(json.dumps(policy))
 env.update(YX_C02S_PIPE=pipe,YX_C02S_POLICY=str(directory/'policy.json'),YX_C02S_STOP=str(directory/'stop'),YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_C02S_ISOLATED='1',YX_C02S_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02S_ANCHOR=str(directory/'installation.json'),YX_C02S_REGISTRY=str(directory/'registry.json'),YX_C02S_BINDING=str(directory/'binding.json'),YX_C02S_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 process=subprocess.Popen(command,cwd=host/'bin/64bit',env=env,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 server=win.process_identity(process.pid);(directory/'server.json').write_text(json.dumps(server));transcript=[];client=None
 try:
  client=Client(pipe,server);first=client.hello;assert first['reason']=='hello' and not first['write_permit'];transcript.append(dict(kind='hello1',value=first,security=client.security))
  for case,kwargs,reason in [('default_blocked',{},'blocked'),('claims_cannot_arm',dict(flags=1),'invalid_frame'),('bad_magic',dict(magic=b'BADMAGIC'),'invalid_frame')]:
   raw,reply=client.send(**kwargs);assert reply['reason']==reason and reply['updates']==0;transcript.append(dict(case=case,raw=raw,reply=reply))
  client.close();client=None
  intruder=subprocess.run([sys.executable,'-B',str(REPO/'tools/c02_native_session_client.py'),'--pipe',pipe,'--server',str(directory/'server.json'),'--out',str(directory/'intruder.json')],capture_output=True,timeout=15);(directory/'intruder-stderr.txt').write_bytes(intruder.stderr);assert intruder.returncode==0,intruder.stderr;assert load(directory/'intruder.json')['hello']['reason']=='peer_mismatch'
  client=Client(pipe,server);second=client.hello;assert second['write_permit'] and second['connection_session_id']!=first['connection_session_id'];transcript.append(dict(kind='hello2',value=second))
  raw,reply=client.send(value=11);assert reply['reason']=='applied' and reply['updates']==1 and not reply['write_permit'];transcript.append(dict(case='native_registered_grant',raw=raw,reply=reply))
  raw,reply=client.send(revision=1,value=33);assert reply['reason']=='blocked' and reply['updates']==1;transcript.append(dict(case='one_use_consumed',raw=raw,reply=reply));client.close();client=None
  client=Client(pipe,server);third=client.hello;assert not third['write_permit'] and third['connection_session_id'] not in (first['connection_session_id'],second['connection_session_id']);transcript.append(dict(kind='hello3',value=third))
  for case,kwargs,reason in [('old_connection_lease',dict(session=second['connection_session_id'],revision=1),'stale_session'),('reconnect_no_grant',dict(revision=1),'blocked'),('query_cannot_arm',dict(operation=2,revision=1),'observation')]:
   raw,reply=client.send(**kwargs);assert reply['reason']==reason and reply['updates']==1 and not reply['write_permit'];transcript.append(dict(case=case,raw=raw,reply=reply))
 finally:
  if client:client.close()
  (directory/'transcript.json').write_text(json.dumps(transcript,indent=2));(directory/'stop').write_text('trusted test launcher stop')
  try:code=process.wait(timeout=40)
  except subprocess.TimeoutExpired:
   subprocess.run(['powershell','-NoProfile','-Command',f'$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; if($p){{$p.CloseMainWindow()}}'],check=True);raise
 assert code==0,code
 for f,name in [(active,'final-a.json'),(unknown,'final-b.json')]:shutil.copy2(f,directory/name)
 rows=events(directory/'events.json');assert rows and not any(r['kind']=='check_FAIL' for r in rows)
 checks=[r for r in rows if r['kind']=='check_pass'];assert len(checks)==9
 assert rows[-1]['kind']=='module_unload'
 assert sum(r['kind']=='peer_verified' for r in rows)==3 and sum(r['kind']=='peer_rejected' for r in rows)==1
 final=load(directory/'final-a.json');f=next(s for s in final['sources'] if s['id']=='scene')['filters'][0];assert f['settings']==dict(p4_filter_instance_id=product,lab_value=11,lab_revision=1)
 table=REPO/'review/c02-native-session-acceptance-v0-lab.csv'
 assert all(Path(f).exists() and digest(Path(f))==h for f,h in existing.items())
 result=dict(pixel_profile_sha256=digest(REPO/'review/c02-native-session-gpu-pixels-v0-lab.json'),table_sha256=digest(table),version=a.version,pid=process.pid,exit_code=code,checks=len(checks),actual_updates=1,existing_collections_unchanged=True,effects={name:digest(REPO/'tools'/name) for name in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),source_files={n:digest(REPO/'tools'/n) for n in ['c02_native_session_gpu_probe.cpp','c02_frontend_gpu_render.inc','c02_native_pipe_session.inc','c02_native_session_client.py','windows_pipe_identity.py','build_c02_native_session_gpu_probe.ps1','run_c02_native_session_gpu_probe.py']},files={f.name:digest(f) for f in directory.iterdir() if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(f'c02_native_session: obs={a.version}, frames=8, actual_updates=1, verified_sessions=3, foreign_process_rejected=1, reconnect_blocked=True, pixel_captures=9, normal_exit=True')
if __name__=='__main__':main()
