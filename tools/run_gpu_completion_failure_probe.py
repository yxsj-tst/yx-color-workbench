"""CR06: fail completion publication after verified GPU execution, never replay."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import uuid
import command_request_codec as request
from gpu_command_save_service import make_ticket
from gpu_completion_attempt_service import GPUCompletionAttemptService
from restore_recovery_service import canonical
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_admission_gate_probe import wait
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1];PROFILE=REPO/'tests/reference/gpu-completion-failure-profile.v0.json'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all');a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);cases=[c for c in profile['cases'] if a.case in ('all',c['id'])];assert cases
 directory=ROOT/f'gpu-completion-failure-{a.version}-{a.run}';directory.mkdir(exist_ok=False);host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-command-save-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for fmt in profile['formats']:
  for case in cases:
   root=directory/(fmt['id']+'-'+case['id']);root.mkdir();raw=fixture_pixels(fmt);(root/'a.bin').write_bytes(raw);(root/'b.bin').write_bytes(raw)
   context={k:fmt[k] for k in ['format','width','height','custom','source_srgb','filter_srgb','allow_direct','filters']};context.update(input_sha256=digest(root/'a.bin'),effect_sha256=digest(shader),input_effect_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),mapping='lab_gain=a/100;b=0')
   import hashlib
   input_hash=hashlib.sha256(canonical(context)).hexdigest();phases={}
   for phase in ['save','read1','read2']:
    prefix=root/phase;command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,root/'a.bin',root/'b.bin',prefix,fmt['width'],fmt['height'],fmt['format'],int(fmt['custom']),int(fmt['source_srgb']),int(fmt['filter_srgb']),int(fmt['allow_direct']),1,0,1,input_hash,'save' if phase=='save' else 'load',root/'saved.json']))
    out=(root/f'{phase}-stdout.txt').open('wb');err=(root/f'{phase}-stderr.txt').open('wb');worker=subprocess.Popen(command,cwd=host/'bin/64bit',stdout=out,stderr=err)
    try:
     hello=wait(root/f'{phase}-hello.json',worker)
     if phase=='save':
      message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id='gpu-half',requested_binding=hello['binding'],input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=0,action='set_scratch',payload={'a':50,'b':0})
      ticket,pin=make_ticket(message,root=root,context=context,writer_pid=worker.pid);(root/'ticket.json').write_bytes(ticket)
      envelope=dict(request=message,semantic_hash=request.semantic_hash(message),attempt_apply=True,trusted_can_read=True,trusted_can_write=True);temp=root/'save-request-1.tmp';temp.write_bytes(canonical(envelope));temp.replace(root/'save-request-1.json')
      observed=wait(root/'save-response-1.json',worker)
     else:observed=hello
     assert worker.wait(timeout=10)==0
    finally:
     if worker.poll() is None:worker.kill();worker.wait()
     out.close();err.close()
    final=json.loads(next(l for l in (root/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
    assert final['destroyed_all'] and final['update_calls']==(1 if phase=='save' else 0) and final['source_creations']==final['filter_creations']==1
    assert final['runtime'].startswith('30.0.0' if a.version=='30' else '33.0.3')
    assert observed['pid']==worker.pid and observed['loaded']==(phase!='save')
    phases[phase]=dict(pid=worker.pid,returncode=worker.returncode,observation=observed,final=final)
    index=1 if phase=='save' else 0;pixels=(root/f'{phase}-{index}-first.bin').read_bytes();assert pixels==(root/f'{phase}-{index}-repeat.bin').read_bytes()
    measure=errors(expected_pixels(raw,fmt,dict(gains=[.5],enabled=True)),pixels,fmt['format']);assert measure['rgb']<=fmt['max_rgb'] and measure['alpha']==0
    phases[phase]['pixel_error']=measure
    if phase=='save':
     query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=message['requested_binding'],expected_request_hash=request.semantic_hash(message));continue
    service=GPUCompletionAttemptService(root/'ticket.json',ticket_pin=pin);kwargs=dict(query=query,reader_pid=worker.pid,reader_returncode=worker.returncode,reader_prefix=prefix)
    def protected():
     paths=[root/n for n in ['saved.json','ticket.json','a.bin','b.bin','completion.json']]+list(root.glob('completion.*.tmp'))
     return {p.name:digest(p) if p.is_file() else 'directory' for p in paths if p.exists()}
    before=protected();report=service.inspect(observed,**kwargs);assert before==protected();phases[phase]['initial_report']=report
    if phase=='read1':
     assert report['status']=='unknown' and report['execution']=='saved_command_observed' and not (root/'completion.json').exists()
     if case['id']=='occupied_directory':(root/'completion.json').mkdir()
     if case['id']=='conflicting_record':(root/'completion.json').write_bytes(b'{"conflict":true}')
     phases[phase]['publication_before']=protected()
     immutable=lambda:{n:digest(root/n) for n in ['saved.json','ticket.json','a.bin','b.bin','save-1-first.bin','save-1-repeat.bin']}
     before=immutable();trace=[]
     def inject(stage):
      trace.append(stage)
      if stage==case['stage']:
       import errno
       raise OSError(errno.ENOSPC if stage=='prefix_written' else errno.EIO,'lab injected completion publication failure')
     attempted=service.confirm(observed,session_can_confirm=True,fault=inject,**kwargs)
     assert before==immutable();phases[phase].update(attempt_report=attempted,stage_trace=trace,immutable_before=before,immutable_after=immutable(),publication_after=protected())
     assert attempted['status']==('save_confirmed_process_restart' if case['id']=='healthy' else 'unknown')
     assert attempted['execution']=='saved_command_observed' and attempted['result']==report['result'] and attempted['write_gate']=='blocked' and attempted['may_replay'] is False
     if case['id']!='healthy':assert attempted['reason']=='completion_record_unavailable' and attempted['persistence_scope']=='none'
    else:
     assert report['status']==case['after_query'] and report['execution']=='saved_command_observed' and report['result']==phases['read1']['initial_report']['result']
     assert report['write_gate']=='blocked' and report['may_replay'] is False
     before=protected();again=service.inspect(observed,**kwargs);after=protected();assert again==report and before==after
     phases[phase]['readonly_before']=before;phases[phase]['readonly_after']=after
   assert len({v['pid'] for v in phases.values()})==3
   assert (root/'save-1-first.bin').read_bytes()==(root/'read2-0-first.bin').read_bytes()
   rows.append(dict(case=case,format=fmt,context=context,ticket_pin=pin,query=query,phases=phases,directories=[p.name for p in root.iterdir() if p.is_dir()],files={p.name:digest(p) for p in root.iterdir() if p.is_file()}))
   print(f'gpu_completion_failure_case: obs={a.version}, format={fmt["id"]}, case={case["id"]}, attempt={phases["read1"]["attempt_report"]["status"]}, after_query={phases["read2"]["initial_report"]["status"]}, execution_preserved=True, reader_updates=0',flush=True)
 assert ph==digest(PROFILE)
 sources=['gpu_command_save_probe.cpp','gpu_command_save_service.py','restore_recovery_service.py','gpu_completion_attempt_service.py','run_gpu_completion_failure_probe.py']
 (directory/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),shader_sha256=digest(shader),source_files={n:digest(REPO/'tools'/n) for n in sources}),indent=2),encoding='utf-8')
 print(f'gpu_completion_failure_summary: obs={a.version}, cases={len(rows)}, workers={len(rows)*3}, reader_updates=0, replay=0, obs64_launched=0',flush=True)
if __name__=='__main__':main()
