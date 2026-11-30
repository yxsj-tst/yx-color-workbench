"""Offline native GPU admission evidence verifier; does not execute requests."""
import argparse
import json
from pathlib import Path
import command_request_codec as codec
from command_result_codec import ProtocolError,validate,binding
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 path=REPO/'tests/reference/gpu-admission-gate-profile.v0.json';profile=load(path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-admission-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,file in [('profile_sha256',path),('executable_sha256',ROOT/'gpu-admission-gate-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect'),('input_shader_sha256',REPO/'tools/gpu_filter_identity.effect'),('obs_dll_sha256',host/'bin/64bit/obs.dll')]:assert result[key]==sha(file),key
  for name,digest in result['source_files'].items():assert sha(REPO/'tools'/name)==digest,name
  assert [r['case'] for r in result['results']]==profile['formats']
  maximum=0;rejections=nonmutating=native_rejections=0
  for row in result['results']:
   case=row['case'];target=folder/case['id'];assert row['returncode']==0
   for name,digest in row['files'].items():assert sha(target/name)==digest,name
   hello=load(target/'out-hello.json');assert hello==row['hello'] and hello['pid']==row['pid'];binding(hello['binding'])
   assert hello['revision']==hello['update_calls']==0
   final=json.loads(next(l for l in (target/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
   assert final['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
   assert final['destroyed_all'] and final['source_creations']==final['filter_creations']==1 and final['update_calls']==3
   raw=(target/'a.bin').read_bytes();assert raw==(target/'b.bin').read_bytes()
   previous=(target/'out-0-first.bin').read_bytes();assert previous==(target/'out-0-repeat.bin').read_bytes();baseline=previous
   revision=updates=0;value=100;clocks=(hello['frame_time'],hello['input_ticks'],hello['filter_ticks'])
   assert len(row['checks'])==len(profile['steps'])==21
   for index,check in enumerate(row['checks'],1):
    assert check['index']==index and check['name']==profile['steps'][index-1]
    before=check['server_before'];after=check['server_after']
    assert before['revision']==revision and before['mutation_count']==updates and before['state']=={'a':value,'b':0}
    if check['name']=='malformed':
     try:codec.decode(check['raw_request'])
     except ProtocolError:pass
     else:raise AssertionError('malformed request accepted')
     assert check['parse_rejected'] and check['response'] is None
    else:
     assert codec.decode(check['raw_request'])==check['message'];assert not check['parse_rejected'];validate(check['response'])
     if index in profile['applied'] or index in (10,20):assert check['response']['execution_status']=='accepted'
     else:assert check['response']['request_status']=='rejected';rejections+=1
    applied=index in profile['applied']
    if applied:
     revision+=1;updates+=1;value={9:50,15:25,17:100}[index]
    else:assert before==after;nonmutating+=1
    assert after['revision']==revision and after['mutation_count']==updates and after['state']=={'a':value,'b':0}
    ticket=load(target/f'out-request-{index}.json');native=load(target/f'out-response-{index}.json')
    assert ticket['attempt_apply']==(applied or str(index) in profile['native_rejections'])
    assert native==check['native'] and native['binding']==hello['binding'] and native['pid']==row['pid']
    assert native['applied']==applied and native['revision']==revision and native['update_calls']==updates
    if str(index) in profile['native_rejections']:assert native['reason']==profile['native_rejections'][str(index)];native_rejections+=1
    current=(native['frame_time'],native['input_ticks'],native['filter_ticks']);assert all(x>y for x,y in zip(current,clocks));clocks=current
    state=native['settings'][0];assert state['gain']==state['settings_gain']==value/100 and state['revision']==state['settings_revision']==revision and state['updates']==updates+1
    actual=(target/f'out-{index}-first.bin').read_bytes();assert actual==(target/f'out-{index}-repeat.bin').read_bytes()
    assert len(actual)==case['width']*case['height']*(8 if case['format']=='rgba16f' else 4)
    if not applied:assert actual==previous and check['unchanged']
    if index==17:assert actual==baseline
    rgb,alpha=pixel_errors(raw,actual,case,dict(gains=[value/100],enabled=True))
    assert rgb==check['error']['rgb'] and alpha==check['error']['alpha']
    assert rgb<=case['max_rgb'] and alpha==0;maximum=max(maximum,rgb);previous=actual
   assert revision==updates==3
  assert rejections==30 and nonmutating==36 and native_rejections==6
  print(f'gpu_gate_evidence: obs={version}, requests=42, updates=6, nonmutating_pixel_difference=0, nonmutating_steps=36, native_bypass_rejections=6/6, cpu_rgb_error={maximum}, alpha_error=0, identity_restore_equals_baseline=True')
 print('scope=existing_scratch_admission_trusted_lab_bridge_native_backstop; production_identity_authority_atomicity_and_delivery=unverified')
if __name__=='__main__':main()
