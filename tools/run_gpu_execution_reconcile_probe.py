"""Fault-inject the lab GPU bridge; execution conclusions use receipts, never oracles."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import uuid
import command_request_codec as request
from command_result_codec import decode
from isolated_command_server import IsolatedCommandServer
from gpu_execution_reconciliation import reconcile
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
from run_gpu_admission_gate_probe import wait
REPO=Path(__file__).resolve().parents[1];PROFILE=REPO/'tests/reference/gpu-execution-reconciliation-profile.v0.json'
def publish(path,ticket):
 temp=path.with_suffix('.tmp');temp.write_text(json.dumps(ticket),encoding='utf-8');temp.replace(path)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all');a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);cases=[c for c in profile['cases'] if a.case in ('all',c['id'])];assert cases
 directory=ROOT/f'gpu-execution-reconcile-{a.version}-{a.run}';directory.mkdir(exist_ok=False);host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-execution-reconcile-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for fmt in profile['formats']:
  for case in cases:
   target=directory/(fmt['id']+'-'+case['id']);target.mkdir();raw=fixture_pixels(fmt);(target/'a.bin').write_bytes(raw);(target/'b.bin').write_bytes(raw);prefix=target/'out'
   command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,target/'a.bin',target/'b.bin',prefix,fmt['width'],fmt['height'],fmt['format'],int(fmt['custom']),int(fmt['source_srgb']),int(fmt['filter_srgb']),int(fmt['allow_direct']),1,0,1,case['fault']]))
   out=(target/'stdout.txt').open('wb');err=(target/'stderr.txt').open('wb');worker=subprocess.Popen(command,cwd=host/'bin/64bit',stdout=out,stderr=err)
   try:
    baseline=wait(target/'out-hello.json',worker);assert baseline['pid']==worker.pid
    message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id='edit-half',requested_binding=baseline['binding'],input_semantics_hash='a'*64,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
    server=IsolatedCommandServer(binding=baseline['binding'],input_semantics_hash='a'*64,initial={'a':100,'b':0});admission=decode(server.dispatch(request.encode(message),session_can_read=True,session_can_write=True));assert admission['outcome']=='accepted'
    semantic=request.semantic_hash(message);publish(target/'out-request-1.json',dict(request=message,semantic_hash=semantic,attempt_apply=True,trusted_can_read=True,trusted_can_write=True))
    wait(target/'out-fault-ready.json',worker) # Test barrier only; its oracle fields NEVER enter reconcile().
    if case['fault'] in (5,6):assert worker.wait(timeout=10)==77;ack=None
    elif case['fault'] in (0,1,4):
     wait_path=target/'out-response-1.json'
     # Malformed-ack injection is intentionally not decoded by wait().
     import time
     deadline=time.monotonic()+5
     while not wait_path.exists():assert time.monotonic()<deadline;time.sleep(.005)
     ack=wait_path.read_text()
    else:ack=None
    reports=[reconcile(ack,message=message,pid=worker.pid,index=1,baseline=baseline)];queries=[]
    for index in range(2,2+case['queries']):
     q=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=baseline['binding'],expected_request_hash='b'*64 if case.get('bad_first_query') and index==2 else semantic)
     before=server.inspect();admission_query=decode(server.dispatch(request.encode(q),session_can_read=True,session_can_write=False));assert before==server.inspect()
     ticket=dict(request=q,attempt_apply=False,trusted_can_read=True,trusted_can_write=False);publish(target/f'out-request-{index}.json',ticket)
     native=wait(target/f'out-response-{index}.json',worker);response_raw=(target/f'out-response-{index}.json').read_text()
     report=reconcile(response_raw,message=message,pid=worker.pid,index=index,baseline=baseline);reports.append(report);queries.append(dict(index=index,message=q,admission_response=admission_query,native=native,report=report))
    if case['queries']:assert worker.wait(timeout=10)==0
    assert reports[-1]['execution']==case['final']
    assert all(r['write_gate']=='blocked' and r['may_replay'] is False and r['persistence']=='unverified' for r in reports)
    if case['fault'] in (2,3,4,5,6,7):assert reports[0]['execution']=='unknown'
    if case.get('bad_first_query'):assert reports[1]['execution']=='unknown' and reports[2]['execution']=='observed_applied'
    oracle=load(target/'out-fault-ready.json');expected_updates=0 if case['fault'] in (1,6,7) else 1
    assert oracle['update_calls']==oracle['revision']==expected_updates and oracle['gain']==(1 if not expected_updates else .5)
    pixels=[];previous=None
    for index in range(0,2+case['queries']):
     actual=(target/f'out-{index}-first.bin').read_bytes();assert actual==(target/f'out-{index}-repeat.bin').read_bytes()
     gain=1 if index==0 or not expected_updates else .5;measurement=errors(expected_pixels(raw,fmt,dict(gains=[gain],enabled=True)),actual,fmt['format']);assert measurement['rgb']<=fmt['max_rgb'] and measurement['alpha']==0
     if index>=2:assert actual==previous
     previous=actual;pixels.append(measurement)
    for q in queries:
     n=q['native'];assert n['applied'] is False and n['update_calls']==expected_updates and n['settings'][0]['updates']==1+expected_updates
    rows.append(dict(case=case,format=fmt,pid=worker.pid,returncode=worker.returncode,baseline=baseline,message=message,admission_response=admission,server_after=server.inspect(),initial_ack=ack,reports=reports,queries=queries,pixels=pixels,oracle=oracle,files={p.name:digest(p) for p in target.iterdir() if p.is_file()}))
    print(f'gpu_reconcile_case: obs={a.version}, format={fmt["id"]}, case={case["id"]}, final={case["final"]}, queries={case["queries"]}, replay=0',flush=True)
   finally:
    if worker.poll() is None:worker.kill();worker.wait()
    out.close();err.close()
 assert ph==digest(PROFILE)
 sources=['gpu_execution_reconcile_probe.cpp','gpu_execution_reconciliation.py','run_gpu_execution_reconcile_probe.py','isolated_command_server.py','command_request_codec.py','command_result_codec.py']
 (directory/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),shader_sha256=digest(shader),input_shader_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),source_files={n:digest(REPO/'tools'/n) for n in sources}),indent=2),encoding='utf-8')
 print(f'gpu_reconcile_summary: obs={a.version}, cases={len(rows)}, readonly_queries={sum(len(r["queries"]) for r in rows)}, unknown={sum(r["reports"][-1]["execution"]=="unknown" for r in rows)}, replay=0, obs64_launched=0',flush=True)
if __name__=='__main__':main()
