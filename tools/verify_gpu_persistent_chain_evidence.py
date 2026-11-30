"""Offline verification of persistent source/filter raw readbacks and tick records."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
REPO=Path(__file__).resolve().parents[1]
ROOT=REPO/'review/runtime-private'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def delta(a,b,fmt):
    assert len(a)==len(b)
    if a==b: return 0,0
    if fmt=='rgba16f':
        a=struct.unpack('<'+'e'*(len(a)//2),a); b=struct.unpack('<'+'e'*(len(b)//2),b)
    rgb=alpha=0
    for i,(x,y) in enumerate(zip(a,b)):
        assert math.isfinite(x) and math.isfinite(y)
        if i%4==3: alpha=max(alpha,abs(x-y))
        else: rgb=max(rgb,abs(x-y))
    return rgb,alpha
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True)
    args=p.parse_args(); assert args.run.isalnum()
    profile_path=REPO/'tests/reference/gpu-persistent-chain-profile.v0.json'; profile=read(profile_path)
    for version in ('30','33'):
        folder=ROOT/f'gpu-persistent-{version}-{args.run}'; result=read(folder/'result.json')
        host=ROOT if version=='30' else ROOT/'obs-33.0.3'
        for key,path in [('profile_sha256',profile_path),('executable_sha256',ROOT/'gpu-persistent-chain-probe.exe'),('shader_sha256',REPO/'tools/gpu_filter_identity.effect'),('obs_dll_sha256',host/'bin/64bit/obs.dll')]: assert result[key]==sha(path),key
        assert [r['case'] for r in result['results']]==profile['cases']
        max_rgb=max_alpha=negative_detected=0
        for row in result['results']:
            c=row['case']; target=folder/c['id']
            for name,h in row['files'].items(): assert sha(target/name)==h,name
            assert read(target/'exit.json')['returncode']==0
            native=json.loads(next(l for l in (target/'stdout.txt').read_text().splitlines() if l.startswith('{"runtime":')))
            assert native==row['metadata']
            assert native['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
            assert native['source_creations']==1 and native['filter_creations']==c['filters'] and native['destroyed_all']
            assert len(native['frames'])==len(profile['steps'])==9
            inputs={k:(target/f'input-{k}.bin').read_bytes() for k in ('a','b')}
            assert inputs['a']!=inputs['b']
            previous_time=previous_tick=previous_filter_tick=0
            for i,(f,step) in enumerate(zip(native['frames'],profile['steps'])):
                assert f['index']==i and f['enabled']==step['enabled']
                assert f['frame_time']>previous_time and f['input_ticks']>previous_tick and f['filter_ticks']>previous_filter_tick
                previous_time,previous_tick,previous_filter_tick=f['frame_time'],f['input_ticks'],f['filter_ticks']
                assert f['live_objects']==1+c['filters'] and f['source_draws']>0
                assert f['filter_calls']==f['filter_ends']
                assert (f['filter_calls']>=c['filters']) if step['enabled'] else f['filter_calls']==0
                assert bool(f['direct_draws'])==(step['enabled'] and c['expected_direct'])
                raw=(target/f'out-{i}-first.bin').read_bytes()
                assert raw==(target/f'out-{i}-repeat.bin').read_bytes()
                assert len(raw)==c['width']*c['height']*(8 if c['format']=='rgba16f' else 4)
                rgb,alpha=delta(inputs[step['input']],raw,c['format'])
                correct=rgb<=c['max_rgb'] and alpha<=c['max_alpha']
                assert correct==row['checks'][i]['correct']
                assert rgb==row['checks'][i]['error']['rgb'] and alpha==row['checks'][i]['error']['alpha']
                if c['identity']:
                    assert correct; max_rgb=max(max_rgb,rgb); max_alpha=max(max_alpha,alpha)
                else:
                    assert correct==(step['input']=='a')
                    if not correct: assert rgb>=profile['negative_min_rgb_error']; negative_detected+=1
        assert negative_detected==4
        print(f'persistent_evidence: obs={version}, positive=7/7, negative=1/1, stale_frames_detected=4/4, frames=72, positive_rgb_error={max_rgb}, positive_alpha_error={max_alpha}, same_frame_repeat=True, source_and_filter_ticks_advanced=True')
    print('scope=synthetic_persistent_graph_across_real_video_ticks; camera_program_output_4K60_and_product_acceptance=unverified')
if __name__=='__main__': main()
