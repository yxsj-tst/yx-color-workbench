"""CR07 lab: immutable confirmed command A plus independently observed newer B."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
import command_request_codec as request
from gpu_command_save_service import GPUCommandSaveService,make_ticket
from gpu_historical_query_service import HistoricalGPUQueryService,seal_history
from restore_recovery_service import canonical
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_admission_gate_probe import wait
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1];PROFILE=REPO/'tests/reference/gpu-historical-query-profile.v0.json'
def inventory(root):return {str(p.relative_to(root)):digest(p) for p in root.rglob('*') if p.is_file()}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all');a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);cases=[c for c in profile['cases'] if a.case in ('all',c['id'])];assert cases
 folder=ROOT/f'gpu-history-{a.version}-{a.run}';folder.mkdir(exist_ok=False);host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';oldexe=ROOT/'gpu-command-save-probe.exe';exe=ROOT/'gpu-historical-query-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for fmt in profile['formats']:
  for case in cases:
   root=folder/(fmt['id']+'-'+case['id']);root.mkdir();old=root/'historical';new=root/'current';old.mkdir();new.mkdir();raw=fixture_pixels(fmt)
   for base in (old,new):(base/'a.bin').write_bytes(raw);(base/'b.bin').write_bytes(raw)
   context={k:fmt[k] for k in ['format','width','height','custom','source_srgb','filter_srgb','allow_direct','filters']};context.update(input_sha256=digest(old/'a.bin'),effect_sha256=digest(shader),input_effect_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),mapping='lab_gain=a/100;b=0');input_hash=hashlib.sha256(canonical(context)).hexdigest()
   def launch(base,phase,mode,source,target,executable,*,value=None,revision=None,command_id=None):
    prefix=base/phase;args=[executable,host/'bin/64bit',host/'data/libobs',shader,base/'a.bin',base/'b.bin',prefix,fmt['width'],fmt['height'],fmt['format'],int(fmt['custom']),int(fmt['source_srgb']),int(fmt['filter_srgb']),int(fmt['allow_direct']),1,0,1,input_hash,mode,source]
    if executable==exe:args.append(target)
    out=(base/f'{phase}-stdout.txt').open('wb');err=(base/f'{phase}-stderr.txt').open('wb');worker=subprocess.Popen(list(map(str,args)),cwd=host/'bin/64bit',stdout=out,stderr=err)
    try:
     hello=wait(base/f'{phase}-hello.json',worker);message=pin=None
     if value is not None:
      message=dict(schema=request.SCHEMA,operation='submit',request_id=str(uuid.uuid4()),command_id=command_id,requested_binding=hello['binding'],input_semantics_hash=input_hash,compatibility=copy.deepcopy(request.COMPATIBILITY),expected_revision=revision,action='set_scratch',payload={'a':value,'b':0})
      ticket,pin=make_ticket(message,root=base,context=context,writer_pid=worker.pid);(base/'ticket.json').write_bytes(ticket)
      envelope=dict(request=message,semantic_hash=request.semantic_hash(message),attempt_apply=True,trusted_can_read=True,trusted_can_write=True);tmp=base/f'{phase}-request-1.tmp';tmp.write_bytes(canonical(envelope));tmp.replace(base/f'{phase}-request-1.json');observation=wait(base/f'{phase}-response-1.json',worker)
     else:observation=hello
     assert worker.wait(timeout=10)==0
    finally:
     if worker.poll() is None:worker.kill();worker.wait()
     out.close();err.close()
    final=json.loads(next(l for l in (base/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
    assert final['runtime'].startswith('30.0.0' if a.version=='30' else '33.0.3') and final['destroyed_all'] and final['update_calls']==int(value is not None)
    assert final['source_creations']==final['filter_creations']==1 and observation['pid']==worker.pid
    index=int(value is not None);pixels=(base/f'{phase}-{index}-first.bin').read_bytes();assert pixels==(base/f'{phase}-{index}-repeat.bin').read_bytes()
    wanted=value/100 if value is not None else observation['settings'][0]['gain'];measurement=errors(expected_pixels(raw,fmt,dict(gains=[wanted],enabled=True)),pixels,fmt['format']);assert measurement['rgb']<=fmt['max_rgb'] and measurement['alpha']==0
    return dict(pid=worker.pid,returncode=worker.returncode,hello=hello,observation=observation,final=final,message=message,ticket_pin=pin,pixel_error=measurement)
   phases={};phases['A']=launch(old,'save','save',old/'saved.json',old/'saved.json',oldexe,value=50,revision=0,command_id='command-A')
   phases['A_reader']=launch(old,'read1','load',old/'saved.json',old/'saved.json',oldexe)
   m=phases['A']['message'];query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=m['command_id'],requested_binding=m['requested_binding'],expected_request_hash=request.semantic_hash(m));service=GPUCommandSaveService(old/'ticket.json',ticket_pin=phases['A']['ticket_pin']);reader=phases['A_reader'];kw=dict(query=query,reader_pid=reader['pid'],reader_returncode=0,reader_prefix=old/'read1')
   confirmed=service.confirm(reader['observation'],session_can_confirm=True,**kw);assert confirmed['status']=='save_confirmed_process_restart'
   archive=old/'history.json';archive_pin=seal_history(service,reader['observation'],archive_path=archive,session_can_archive=True,**kw);old_before_edit=inventory(old)
   phases['B']=launch(new,'save','edit',old/'saved.json',new/'saved.json',exe,value=case['new_value'],revision=1,command_id='command-B');assert old_before_edit==inventory(old)
   assert phases['B']['hello']['revision']==1 and phases['B']['observation']['revision']==2 and phases['B']['observation']['settings'][0]['updates']==2
   if case['id']=='invalid_history_completion':
    (root/'completion-before-fault.json').write_bytes((old/'completion.json').read_bytes());(old/'completion.json').write_bytes(b'{}')
   elif case['id']=='invalid_history_index':
    (root/'history-before-fault.json').write_bytes(archive.read_bytes());archive.write_bytes(b'{}')
   if not case['query_valid']:query['expected_request_hash']='b'*64
   current_service=GPUCommandSaveService(new/'ticket.json',ticket_pin=phases['B']['ticket_pin']);observer=HistoricalGPUQueryService(archive,archive_pin=archive_pin,expected_message=m,current_service=current_service);reports=[]
   protected=lambda:dict(historical=inventory(old),current={n:digest(new/n) for n in ['a.bin','b.bin','saved.json','ticket.json']})
   guards=[]
   for n in (1,2):
    phase=f'current{n}';phases[phase]=launch(new,phase,'load',new/'saved.json',new/'saved.json',exe);r=phases[phase]
    assert r['observation']['revision']==2 and r['observation']['settings'][0]['updates']==1 and r['final']['update_calls']==0
    before=protected();report=observer.inspect(query=query,current_observation=r['observation'],reader_pid=r['pid'],reader_returncode=0,reader_prefix=new/phase);after=protected();assert before==after;guards.append(dict(before=before,after=after));reports.append(report)
    assert report['write_gate']=='blocked' and report['may_replay'] is False
    assert report['status']==('historical_save_confirmed_process_restart' if case['history_valid'] and case['query_valid'] else 'unknown')
    if case['history_valid'] and case['query_valid']:assert report['result']==confirmed['result'] and report['result']['revision']==1 and report['result']['state_hash']!=report['observed']['state_hash']
    else:assert report['result'] is None
    if case['query_valid']:assert report['observed']['revision']==2 and report['observed']['gain']==case['new_value']/100
    else:assert report['observed'] is None
    assert (new/f'{phase}-0-first.bin').read_bytes()==(new/'save-1-first.bin').read_bytes()
   assert reports[0]['result']==reports[1]['result'] and reports[0]['observed']!=reports[1]['observed'] if case['query_valid'] else reports[0]['observed'] is None
   assert not (new/'completion.json').exists()
   same=(old/'save-1-first.bin').read_bytes()==(new/'save-1-first.bin').read_bytes();assert same==(case['new_value']==50)
   assert len({p['pid'] for p in phases.values()})==5
   rows.append(dict(case=case,format=fmt,context=context,phases=phases,query=query,archive_pin=archive_pin,confirmed=confirmed,old_before_edit=old_before_edit,guards=guards,reports=reports,same_pixels=same,files={str(p.relative_to(root)):digest(p) for p in root.rglob('*') if p.is_file()}))
   print(f'gpu_history_case: obs={a.version}, format={fmt["id"]}, case={case["id"]}, historical={reports[-1]["status"]}, current_revision={reports[-1]["observed"]["revision"] if reports[-1]["observed"] else "none"}, query_updates=0, rollback=0',flush=True)
 assert ph==digest(PROFILE)
 sources=['gpu_historical_query_probe.cpp','gpu_historical_query_service.py','gpu_command_save_service.py','restore_recovery_service.py','run_gpu_historical_query_probe.py']
 (folder/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),original_executable_sha256=digest(oldexe),shader_sha256=digest(shader),source_files={n:digest(REPO/'tools'/n) for n in sources}),indent=2),encoding='utf-8')
 print(f'gpu_history_summary: obs={a.version}, cases={len(rows)}, workers={len(rows)*5}, readonly_queries={len(rows)*2}, query_updates=0, rollback=0, obs64_launched=0',flush=True)
if __name__=='__main__':main()
