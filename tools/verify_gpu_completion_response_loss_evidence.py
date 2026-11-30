"""Offline CR11 audit: post-success delivery loss, fresh query processes, no replay."""
import argparse
import hashlib
import json
from pathlib import Path
import command_request_codec as request
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def encoded(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def hashed(v):return hashlib.sha256(encoded(v)).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 path=REPO/'tests/reference/gpu-completion-response-loss-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-completion-response-loss-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-command-save-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert [(r['format'],r['case']) for r in result['results']]==[(f,c) for f in profile['formats'] for c in profile['cases']]
  lost=exits=queries=final_unknown=0;maximum=0
  for row in result['results']:
   fmt=row['format'];case=row['case'];root=folder/(fmt['id']+'-'+case['id']);phases=row['phases'];controls=row['controls']
   for name,h in row['files'].items():assert sha(root/name)==h,name
   ticket=load(root/'ticket.json');assert sha(root/'ticket.json')==row['ticket_pin'];m=request.validate(ticket['original_request']);ctx=row['context'];fingerprint=request.semantic_hash(m)
   assert m['input_semantics_hash']==hashed(ctx) and ctx['obs_dll_sha256']==sha(host/'bin/64bit/obs.dll') and ctx['input_sha256']==sha(root/'a.bin')
   assert len({v['pid'] for v in phases.values()})==4 and len(controls)==4 and len({v['pid'] for v in controls})==4
   raw=(root/'a.bin').read_bytes();assert raw==(root/'b.bin').read_bytes()
   for phase in ('save','read1','read2','read3'):
    info=phases[phase];assert info['returncode']==0
    native=load(root/('save-response-1.json' if phase=='save' else f'{phase}-hello.json'));assert native==info['observation'] and native['pid']==info['pid'] and native['binding']==m['requested_binding'] and native['revision']==1
    final=json.loads(next(l for l in (root/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert final==info['final'] and final['update_calls']==(1 if phase=='save' else 0) and final['destroyed_all']
    assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3') and final['source_creations']==final['filter_creations']==1
    s=native['settings'][0];assert s['gain']==s['settings_gain']==.5 and s['updates']==(2 if phase=='save' else 1)
    i=1 if phase=='save' else 0;pixels=(root/f'{phase}-{i}-first.bin').read_bytes();assert pixels==(root/f'{phase}-{i}-repeat.bin').read_bytes()==(root/'save-1-first.bin').read_bytes()
    rgb,alpha=pixel_errors(raw,pixels,fmt,dict(gains=[.5],enabled=True));assert rgb<=fmt['max_rgb'] and alpha==0;maximum=max(maximum,rgb)
   expected_result=dict(revision=1,state_hash=hashed(dict(schema='gpu-lab-command-state-v0',revision=1,gain=.5,render_context=ctx)))
   proof=dict(schema='gpu-command-completion-v0-lab',binding=m['requested_binding'],command_id=m['command_id'],request_hash=fingerprint,result=expected_result,input_semantics_hash=m['input_semantics_hash'],evidence_hashes=dict(graph=sha(root/'saved.json'),input=sha(root/'a.bin'),saved_pixels=sha(root/'save-1-first.bin'),reloaded_pixels=sha(root/'read1-0-first.bin')),persistence_scope='process_restart_readback')
   completion=root/('completion.hidden.json' if case.get('hide_completion') else 'completion.json');assert load(completion)==proof and sha(completion)==phases['read1']['completion_sha256']
   if case.get('hide_completion'):assert not (root/'completion.json').exists()
   for index,control in enumerate(controls):
    label=control['label'];config=load(root/f'{label}-config.json');audit=load(root/f'{label}-oracle.json');assert audit==control['audit'] and audit['pid']==control['pid']
    envelope=audit['envelope'];raw_response=(root/f'{label}-stdout.bin').read_bytes();full=encoded(envelope);assert audit['encoded_sha256']==hashlib.sha256(full).hexdigest()
    q=request.validate(control['query']);assert config['query']==q and config['ticket_pin']==row['ticket_pin']
    assert q['command_id']==m['command_id'] and q['requested_binding']==m['requested_binding']
    assert envelope['operation']==control['operation'] and all(envelope[k]==q[k] for k in ['request_id','command_id','requested_binding','expected_request_hash'])
    reader='read1' if index<2 else f'read{index}';assert config['reader_pid']==phases[reader]['pid'] and config['reader_returncode']==0
    if control['delivery']=='normal':assert control['returncode']==0 and raw_response==full
    elif control['delivery']=='drop':assert control['returncode']==77 and raw_response==b'';exits+=1
    else:assert control['returncode']==77 and raw_response==full[:len(full)//2];exits+=1
    client=control['client_report'];assert client['write_gate']=='blocked' and client['may_replay'] is False
    if control['operation']=='query':queries+=1;assert control['protected_before']==control['protected_after']
    payload=envelope['payload'];assert payload['write_gate']=='blocked' and payload['may_replay'] is False
    if index==0:assert payload['status']==client['status']=='unknown' and client['result']==expected_result
    elif index==1:
     assert payload['status']=='save_confirmed_process_restart' and payload['result']==expected_result
     assert client['status']==('save_confirmed_process_restart' if case['delivery']=='normal' else 'unknown')
     assert client['execution']=='saved_command_observed' and client['result']==expected_result
     if case['delivery']!='normal':lost+=1;assert client['persistence_scope']=='none'
     assert control['protected_after']['completion.json']==sha(completion)
     for n in ['saved.json','ticket.json','a.bin','b.bin']:assert control['protected_before'][n]==control['protected_after'][n]
    else:
     bad=case.get('bad_first_query') and index==2
     assert client['status']==('unknown' if bad else case['final'])
     assert client['result']==(None if bad else expected_result)
     if bad:assert q['expected_request_hash']!=fingerprint and payload['result'] is None
     else:assert q['expected_request_hash']==fingerprint and client['execution']=='saved_command_observed'
   assert controls[3]['client_report']['status']==case['final']
   final_unknown+=int(case['final']=='unknown')
   assert len(list(root.glob('*-request-1.json')))==1
  assert (lost,exits,queries,final_unknown)==(8,8,30,2)
  print(f'gpu_completion_delivery_evidence: obs={version}, cases=10/10, native_workers=40, controller_workers=40, lost_or_partial_confirmations=8, readonly_reconnect_queries=20, final_unknown=2, reader_updates=0, replay=0, pixel_difference=0, cpu_rgb_error={maximum}, alpha_error=0, write_gate=blocked')
 print('scope=CR11_post_success_controller_delivery_loss; production_transport_auth_and_live_OBS_reconnect=unverified')
if __name__=='__main__':main()
