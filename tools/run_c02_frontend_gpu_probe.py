"""Disposable real frontend context Adapter; never attaches to an existing OBS."""
import argparse,copy,csv,json,os,re,shutil,subprocess,uuid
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
 directory=ROOT/f'c02-frontend-gpu-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 scenes=host/'config/obs-studio/basic/scenes';existing={str(f):digest(f) for f in scenes.glob('*.json')}
 dll=ROOT/'c02-frontend-gpu.dll';deployed=host/('obs-plugins/64bit/c02-frontend-gpu.dll' if a.version=='30' else 'plugins/c02-frontend-gpu/c02-frontend-gpu.dll');deployed.parent.mkdir(exist_ok=True)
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
 env={k:v for k,v in os.environ.items() if not k.startswith(('YX_P4_','YX_C02C_'))}
 pixels=bytes(c for y in range(9) for x in range(17) for c in ((x*13+y*7)%256,(x*3+y*29)%256,(x*19+y*11)%256,255));(directory/'input.bin').write_bytes(pixels)
 env.update(YX_C02C_OUTPUT=str(directory),YX_C02C_PIXELS=str(directory/'input.bin'),YX_C02C_INPUT_EFFECT=str(REPO/'tools/gpu_filter_identity.effect'),YX_C02C_GAIN_EFFECT=str(REPO/'tools/gpu_settings_gain.effect'),YX_C02C_ISOLATED='1',YX_C02C_SCENES=str(scenes),YX_C02C_ACTIVE=str(active),YX_C02C_CLONE=str(clone),YX_C02C_A_NAME=fixture['name'],YX_C02C_B_NAME=other['name'],YX_C02C_ANCHOR=str(directory/'installation.json'),YX_C02C_REGISTRY=str(directory/'registry.json'),YX_C02C_BINDING=str(directory/'binding.json'),YX_C02C_LOG=str(directory/'events.json'))
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 command=list(map(str,[host/'bin/64bit/obs64.exe','--portable','--multi','--disable-updater','--disable-shutdown-check','--disable-missing-files-check','--profile','P4','--collection',fixture['name']]))
 process=subprocess.Popen(command,cwd=host/'bin/64bit',env=env,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:code=process.wait(timeout=40)
 except subprocess.TimeoutExpired:
  subprocess.run(['powershell','-NoProfile','-Command',f'$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; if($p){{$p.CloseMainWindow()}}'],check=True)
  raise
 assert code==0,code
 for f,name in [(active,'final-a.json'),(unknown,'final-b.json')]:shutil.copy2(f,directory/name)
 rows=events(directory/'events.json');assert rows and not any(r['kind']=='check_FAIL' for r in rows)
 checks=[r for r in rows if r['kind']=='check_pass'];table=REPO/'review/c02-frontend-gpu-acceptance-v0-lab.csv';expected={r['check']:int(r['expected_occurrences']) for r in csv.DictReader(table.open(encoding='utf-8'))};assert Counter(r['detail'] for r in checks)==expected
 assert all(r['pid']==process.pid for r in rows);assert Path(next(r['detail'] for r in rows if r['kind']=='loaded_binary')).resolve()==deployed.resolve();assert digest(deployed)==digest(dll)
 assert any(r['kind']=='summary' and r['updates']==2 and '0 failed' in r['detail'] for r in rows)
 assert rows[-1]['kind']=='module_unload' and not clone.exists()
 final=load(directory/'final-a.json');f=next(s for s in final['sources'] if s['id']=='scene')['filters'][0]
 assert f['settings']==dict(p4_filter_instance_id=product,lab_value=33,lab_revision=2)
 assert final['modules']['yx_c02_context']==fixture['modules']['yx_c02_context']
 assert 'yx_c02_context' not in load(directory/'final-b.json')['modules']
 assert all(Path(f).exists() and digest(Path(f))==h for f,h in existing.items())
 result=dict(pixel_profile_sha256=digest(REPO/'review/c02-frontend-gpu-pixels-v0-lab.json'),table_sha256=digest(table),version=a.version,pid=process.pid,exit_code=code,checks=len(checks),actual_updates=2,existing_collections_unchanged=True,effects={name:digest(REPO/'tools'/name) for name in ['gpu_filter_identity.effect','gpu_settings_gain.effect']},dll_sha256=digest(dll),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),frontend_dll_sha256=digest(host/'bin/64bit/obs-frontend-api.dll'),source_files={n:digest(REPO/'tools'/n) for n in ['c02_frontend_gpu_probe.cpp','c02_frontend_gpu_render.inc','build_c02_frontend_gpu_probe.ps1','run_c02_frontend_gpu_probe.py']},files={f.name:digest(f) for f in directory.iterdir() if f.is_file()},protected_existing=existing)
 (directory/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(f'c02_frontend_gpu: obs={a.version}, checks={len(checks)}, actual_updates=2, unknown_context_not_repaired=True, old_generation_rejected=True, existing_collections_unchanged=True, normal_exit=True')
if __name__=='__main__':main()
