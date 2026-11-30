"""Save actual OBS graph, terminate worker, load in a fresh worker, compare pixels."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1]
PROFILE=REPO/'tests/reference/gpu-settings-persistence-profile.v0.json'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all');a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);cases=[c for c in profile['cases'] if a.case in ('all',c['id'])];assert cases
 directory=ROOT/f'gpu-settings-persistence-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-settings-persistence-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for c in cases:
  target=directory/c['id'];target.mkdir();raw=fixture_pixels(c);(target/'input-a.bin').write_bytes(raw);(target/'input-b.bin').write_bytes(raw)
  snapshot=target/'saved.json';phases={}
  for phase in ['save','load']:
   used=snapshot
   if phase=='load' and not c['identity']:
    altered=load(snapshot);altered['filters'][0]['settings']['lab_gain']=1;used=target/'tampered.json';used.write_text(json.dumps(altered),encoding='utf-8')
   command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,target/'input-a.bin',target/'input-b.bin',target/phase,c['width'],c['height'],c['format'],int(c['custom']),int(c['source_srgb']),int(c['filter_srgb']),int(c['allow_direct']),c['filters'],0,1,c['target'],phase,used]))
   worker=subprocess.Popen(command,cwd=host/'bin/64bit',stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   try:out,err=worker.communicate(timeout=30)
   except subprocess.TimeoutExpired:
    worker.kill();out,err=worker.communicate();(target/f'{phase}-stdout.txt').write_bytes(out);(target/f'{phase}-stderr.txt').write_bytes(err);raise
   (target/f'{phase}-stdout.txt').write_bytes(out);(target/f'{phase}-stderr.txt').write_bytes(err)
   assert worker.returncode==0,f'{c["id"]} {phase}: exit={worker.returncode}; inspect {target}'
   native=json.loads(next(l for l in out.decode(errors='replace').splitlines() if l.startswith('{"runtime":')))
   assert native['pid']==worker.pid and native['loaded']==(phase=='load') and native['destroyed_all']
   assert native['runtime'].startswith('30.0.0' if a.version=='30' else '33.0.3')
   assert native['parameter_commands']==(0 if phase=='load' else c['target'])
   assert native['source_creations']==1 and native['filter_creations']==c['filters']
   phases[phase]=dict(metadata=native,pid=worker.pid,returncode=worker.returncode)
  assert phases['save']['pid']!=phases['load']['pid']
  step=profile['steps'][c['target']];before=(target/f'save-{c["target"]}-first.bin').read_bytes();after=(target/f'load-{c["target"]}-first.bin').read_bytes()
  assert before==(target/f'save-{c["target"]}-repeat.bin').read_bytes() and after==(target/f'load-{c["target"]}-repeat.bin').read_bytes()
  reference=expected_pixels(raw,c,step);pre=errors(reference,before,c['format']);post=errors(reference,after,c['format'])
  assert pre['rgb']<=c['max_rgb'] and pre['alpha']==0
  same=before==after
  if c['identity']:assert same and post['rgb']<=c['max_rgb'] and post['alpha']==0
  else:assert not same and post['rgb']>=profile['negative_min_rgb_error']
  frame=phases['load']['metadata']['frames'][0]
  assert len(phases['load']['metadata']['frames'])==(1 if step['enabled'] else 2) and frame['index']==c['target'] and frame['enabled']==step['enabled']
  for j,state in enumerate(frame['settings']):
   assert state['revision']==state['settings_revision']==step['revision'] and state['updates']==1
   wanted=step['gains'][j] if c['identity'] else 1
   assert state['gain']==state['settings_gain']==wanted and state['gain_user_value']==step['user_value']
  reenabled_error=None
  if not step['enabled']:
   extra=phases['load']['metadata']['frames'][1];assert extra['reenabled'] and extra['enabled']
   assert all(s['updates']==1 for s in extra['settings'])
   reenabled=(target/'load-reenabled-first.bin').read_bytes();assert reenabled==(target/'load-reenabled-repeat.bin').read_bytes()
   reenabled_error=errors(expected_pixels(raw,c,dict(step,enabled=True)),reenabled,c['format'])
   assert reenabled_error['rgb']<=c['max_rgb'] and reenabled_error['alpha']==0
  rows.append(dict(reenabled_error=reenabled_error,case=c,phases=phases,before_error=pre,after_error=post,pixels_identical=same,files={p.name:digest(p) for p in target.iterdir() if p.is_file()}))
  print(f'persistence_case: obs={a.version}, case={c["id"]}, fresh_process=True, load_parameter_commands=0, pixels_identical={same}, negative_detected={not c["identity"]}',flush=True)
 assert ph==digest(PROFILE)
 (directory/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),shader_sha256=digest(shader),input_shader_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll')),indent=2),encoding='utf-8')
 print(f'persistence_summary: obs={a.version}, positive={sum(r["case"]["identity"] for r in rows)}, negative={sum(not r["case"]["identity"] for r in rows)}, workers={len(rows)*2}, load_parameter_commands=0, obs64_launched=0',flush=True)
if __name__=='__main__':main()
