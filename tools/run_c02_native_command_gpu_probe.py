"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid,sys,time
import windows_pipe_identity as win
from c02_native_command_client import Client
import command_request_codec as request
import hashlib
from restore_recovery_service import canonical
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
 directory=ROOT/f'c02-native-command-gpu-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'c02-native-command-gpu.dll';deployed=host/('obs-plugins/64bit/c02-native-command-gpu.dll' if a.version=='30' else 'plugins/c02-native-command-gpu/c02-native-command-gpu.dll');deployed.parent.mkdir(exist_ok=True)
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
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_','YX_C02B_','YX_C02S_','YX_C02J_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 pipe='\\\\.\\pipe\\yx-c02s-'+str(uuid.uuid4());input_hash=hashlib.sha256(canonical(dict(input_sha256=digest(directory/'input.bin'),input_effect=digest(REPO/'tools/gpu_filter_identity.effect'),gain_effect=digest(REPO/'tools/gpu_settings_gain.effect'),format='rgba8_srgb_17x9_opaque'))).hexdigest();policy=dict(expected_peer=win.process_identity(os.getpid()),grant_connection_ordinal=2,second_grant_connection_ordinal=4,input_semantics_hash=input_hash);(directory/'policy.json').write_text(json.dumps(policy))
 env.update(YX_C02S_PIPE=pipe,YX_C02S_POLICY=str(directory/'policy.json'),YX_C02S_STOP=str(directory/'stop'),YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_C02J_ISOLATED='1',YX_C02S_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02S_ANCHOR=str(directory/'installation.json'),YX_C02S_REGISTRY=str(directory/'registry.json'),YX_C02S_BINDING=str(directory/'binding.json'),YX_C02S_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 process=subprocess.Popen(command,cwd=host/'bin/64bit',env=env,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 server=win.process_identity(process.pid);(directory/'server.json').write_text(json.dumps(server));transcript=[];client=None
 try:
  binding=load(directory/'binding.json')
  def submit(command,a,revision=0):return dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id=command,requested_binding=copy.deepcopy(binding),input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=revision,action='set_scratch',payload=dict(a=a,b=0))
  A=submit('color_A',50);B=submit('color_B',25,1)
  def query(m,command=None,hash_value=None):return dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=command or m['command_id'],requested_binding=copy.deepcopy(binding),expected_request_hash=hash_value or request.semantic_hash(m))
  def connect(label):
   c=Client(pipe,server);transcript.append(dict(kind=label,value=c.hello,security=c.security));return c
  def send(case,m,expected,updates,**kwargs):
   raw=m if isinstance(m,bytes) else json.dumps(m).encode();packet,reply=client.send_json(raw,**kwargs);transcript.append(dict(case=case,raw=packet,request_raw=raw.hex(),reply=reply));assert reply['reason']==expected,(case,reply);assert reply['updates']==updates and reply['capture_ok'];return reply
  client=connect('hello1');assert not client.hello['write_permit']
  send('default_blocked',submit('no_permit',0),'blocked',0)
  duplicate=json.dumps(submit('duplicate_key',0)).replace('"a": 0','"a": 0, "\\u0061": 50').encode();send('escaped_duplicate_key',duplicate,'invalid_request',0)
  m=submit('bool_payload',0);m['payload']['a']=True;send('bool_not_integer',m,'invalid_request',0)
  m=submit('float_revision',0);m['expected_revision']=0.0;send('float_not_integer',m,'invalid_request',0)
  m=submit('self_grant',0);m['can_write']=True;send('extra_authority_field',m,'invalid_request',0)
  send('invalid_utf8',b'{"bad":"\xff"}','invalid_request',0)
  m=submit('foreign_binding',0);m['requested_binding']['filter_instance_id']=str(uuid.uuid4());send('wrong_binding',m,'binding_mismatch',0)
  ghost=submit('ghost_initial',100);send('no_receipt_from_equal_state',query(ghost),'not_found',0)
  client.close();client=None
  intruder=subprocess.run([sys.executable,'-B',str(REPO/'tools/c02_native_session_client.py'),'--pipe',pipe,'--server',str(directory/'server.json'),'--out',str(directory/'intruder.json')],capture_output=True,timeout=15);(directory/'intruder-stderr.txt').write_bytes(intruder.stderr);assert intruder.returncode==0,intruder.stderr;assert load(directory/'intruder.json')['hello']['reason']=='peer_mismatch'
  client=connect('hello2');assert client.hello['write_permit'];send('execute_A',A,'executed',1)
  retry=copy.deepcopy(A);retry['request_id']=str(uuid.uuid4());raw=json.dumps(retry,sort_keys=True,indent=1).replace('"a": 50','"\\u0061": 50').replace('"expected_revision": 0','"expected_revision": -0').encode();r=send('semantic_retry_A',raw,'duplicate_receipt',1);assert r['receipt']['request_hash']==request.semantic_hash(A)
  m=copy.deepcopy(A);m['payload']['a']=25;send('same_id_different_semantics',m,'command_conflict',1)
  send('query_wrong_fingerprint',query(A,hash_value='0'*64),'command_conflict',1);client.close();client=None
  client=connect('hello3');assert not client.hello['write_permit'];r=send('reconnect_retry_A',A,'duplicate_receipt',1);assert r['receipt']['result_revision']==1
  send('readonly_query_A',query(A),'known_receipt',1);client.close();client=None
  client=connect('hello4');assert client.hello['write_permit'];old_session=client.hello['connection_session_id'];send('execute_B',B,'executed',2);client.close();client=None
  client=connect('hello5');assert not client.hello['write_permit'];r=send('historical_A_newer_observation',query(A),'known_receipt',2);assert r['receipt']['result_revision']==1 and r['observed_revision']==2
  send('no_receipt_from_matching_B',query(B,command='ghost_B'),'not_found',2)
  send('new_command_still_blocked',submit('blocked_C',0,2),'blocked',2)
  send('readonly_query_B',query(B),'known_receipt',2)
  send('old_connection_rejected',query(B),'stale_session',2,session=old_session)

  send('trailing_bytes',json.dumps(query(B)).encode()+b'x','invalid_request',2)
  bad=json.dumps(query(B)).replace('"schema"','"\\uD800"').encode();send('surrogate_key',bad,'invalid_request',2)
  bad=json.dumps(submit('nested_duplicate',0,2)).replace('"a": 0','"a": 0, "a": 25').encode();send('nested_duplicate',bad,'invalid_request',2)
  m=submit('negative_revision',0,2);m['expected_revision']=-1;send('negative_revision',m,'invalid_request',2)
  m=submit('integer_overflow',0,2);m['expected_revision']=2**63;send('integer_overflow',m,'invalid_request',2)
  m=submit('nonfinite',0,2);m['expected_revision']=float('nan');send('nonfinite_number',m,'invalid_request',2)
  send('depth_bound',b'{"x":'*12+b'0'+b'}'*12,'invalid_request',2)
  bad=json.dumps(submit('exponent',0,2)).replace('"a": 0','"a": 1e1').encode();send('exponent_not_integer',bad,'invalid_request',2)
  m=submit('array_payload',0,2);m['payload']=[];send('array_payload',m,'invalid_request',2)
  m=submit('input_mismatch',0,2);m['input_semantics_hash']='0'*64;send('input_mismatch',m,'input_or_compatibility',2)
  m=submit('unsupported_restore',0,2);m['action']='restore_scratch';m['payload']=dict(target_resource_id=str(uuid.uuid4()),protection_resource_id=str(uuid.uuid4()),target_sha256='a'*64,protection_sha256='b'*64);send('unsupported_restore',m,'unsupported_action',2)

 finally:
  if client:client.close()
  (directory/'transcript.json').write_text(json.dumps(transcript,indent=2));(directory/'stop').write_text('trusted test launcher stop')
  try:code=process.wait(timeout=40)
  except subprocess.TimeoutExpired:
   subprocess.run(['powershell','-NoProfile','-Command',f'$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; if($p){{$p.CloseMainWindow()}}'],check=True);raise
 assert code==0,code
 for f,name in [(active,'final-a.json'),(unknown,'final-b.json')]:shutil.copy2(f,directory/name)
 rows=events(directory/'events.json');assert rows and not any(r['kind']=='check_FAIL' for r in rows)
 checks=[r for r in rows if r['kind']=='check_pass'];assert len(checks)==32
 assert rows[-1]['kind']=='module_unload'
 assert sum(r['kind']=='peer_verified' for r in rows)==5 and sum(r['kind']=='peer_rejected' for r in rows)==1
 final=load(directory/'final-a.json');f=next(s for s in final['sources'] if s['id']=='scene')['filters'][0];assert f['settings']==dict(p4_filter_instance_id=product,lab_value=33,lab_revision=2)
 table=REPO/'review/c02-native-command-acceptance-v0-lab.csv'
 assert all(Path(f).exists() and digest(Path(f))==h for f,h in existing.items())
 result=dict(pixel_profile_sha256=digest(REPO/'review/c02-native-command-gpu-pixels-v0-lab.json'),table_sha256=digest(table),version=a.version,pid=process.pid,exit_code=code,checks=len(checks),actual_updates=2,existing_collections_unchanged=True,effects={name:digest(REPO/'tools'/name) for name in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),source_files={n:digest(REPO/'tools'/n) for n in ['c02_native_command_gpu_probe.cpp','c02_frontend_gpu_render.inc','c02_native_command_pipe.inc','c02_strict_request_ledger.inc','c02_native_command_client.py','command_request_codec.py','c02_native_session_client.py','windows_pipe_identity.py','build_c02_native_command_gpu_probe.ps1','run_c02_native_command_gpu_probe.py']},files={f.name:digest(f) for f in directory.iterdir() if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(f'native_command_run: obs={a.version}, requests=31, actual_updates=2, verified_sessions=5, foreign_process_rejected=1, pixel_captures=32, normal_exit=True')
if __name__=='__main__':main()
