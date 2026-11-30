"""Offline C01 association audit; does not call the completion service."""
import argparse
import hashlib
import json
from pathlib import Path
import command_request_codec as request
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 path=REPO/'tests/reference/gpu-command-save-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-command-save-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-command-save-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert [(r['format'],r['case']) for r in result['results']]==[(f,c) for f in profile['formats'] for c in profile['cases']]
  confirmed=unknown=0;maximum=0
  for row in result['results']:
   fmt=row['format'];case=row['case'];root=folder/(fmt['id']+'-'+case)
   for name,h in row['files'].items():assert sha(root/name)==h,name
   t=load(root/'ticket.json');assert row['ticket_pin']==sha(root/'ticket.json') and t['root']==str(root)
   m=request.validate(t['original_request']);q=request.validate(row['query']);fingerprint=request.semantic_hash(m);context=row['context']
   assert t['context']==context and m['input_semantics_hash']==digest(context)
   assert context['obs_dll_sha256']==sha(host/'bin/64bit/obs.dll') and context['input_effect_sha256']==sha(REPO/'tools/gpu_filter_identity.effect')
   assert context['effect_sha256']==result['shader_sha256'] and context['input_sha256']==sha(root/'a.bin')
   assert q['requested_binding']==m['requested_binding'] and q['command_id']==m['command_id'] and q['expected_request_hash']==fingerprint
   phases=row['phases'];assert len({v['pid'] for v in phases.values()})==3 and t['writer_pid']==phases['save']['pid']
   raw=(root/'a.bin').read_bytes();assert raw==(root/'b.bin').read_bytes()
   original=load(root/'original-saved.json') if (root/'original-saved.json').exists() else load(root/'saved.json')
   original_path=root/'original-saved.json' if (root/'original-saved.json').exists() else root/'saved.json'
   saved=original['filters'][0]['settings']['lab_command'];assert saved==dict(request=m,request_hash=fingerprint,result_revision=1)
   assert original['uuid']==m['requested_binding']['obs_source_uuid'] and original['filters'][0]['uuid']==m['requested_binding']['filter_instance_id']
   for phase in ('save','read1','read2'):
    info=phases[phase];assert info['returncode']==0
    observed=load(root/('save-response-1.json' if phase=='save' else f'{phase}-hello.json'));assert observed==info['observation']
    final=json.loads(next(l for l in (root/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert final==info['final']
    assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
    assert final['destroyed_all'] and final['source_creations']==final['filter_creations']==1 and final['update_calls']==(1 if phase=='save' else 0)
    assert observed['pid']==info['pid'] and observed['loaded']==(phase!='save') and observed['binding']==m['requested_binding'] and observed['input_hash']==m['input_semantics_hash']
    s=observed['settings'][0];assert s['gain']==s['settings_gain']==.5 and s['revision']==s['settings_revision']==1 and s['updates']==(2 if phase=='save' else 1)
    i=1 if phase=='save' else 0;pixels=(root/f'{phase}-{i}-first.bin').read_bytes();assert pixels==(root/f'{phase}-{i}-repeat.bin').read_bytes()
    assert pixels==(root/'save-1-first.bin').read_bytes()
    rgb,alpha=pixel_errors(raw,pixels,fmt,dict(gains=[.5],enabled=True));assert rgb<=fmt['max_rgb'] and alpha==0 and rgb==info['pixel_error']['rgb'];maximum=max(maximum,rgb)
   result_state=dict(schema='gpu-lab-command-state-v0',revision=1,gain=.5,render_context=context)
   proof=dict(schema='gpu-command-completion-v0-lab',binding=m['requested_binding'],command_id=m['command_id'],request_hash=fingerprint,result=dict(revision=1,state_hash=digest(result_state)),input_semantics_hash=m['input_semantics_hash'],evidence_hashes=dict(graph=sha(original_path),input=sha(root/'a.bin'),saved_pixels=sha(root/'save-1-first.bin'),reloaded_pixels=sha(root/'read1-0-first.bin')),persistence_scope='process_restart_readback')
   before=phases['read1']['initial_report'];assert before['status']=='unknown' and before['execution']=='saved_command_observed'
   if case=='missing_completion':assert not (root/'completion.json').exists() and 'confirmed_report' not in phases['read1']
   else:
    assert load(root/'completion.json')==proof
    report=phases['read1']['confirmed_report'];assert report['status']=='save_confirmed_process_restart' and report['result']==proof['result']
   current=load(root/'saved.json');current_record=current['filters'][0]['settings'].get('lab_command');assert phases['read2']['observation']['saved_command']==current_record
   if case=='missing_command':assert current_record is None
   elif case=='wrong_request_hash':assert current_record['request_hash']=='b'*64
   elif case=='wrong_command_id':assert current_record['request']['command_id']=='different-command'
   elif case=='wrong_result_revision':assert current_record['result_revision']==2
   report=phases['read2']['initial_report'];assert report['write_gate']=='blocked' and report['may_replay'] is False
   if case=='success':assert report['status']=='save_confirmed_process_restart' and report['result']==proof['result'];confirmed+=1
   else:
    assert report['status']=='unknown';unknown+=1
    assert report['execution']==('saved_command_observed' if case=='missing_completion' else 'unknown')
  assert confirmed==2 and unknown==10
  print(f'gpu_command_save_evidence: obs={version}, cases=12/12, workers=36, confirmed=2, unknown=10, reader_updates=0, restart_pixel_difference=0, cpu_rgb_error={maximum}, alpha_error=0, replay=0, write_gate=blocked')
 print('scope=C01_first_slice_command_save_restart_association; historical_committed_inflight_changes_power_loss_and_product_gate=unverified')
if __name__=='__main__':main()
