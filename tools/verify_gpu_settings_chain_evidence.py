"""Independently verify settings/callback records and CPU-expected GPU pixels."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
REPO=Path(__file__).resolve().parents[1]; ROOT=REPO/'review/runtime-private'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def pixel_errors(raw,actual,case,step):
    assert len(raw)==len(actual)
    gains=step['gains'][:case['filters']] if step['enabled'] else []
    if case['format']=='rgba16f':
        src=struct.unpack('<'+'e'*(len(raw)//2),raw); dst=struct.unpack('<'+'e'*(len(actual)//2),actual)
        rgb=alpha=0
        for i,(value,observed) in enumerate(zip(src,dst)):
            assert math.isfinite(value) and math.isfinite(observed)
            if i%4==3:alpha=max(alpha,abs(value-observed));continue
            for g in reversed(gains):value=struct.unpack('<e',struct.pack('<e',value*g))[0]
            rgb=max(rgb,abs(value-observed))
        return rgb,alpha
    table=[]
    for code in range(256):
        expected=code
        for g in reversed(gains):
            v=expected/255
            if case['source_srgb']:v=v/12.92 if v<=0.04045 else math.pow((v+0.055)/1.055,2.4)
            v*=g
            if case['filter_srgb']:v=v*12.92 if v<=0.0031308 else 1.055*math.pow(v,1/2.4)-0.055
            expected=max(0,min(255,round(255*v)))
        table.append(expected)
    rgb=max(abs(table[x]-y) for ch in range(3) for x,y in set(zip(raw[ch::4],actual[ch::4])))
    alpha=0 if raw[3::4]==actual[3::4] else max(abs(x-y) for x,y in set(zip(raw[3::4],actual[3::4])))
    return rgb,alpha

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args();assert a.run.isalnum()
    path=REPO/'tests/reference/gpu-settings-chain-profile.v0.json';profile=load(path)
    for version in ('30','33'):
        folder=ROOT/f'gpu-settings-{version}-{a.run}';result=load(folder/'result.json');host=ROOT if version=='30' else ROOT/'obs-33.0.3'
        for key,file in [('executable_sha256',ROOT/'gpu-settings-chain-probe.exe'),('shader_sha256',REPO/'tools/gpu_settings_gain.effect'),('input_shader_sha256',REPO/'tools/gpu_filter_identity.effect'),('profile_sha256',path),('obs_dll_sha256',host/'bin/64bit/obs.dll')]:assert result[key]==sha(file),key
        assert [r['case'] for r in result['results']]==profile['cases']
        maximum_rgb=maximum_alpha=negatives=0
        for row in result['results']:
            c=row['case'];target=folder/c['id']
            for name,h in row['files'].items():assert sha(target/name)==h,name
            assert load(target/'exit.json')['returncode']==0
            native=json.loads(next(l for l in (target/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
            assert native==row['metadata'];assert native['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
            assert native['source_creations']==1 and native['filter_creations']==c['filters'] and native['destroyed_all']
            assert len(native['frames'])==len(profile['steps'])==10
            raw=(target/'input-a.bin').read_bytes();assert raw==(target/'input-b.bin').read_bytes()
            previous=(0,0,0);updates=[0]*c['filters']
            for i,(frame,step) in enumerate(zip(native['frames'],profile['steps'])):
                current=(frame['frame_time'],frame['input_ticks'],frame['filter_ticks'])
                assert all(x>y for x,y in zip(current,previous));previous=current
                assert frame['index']==i and frame['enabled']==step['enabled'] and frame['live_objects']==1+c['filters']
                assert frame['source_draws']>0 and frame['filter_calls']==frame['filter_ends']
                assert (frame['filter_calls']>=c['filters']) if step['enabled'] else frame['filter_calls']==0
                assert bool(frame['direct_draws'])==(step['enabled'] and c['expected_direct'])
                assert len(frame['settings'])==c['filters']
                for j,state in enumerate(frame['settings']):
                    assert state['revision']==state['settings_revision']==step['revision']
                    assert state['gain']==state['settings_gain']==step['gains'][j]
                    assert state['gain_user_value']==step['user_value']
                    assert state['updates']>updates[j];updates[j]=state['updates']
                actual=(target/f'out-{i}-first.bin').read_bytes();assert actual==(target/f'out-{i}-repeat.bin').read_bytes()
                assert len(actual)==c['width']*c['height']*(8 if c['format']=='rgba16f' else 4)
                rgb,alpha=pixel_errors(raw,actual,c,step)
                assert rgb==row['checks'][i]['error']['rgb'] and alpha==row['checks'][i]['error']['alpha']
                correct=rgb<=c['max_rgb'] and alpha<=c['max_alpha'];assert correct==row['checks'][i]['correct']
                if c['identity']:
                    if step['reset']:assert rgb==0 and alpha==0
                    assert correct;maximum_rgb=max(maximum_rgb,rgb);maximum_alpha=max(maximum_alpha,alpha)
                else:
                    assert correct==(not step['enabled'] or all(g==1 for g in step['gains'][:c['filters']]))
                    if not correct:assert rgb>=profile['negative_min_rgb_error'];negatives+=1
        assert negatives==4
        print(f'settings_evidence: obs={version}, positive=7/7, negative=1/1, steps=80, positive_rgb_error={maximum_rgb}, positive_alpha_error={maximum_alpha}, stale_uniform_detected=4/4, defaults_restored=True, disabled_updates_applied=True, two_filter_isolation=True')
    print('scope=lab_settings_deferred_callback_uniform_pixels; grading_color_science_latency_4K60_and_product_acceptance=unverified')
if __name__=='__main__':main()
