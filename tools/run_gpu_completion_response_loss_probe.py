"""CR11: successful completion, lost delivery, fresh readonly controller queries."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import uuid
import sys
from gpu_completion_delivery import CompletionDeliveryGate
from restore_resource_registry import safe_path
import command_request_codec as request
from gpu_command_save_service import GPUCommandSaveService,make_ticket
from restore_recovery_service import canonical
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_admission_gate_probe import wait
from run_gpu_settings_chain_probe import expected_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1];PROFILE=REPO/'tests/reference/gpu-completion-response-loss-profile.v0.json'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all');a=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',a.run)
 profile=load(PROFILE);ph=digest(PROFILE);cases=[c for c in profile['cases'] if a.case in ('all',c['id'])];assert cases
 directory=ROOT/f'gpu-completion-response-loss-{a.version}-{a.run}';directory.mkdir(exist_ok=False);host=ROOT if a.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-command-save-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect';rows=[]
 for fmt in profile['formats']:
  for case in cases:
   root=directory/(fmt['id']+'-'+case['id']);root.mkdir();raw=fixture_pixels(fmt);(root/'a.bin').write_bytes(raw);(root/'b.bin').write_bytes(raw)
   context={k:fmt[k] for k in ['format','width','height','custom','source_srgb','filter_srgb','allow_direct','filters']};context.update(input_sha256=digest(root/'a.bin'),effect_sha256=digest(shader),input_effect_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'),mapping='lab_gain=a/100;b=0')
   import hashlib
   input_hash=hashlib.sha256(canonical(context)).hexdigest();phases={}
   for phase in ['save','read1','read2','read3']:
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
     query=dict(schema=request.SCHEMA,operation='query',request_id=str(uuid.uuid4()),command_id=message['command_id'],requested_binding=message['requested_binding'],expected_request_hash=request.semantic_hash(message));gate=CompletionDeliveryGate(query);controls=[];continue
    def protected():
     paths=[root/n for n in ['saved.json','ticket.json','a.bin','b.bin','completion.json','completion.hidden.json']]+list(root.glob('completion.*.tmp'))
     return {p.name:digest(p) for p in paths if p.is_file()}
    def control(label,operation,delivery='normal',bad_hash=False):
     import copy
     q=copy.deepcopy(query);q['request_id']=str(uuid.uuid4())
     if bad_hash:q['expected_request_hash']='b'*64
     config=dict(ticket_path=str(root/'ticket.json'),ticket_pin=pin,observation_path=str(root/f'{phase}-hello.json'),reader_pid=worker.pid,reader_returncode=0,reader_prefix=str(prefix),query=q,audit_path=str(root/f'{label}-oracle.json'))
     path=root/f'{label}-config.json';path.write_bytes(canonical(config));before=protected()
     cmd=[sys.executable,'-B',str(REPO/'tools/gpu_completion_controller.py'),'--config',str(path),'--operation',operation,'--delivery',delivery]
     client=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
     try:stdout,stderr=client.communicate(timeout=10)
     except subprocess.TimeoutExpired:client.kill();client.communicate();raise
     (root/f'{label}-stdout.bin').write_bytes(stdout);(root/f'{label}-stderr.txt').write_bytes(stderr)
     assert client.returncode==(0 if delivery=='normal' else 77)
     audit=load(root/f'{label}-oracle.json');assert audit['pid']==client.pid and audit['operation']==operation
     after=protected()
     if operation=='query':assert before==after
     report=gate.consume(stdout,query=q,operation=operation)
     info=dict(label=label,pid=client.pid,returncode=client.returncode,operation=operation,delivery=delivery,query=q,audit=audit,client_report=report,protected_before=before,protected_after=after)
     controls.append(info);return info
    if phase=='read1':
     initial=control('before-confirmation','query');assert initial['client_report']['status']=='unknown' and initial['client_report']['execution']=='saved_command_observed'
     attempted=control('confirmation','confirm',case['delivery']);assert attempted['audit']['envelope']['payload']['status']=='save_confirmed_process_restart'
     report=attempted['client_report'];assert report['status']==('save_confirmed_process_restart' if case['delivery']=='normal' else 'unknown')
     assert report['execution']=='saved_command_observed' and report['result']==initial['client_report']['result'] and report['write_gate']=='blocked' and report['may_replay'] is False
     assert (root/'completion.json').is_file();phases[phase]['completion_sha256']=digest(root/'completion.json')
     if case.get('hide_completion'):
      source=safe_path(root,root/'completion.json');backup=safe_path(root,root/'completion.hidden.json')
      assert root.resolve().is_relative_to(ROOT.resolve()) and source.resolve().parent==backup.parent.resolve()==root.resolve() and not backup.exists()
      source.rename(backup)
    else:
     bad=case.get('bad_first_query',False) and phase=='read2';info=control(phase+'-query','query',bad_hash=bad);report=info['client_report']
     expected='unknown' if bad else case['final'];assert report['status']==expected
     if bad:assert report['result'] is None
     else:assert report['result']==controls[0]['client_report']['result'] and report['execution']=='saved_command_observed'
     assert report['write_gate']=='blocked' and report['may_replay'] is False
     phases[phase]['client_report']=report
   assert len({v['pid'] for v in phases.values()})==4
   assert (root/'save-1-first.bin').read_bytes()==(root/'read2-0-first.bin').read_bytes()==(root/'read3-0-first.bin').read_bytes()
   rows.append(dict(case=case,format=fmt,context=context,ticket_pin=pin,query=query,phases=phases,controls=controls,files={p.name:digest(p) for p in root.iterdir() if p.is_file()}))
   assert len(controls)==4 and len({c['pid'] for c in controls})==4
   print(f'gpu_completion_delivery_case: obs={a.version}, format={fmt["id"]}, case={case["id"]}, after_loss={controls[1]["client_report"]["status"]}, final={phases["read3"]["client_report"]["status"]}, query_updates=0, replay=0',flush=True)
 assert ph==digest(PROFILE)
 sources=['gpu_command_save_probe.cpp','gpu_command_save_service.py','restore_recovery_service.py','gpu_completion_delivery.py','gpu_completion_controller.py','gpu_completion_attempt_service.py','run_gpu_completion_response_loss_probe.py']
 (directory/'result.json').write_text(json.dumps(dict(version=a.version,results=rows,profile_sha256=ph,executable_sha256=digest(exe),shader_sha256=digest(shader),source_files={n:digest(REPO/'tools'/n) for n in sources}),indent=2),encoding='utf-8')
 print(f'gpu_completion_delivery_summary: obs={a.version}, cases={len(rows)}, native_workers={len(rows)*4}, controller_workers={len(rows)*4}, readonly_reconnect_queries={len(rows)*2}, reader_updates=0, replay=0, obs64_launched=0',flush=True)
if __name__=='__main__':main()
