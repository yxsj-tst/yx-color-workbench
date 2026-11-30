"""C02-S2a actual anchor/filter binding guard; frontend context remains a fixture."""
import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
import command_request_codec as request
from command_result_codec import ProtocolError
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
from run_gpu_admission_gate_probe import wait
from restore_recovery_service import canonical
REPO=Path(__file__).resolve().parents[1];TABLE=REPO/'review/c02-native-binding-acceptance-v0-lab.csv'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 cases=list(csv.DictReader(TABLE.open(encoding='utf-8')));assert len(cases)==10;table_sha=digest(TABLE)
 formats=load(REPO/'tests/reference/gpu-command-save-profile.v0.json')['formats'];folder=ROOT/f'c02-native-binding-{a.version}-{a.run}';folder.mkdir(exist_ok=False);host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'c02-native-binding-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for fmt in formats:
  root=folder/fmt['id'];root.mkdir();anchor=root/'installation.json';anchor_value=dict(installation_id=str(uuid.uuid4()));anchor.write_text(json.dumps(anchor_value));raw=fixture_pixels(fmt);(root/'a.bin').write_bytes(raw);(root/'b.bin').write_bytes(raw)
  context=dict(format=fmt['format'],width=fmt['width'],height=fmt['height'],input_sha256=digest(root/'a.bin'),effect_sha256=digest(shader));input_hash=hashlib.sha256(canonical(context)).hexdigest()
  cmd=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,root/'a.bin',root/'b.bin',root/'out',fmt['width'],fmt['height'],fmt['format'],int(fmt['custom']),int(fmt['source_srgb']),int(fmt['filter_srgb']),0,1,0,1,input_hash,anchor]))
  out=(root/'stdout.txt').open('wb');err=(root/'stderr.txt').open('wb');worker=subprocess.Popen(cmd,cwd=host/'bin/64bit',stdout=out,stderr=err)
  try:
   hello=wait(root/'out-hello.json',worker);assert hello['pid']==worker.pid;previous=hello;previous_pixels=(root/'out-0-first.bin').read_bytes();checks=[];positive=None
   for index,case in enumerate(cases,1):
    m=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id=case['id'],requested_binding=copy.deepcopy(hello['binding']),input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=previous['revision'],action='set_scratch',payload={'a':50 if index==1 else 0,'b':0})
    if index==2:anchor.unlink()
    elif index==3:anchor.write_text(json.dumps(dict(installation_id='invalid')))
    elif index==4:anchor.write_text(json.dumps(dict(installation_id=str(uuid.uuid4()))))
    else:anchor.write_text(json.dumps(anchor_value))
    if index==8:m['requested_binding']['obs_source_uuid']=str(uuid.uuid4())
    if index==10:m=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=positive['command_id'],requested_binding=positive['requested_binding'],expected_request_hash=request.semantic_hash(positive))
    (root/f'anchor-{index}.json').write_text(json.dumps(dict(exists=anchor.exists(),value=load(anchor) if anchor.exists() else None)))
    encoded=json.dumps(m)
    try:validated=request.decode(encoded);parsed=True
    except ProtocolError:raise
    if index==1:positive=copy.deepcopy(m)
    envelope=dict(request=validated,attempt_apply=parsed and index!=10,lease_id=hello['lease_id'],lease_epoch=previous['lease_epoch'],trusted_can_read=True,trusted_can_write=True,write_gate='ready')
    path=root/f'out-request-{index}.json';tmp=path.with_suffix('.tmp');tmp.write_bytes(canonical(envelope));tmp.replace(path)
    native=wait(root/f'out-response-{index}.json',worker);oracle=load(root/f'out-{index}-oracle.json')
    assert native['applied']==(index==1) and native['update_calls']==native['revision']==(1 if index>=1 else 0)
    reasons={1:'applied',2:'installation_unavailable',3:'installation_invalid',4:'installation_changed',5:'product_id_missing_or_invalid',6:'filter_count',7:'filter_count',8:'request_binding_mismatch',9:'context_unavailable',10:'observe'};assert native['reason']==reasons[index]
    assert native['gate_after']=='blocked'
    assert native['resolver_status']==('product_id_missing_or_invalid' if index==10 else 'exact' if index==1 else reasons[index])
    assert native['settings']==oracle['settings'] and native['observation_available'] is True
    state=oracle['settings'][0];assert state['gain']==state['settings_gain']==(.5 if index>=1 else 1) and state['updates']==(2 if index>=1 else 1)
    actual=(root/f'out-{index}-first.bin').read_bytes();assert actual==(root/f'out-{index}-repeat.bin').read_bytes()
    if index!=1:assert actual==previous_pixels
    measure=errors(expected_pixels(raw,fmt,dict(gains=[.5 if index>=1 else 1],enabled=True)),actual,fmt['format']);assert measure['rgb']<=fmt['max_rgb'] and measure['alpha']==0
    checks.append(dict(case=case,index=index,raw_request=encoded,parse_accepted=parsed,native=native,oracle=oracle,error=measure,unchanged=actual==previous_pixels));previous=native;previous_pixels=actual
   assert worker.wait(timeout=10)==0
  finally:
   if worker.poll() is None:worker.kill();worker.wait()
   out.close();err.close()
  initial=load(root/'out-initial-graph.json');final=load(root/'out-final-graph.json');pid=initial['filters'][0]['settings']['p4_filter_instance_id']
  assert pid==hello['binding']['filter_instance_id'] and pid!=hello['obs_filter_uuid'];assert 'p4_filter_instance_id' not in final['filters'][0]['settings']
  final_meta=json.loads(next(l for l in (root/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert final_meta['update_calls']==1 and final_meta['destroyed_all'] and final_meta['runtime'].startswith('30.0.0' if a.version=='30' else '33.0.3')
  rows.append(dict(format=fmt,context=context,hello=hello,pid=worker.pid,returncode=worker.returncode,checks=checks,final=final_meta,files={p.name:digest(p) for p in root.iterdir() if p.is_file()}))
  print(f'c02_binding_case: obs={a.version}, format={fmt["id"]}, cases=10, actual_updates=1, nonmutating=9, missing_identity_not_repaired=True, frontend_context=fixture',flush=True)
 assert table_sha==digest(TABLE)
 sources=['c02_native_binding_probe.cpp','run_c02_native_binding_probe.py','command_request_codec.py','command_result_codec.py','gpu_filter_chain_probe.cpp','gpu_identity_probe.cpp','build_gpu_identity_probe.ps1']
 (folder/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,table_sha256=table_sha,executable_sha256=digest(exe),shader_sha256=digest(shader),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),source_files={n:digest(REPO/'tools'/n) for n in sources}),indent=2),encoding='utf-8')
 print(f'c02_binding_summary: obs={a.version}, cases=20, actual_updates=2, nonmutating=18, obs64_launched=0',flush=True)
if __name__=='__main__':main()
