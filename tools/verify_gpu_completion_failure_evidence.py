"""Independent offline CR06 audit: exact fault files, known result, no replay."""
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
 path=REPO/'tests/reference/gpu-completion-failure-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-completion-failure-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-command-save-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect')]:assert result[key]==sha(file),key
  for name,h in result['source_files'].items():assert sha(REPO/'tools'/name)==h,name
  assert [(r['format'],r['case']) for r in result['results']]==[(f,c) for f in profile['formats'] for c in profile['cases']]
  initial_unknown=later_unknown=cleanup_verified=0;maximum=0
  for row in result['results']:
   fmt=row['format'];case=row['case'];name=case['id'];root=folder/(fmt['id']+'-'+name);phases=row['phases']
   for file,h in row['files'].items():assert sha(root/file)==h,file
   assert sorted(p.name for p in root.iterdir() if p.is_dir())==sorted(row['directories'])
   t=load(root/'ticket.json');assert row['ticket_pin']==sha(root/'ticket.json');m=request.validate(t['original_request']);q=request.validate(row['query']);ctx=row['context'];fingerprint=request.semantic_hash(m)
   assert t['context']==ctx and t['writer_pid']==phases['save']['pid'] and m['input_semantics_hash']==digest(ctx)
   assert ctx['input_sha256']==sha(root/'a.bin') and ctx['obs_dll_sha256']==sha(host/'bin/64bit/obs.dll') and ctx['effect_sha256']==result['shader_sha256']
   assert q['requested_binding']==m['requested_binding'] and q['command_id']==m['command_id'] and q['expected_request_hash']==fingerprint
   assert len({r['pid'] for r in phases.values()})==3
   graph=load(root/'saved.json');assert graph['uuid']==m['requested_binding']['obs_source_uuid'] and graph['filters'][0]['uuid']==m['requested_binding']['filter_instance_id']
   assert graph['filters'][0]['settings']['lab_command']==dict(request=m,request_hash=fingerprint,result_revision=1)
   raw=(root/'a.bin').read_bytes();assert raw==(root/'b.bin').read_bytes()
   for phase in ('save','read1','read2'):
    pinfo=phases[phase];assert pinfo['returncode']==0
    final=json.loads(next(l for l in (root/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')));assert final==pinfo['final']
    assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3') and final['destroyed_all'] and final['update_calls']==(1 if phase=='save' else 0)
    assert final['source_creations']==final['filter_creations']==1
    observed=load(root/('save-response-1.json' if phase=='save' else f'{phase}-hello.json'));assert observed==pinfo['observation'] and observed['pid']==pinfo['pid'] and observed['binding']==m['requested_binding'] and observed['revision']==1
    state=observed['settings'][0];assert state['gain']==state['settings_gain']==.5 and state['updates']==(2 if phase=='save' else 1)
    i=1 if phase=='save' else 0;pixels=(root/f'{phase}-{i}-first.bin').read_bytes();assert pixels==(root/f'{phase}-{i}-repeat.bin').read_bytes()==(root/'save-1-first.bin').read_bytes()
    rgb,alpha=pixel_errors(raw,pixels,fmt,dict(gains=[.5],enabled=True));assert rgb<=fmt['max_rgb'] and alpha==0;maximum=max(maximum,rgb)
   expected_result=dict(revision=1,state_hash=digest(dict(schema='gpu-lab-command-state-v0',revision=1,gain=.5,render_context=ctx)))
   proof=dict(schema='gpu-command-completion-v0-lab',binding=m['requested_binding'],command_id=m['command_id'],request_hash=fingerprint,result=expected_result,input_semantics_hash=m['input_semantics_hash'],evidence_hashes=dict(graph=sha(root/'saved.json'),input=sha(root/'a.bin'),saved_pixels=sha(root/'save-1-first.bin'),reloaded_pixels=sha(root/'read1-0-first.bin')),persistence_scope='process_restart_readback')
   before=phases['read1']['initial_report'];attempt=phases['read1']['attempt_report'];after=phases['read2']['initial_report']
   assert before['status']=='unknown';assert attempt['status']==('save_confirmed_process_restart' if name=='healthy' else 'unknown')
   assert after['status']==case['after_query']
   for report in (before,attempt,after):assert report['result']==expected_result and report['execution']=='saved_command_observed' and report['write_gate']=='blocked' and report['may_replay'] is False
   if name!='healthy':assert attempt['reason']=='completion_record_unavailable' and attempt['persistence_scope']=='none' and 'publication_error' in attempt;initial_unknown+=1
   if after['status']=='unknown':assert after['persistence_scope']=='none';later_unknown+=1
   if name=='fail_after_publish':assert after['status']=='save_confirmed_process_restart';cleanup_verified+=1
   assert phases['read1']['immutable_before']==phases['read1']['immutable_after']
   assert phases['read1']['publication_after']==phases['read2']['readonly_before']==phases['read2']['readonly_after']
   traces={'healthy':['before_open','prefix_written','record_closed','published'],'fail_before_open':['before_open'],'fail_prefix':['before_open','prefix_written'],'fail_closed':['before_open','prefix_written','record_closed'],'occupied_directory':[],'conflicting_record':[],'fail_after_publish':['before_open','prefix_written','record_closed','published']}
   assert phases['read1']['stage_trace']==traces[name]
   temporary=list(root.glob('completion.*.tmp'))
   if name in ('fail_prefix','fail_closed','fail_after_publish'):
    assert len(temporary)==1;expected=canonical(proof);assert temporary[0].read_bytes()==(expected[:len(expected)//2] if name=='fail_prefix' else expected)
   else:assert not temporary
   if name in ('healthy','fail_after_publish'):assert load(root/'completion.json')==proof
   elif name=='occupied_directory':assert (root/'completion.json').is_dir()
   elif name=='conflicting_record':assert (root/'completion.json').read_bytes()==b'{"conflict":true}'
   else:assert not (root/'completion.json').exists()
  assert (initial_unknown,later_unknown,cleanup_verified)==(12,10,2)
  print(f'gpu_completion_failure_evidence: obs={version}, cases=14/14, workers=42, failed_attempts_unknown=12, known_results_preserved=14, later_unknown=10, published_cleanup_verified=2, reader_updates=0, pixel_difference=0, cpu_rgb_error={maximum}, alpha_error=0, replay=0, write_gate=blocked')
 print('scope=CR06_GPU_completion_publication_boundary; real_disk_full_power_loss_original_OBS_save_and_production_wire=unverified')
if __name__=='__main__':main()
