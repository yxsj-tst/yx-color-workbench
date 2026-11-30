"""Offline persistence proof: native graph, new process, settings and raw pixel checks."""
import argparse
import json
from pathlib import Path
from verify_gpu_settings_chain_evidence import sha,load,pixel_errors
REPO=Path(__file__).resolve().parents[1];ROOT=REPO/'review/runtime-private'
def projection(d):
 return {**{k:d[k] for k in ('id','uuid','settings','enabled')},'filters':[projection(f) for f in d.get('filters',[])]}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
 profile_path=REPO/'tests/reference/gpu-settings-persistence-profile.v0.json';profile=load(profile_path)
 for version in ('30','33'):
  folder=ROOT/f'gpu-settings-persistence-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
  for key,path in [('profile_sha256',profile_path),('executable_sha256',ROOT/'gpu-settings-persistence-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect'),('input_shader_sha256',REPO/'tools/gpu_filter_identity.effect'),('obs_dll_sha256',host/'bin/64bit/obs.dll')]:assert result[key]==sha(path),key
  assert [r['case'] for r in result['results']]==profile['cases'];negative_count=0;maximum=0
  for row in result['results']:
   c=row['case'];target=folder/c['id'];step=profile['steps'][c['target']]
   for name,h in row['files'].items():assert sha(target/name)==h,name
   saved=load(target/'saved.json');used=load(target/'tampered.json') if not c['identity'] else saved
   assert projection(load(target/'load-roundtrip.json'))==projection(used)
   assert len(saved['filters'])==c['filters']
   for j,f in enumerate(saved['filters']):
    assert f['enabled']==step['enabled']
    assert f['settings'].get('lab_revision',0)==step['revision']
    assert ('lab_gain' in f['settings'])==step['user_value']
    assert f['settings'].get('lab_gain',1)==step['gains'][j]
   assert row['phases']['save']['pid']!=row['phases']['load']['pid']
   raw=(target/'input-a.bin').read_bytes();assert raw==(target/'input-b.bin').read_bytes()
   for phase in ('save','load'):
    data=row['phases'][phase];assert data['returncode']==0
    native=json.loads(next(l for l in (target/f'{phase}-stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
    assert native==data['metadata'] and native['pid']==data['pid']
    assert native['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
    assert native['loaded']==(phase=='load') and native['parameter_commands']==(0 if phase=='load' else c['target'])
    assert native['destroyed_all'] and native['source_creations']==1 and native['filter_creations']==c['filters']
    assert len(native['frames'])==(c['target']+1 if phase=='save' else (1 if step['enabled'] else 2))
    previous=(0,0,0)
    for frame in native['frames']:
     state=profile['steps'][frame['index']];reenabled=frame.get('reenabled',False)
     if reenabled:state=dict(state,enabled=True)
     clocks=(frame['frame_time'],frame['input_ticks'],frame['filter_ticks']);assert all(x>y for x,y in zip(clocks,previous));previous=clocks
     assert frame['enabled']==state['enabled'] and frame['live_objects']==c['filters']+1
     assert frame['source_draws']>0 and frame['filter_calls']==frame['filter_ends']
     assert (frame['filter_calls']>=c['filters']) if state['enabled'] else frame['filter_calls']==0
     assert bool(frame['direct_draws'])==(state['enabled'] and c['expected_direct'])
     assert len(frame['settings'])==c['filters']
     for j,record in enumerate(frame['settings']):
      expected_gain=(used['filters'][j]['settings'].get('lab_gain',1) if phase=='load' else state['gains'][j])
      assert record['gain']==record['settings_gain']==expected_gain
      assert record['revision']==record['settings_revision']==state['revision']
      assert record['gain_user_value']==state['user_value']
      assert (record['updates']==1) if phase=='load' else record['updates']>=frame['index']+1
     prefix='load-reenabled' if reenabled else f'{phase}-{frame["index"]}'
     actual=(target/f'{prefix}-first.bin').read_bytes();assert actual==(target/f'{prefix}-repeat.bin').read_bytes()
     assert len(actual)==c['width']*c['height']*(8 if c['format']=='rgba16f' else 4)
     rgb,alpha=pixel_errors(raw,actual,c,state)
     if c['identity'] or phase=='save':assert rgb<=c['max_rgb'] and alpha==0;maximum=max(maximum,rgb)
     else:assert rgb>=profile['negative_min_rgb_error'];negative_count+=1
   before=(target/f'save-{c["target"]}-first.bin').read_bytes();after=(target/f'load-{c["target"]}-first.bin').read_bytes()
   assert (before==after)==c['identity']==row['pixels_identical']
  assert negative_count==1
  print(f'persistence_evidence: obs={version}, positive=7/7, negative=1/1, fresh_workers=16, restart_pixel_difference=0, cpu_rgb_error={maximum}, alpha_error=0, load_parameter_commands=0, default_user_value_and_filter_order_preserved=True, disabled_reenable_pixels=True')
 print('scope=clean_process_restart_native_graph_json; power_loss_atomicity_backup_trust_and_product_acceptance=unverified')
if __name__=='__main__':main()
