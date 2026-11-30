"""Existing scratch admission decisions bridged to a private GPU lab executor."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import time
import uuid
import command_request_codec as request
from command_result_codec import decode,ProtocolError
from isolated_command_server import IsolatedCommandServer
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1];PROFILE=REPO/'tests/reference/gpu-admission-gate-profile.v0.json'
def wait(path,worker):
 deadline=time.monotonic()+15
 while not path.exists():
  assert worker.poll() is None,f'worker exited {worker.returncode}'
  assert time.monotonic()<deadline,f'mailbox timeout {path}'
  time.sleep(.005)
 return load(path)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);directory=ROOT/f'gpu-admission-{a.version}-{a.run}';directory.mkdir(exist_ok=False)
 host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-admission-gate-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for case in profile['formats']:
  target=directory/case['id'];target.mkdir();raw=fixture_pixels(case);(target/'a.bin').write_bytes(raw);(target/'b.bin').write_bytes(raw);prefix=target/'out'
  command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,target/'a.bin',target/'b.bin',prefix,case['width'],case['height'],case['format'],int(case['custom']),int(case['source_srgb']),int(case['filter_srgb']),int(case['allow_direct']),1,0,1,0]))
  out=(target/'stdout.txt').open('wb');err=(target/'stderr.txt').open('wb');worker=subprocess.Popen(command,cwd=host/'bin/64bit',stdout=out,stderr=err)
  try:
   hello=wait(target/'out-hello.json',worker);binding=hello['binding'];assert hello['pid']==worker.pid
   server=IsolatedCommandServer(binding=binding,input_semantics_hash='a'*64,initial={'a':100,'b':0},revision=0)
   previous=(target/'out-0-first.bin').read_bytes();previous_updates=0;checks=[];remember={}
   for index,name in enumerate(profile['steps'],1):
    before=server.inspect();msg=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id=f'edit{index}',requested_binding=copy.deepcopy(binding),input_semantics_hash='a'*64,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=before['revision'],action='set_scratch',payload={'a':0,'b':0});read=write=True;force=False
    if name.startswith('wrong_') and name.split('wrong_')[1] in ['installation','context','source','filter']:
     key={'installation':'installation_id','context':'obs_context_id','source':'obs_source_uuid','filter':'filter_instance_id'}[name[6:]];msg['requested_binding'][key]=str(uuid.uuid4())
    elif name=='readonly':write=False
    elif name=='no_read':read=False
    elif name=='wrong_input':msg['input_semantics_hash']='b'*64
    elif name=='wrong_compatibility':msg['compatibility']['algorithm']='other-lab'
    elif name=='future_revision':msg['expected_revision']=1
    elif name in ['apply_half','apply_quarter','restore_identity']:msg['payload']['a']={'apply_half':50,'apply_quarter':25,'restore_identity':100}[name];remember[name]=copy.deepcopy(msg)
    elif name in ['duplicate_half','conflicting_command_id']:
     msg=copy.deepcopy(remember['apply_half']);msg['request_id']=str(uuid.uuid4())
     if name=='conflicting_command_id':msg['payload']['a']=25
    elif name in ['stale_zero','native_stale']:msg['expected_revision']=0;force=name=='native_stale'
    elif name=='stale_one':msg['expected_revision']=1
    elif name=='native_wrong_source':msg['requested_binding']['obs_source_uuid']=str(uuid.uuid4());force=True
    elif name=='native_readonly':write=False;force=True
    elif name=='query_quarter':
     original=remember['apply_quarter'];msg=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=original['command_id'],requested_binding=copy.deepcopy(binding),expected_request_hash=request.semantic_hash(original))
    encoded='{"schema":' if name=='malformed' else request.encode(msg)
    try:response=decode(server.dispatch(encoded,session_can_read=read,session_can_write=write));parse_rejected=False
    except ProtocolError:response=None;parse_rejected=True;assert name=='malformed'
    after=server.inspect();changed=after['mutation_count']>before['mutation_count'];assert changed==(index in profile['applied'])
    ticket=dict(request=msg if not parse_rejected else {},attempt_apply=changed or force,trusted_can_read=read,trusted_can_write=write)
    path=target/f'out-request-{index}.json';temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(ticket),encoding='utf-8');temporary.replace(path)
    native=wait(target/f'out-response-{index}.json',worker)
    assert native['applied']==changed and native['revision']==after['revision'] and native['update_calls']==after['mutation_count']
    if str(index) in profile['native_rejections']:assert native['reason']==profile['native_rejections'][str(index)]
    actual=(target/f'out-{index}-first.bin').read_bytes();assert actual==(target/f'out-{index}-repeat.bin').read_bytes()
    state=native['settings'][0];assert state['gain']==state['settings_gain']==after['state']['a']/100 and state['revision']==state['settings_revision']==after['revision'] and state['updates']==1+after['mutation_count']
    if not changed:assert actual==previous and native['update_calls']==previous_updates
    measure=errors(expected_pixels(raw,case,dict(gains=[after['state']['a']/100],enabled=True)),actual,case['format']);assert measure['rgb']<=case['max_rgb'] and measure['alpha']==0
    checks.append(dict(index=index,name=name,raw_request=encoded,message=msg,parse_rejected=parse_rejected,response=response,server_before=before,server_after=after,native=native,error=measure,unchanged=actual==previous))
    previous=actual;previous_updates=native['update_calls']
   assert worker.wait(timeout=10)==0
  finally:
   if worker.poll() is None:worker.kill();worker.wait()
   out.close();err.close()
  rows.append(dict(case=case,hello=hello,pid=worker.pid,returncode=worker.returncode,checks=checks,files={p.name:digest(p) for p in target.iterdir() if p.is_file()}))
  print(f'gpu_gate_case: obs={a.version}, case={case["id"]}, requests=21, updates=3, rejected_or_nonmutating=18, unchanged_pixels=True, native_bypass_rejections=3',flush=True)
 assert ph==digest(PROFILE)
 (directory/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),shader_sha256=digest(shader),input_shader_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),source_files={name:digest(REPO/'tools'/name) for name in ['isolated_command_server.py','command_request_codec.py','command_result_codec.py','run_gpu_admission_gate_probe.py','gpu_admission_gate_probe.cpp']}),indent=2),encoding='utf-8')
 print(f'gpu_gate_summary: obs={a.version}, formats=2, requests=42, updates=6, rejected_or_nonmutating=36, native_bypass_rejections=6, obs64_launched=0',flush=True)
if __name__=='__main__':main()
