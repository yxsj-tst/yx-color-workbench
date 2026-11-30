"""Private lab settings -> deferred callback -> shader gain probe, not grading behavior."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
from run_context_gate_probe import ROOT,digest,load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1]
PROFILE=REPO/'tests/reference/gpu-settings-chain-profile.v0.json'
def expected_pixels(raw,case,step):
    gains=step['gains'][:case['filters']] if step['enabled'] else []
    if case['format']=='rgba16f':
        values=list(struct.unpack('<'+'e'*(len(raw)//2),raw))
        for gain in reversed(gains):
            values=[struct.unpack('<e',struct.pack('<e',v*gain))[0] if i%4!=3 else v for i,v in enumerate(values)]
        return struct.pack('<'+'e'*len(values),*values)
    for gain in reversed(gains):
        table=[]
        for code in range(256):
            v=code/255
            if case['source_srgb']: v=v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
            v*=gain
            if case['filter_srgb']: v=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
            table.append(max(0,min(255,round(v*255))))
        mapped=bytearray(raw.translate(bytes(table)));mapped[3::4]=raw[3::4];raw=bytes(mapped)
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',choices=['30','33'],required=True);p.add_argument('--run',required=True);p.add_argument('--case',default='all')
    args=p.parse_args();assert re.fullmatch('[a-zA-Z0-9]+',args.run)
    profile=load(PROFILE);profile_sha=digest(PROFILE)
    cases=[c for c in profile['cases'] if args.case in ('all',c['id'])];assert cases
    directory=ROOT/f'gpu-settings-{args.version}-{args.run}';directory.mkdir(exist_ok=False)
    host=ROOT if args.version=='30' else ROOT/'obs-33.0.3';exe=ROOT/'gpu-settings-chain-probe.exe';shader=REPO/'tools/gpu_settings_gain.effect'
    rows=[]
    for case in cases:
        target=directory/case['id'];target.mkdir();raw=fixture_pixels(case)
        (target/'input-a.bin').write_bytes(raw);(target/'input-b.bin').write_bytes(raw)
        command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,target/'input-a.bin',target/'input-b.bin',target/'out',case['width'],case['height'],case['format'],int(case['custom']),int(case['source_srgb']),int(case['filter_srgb']),int(case['allow_direct']),case['filters'],0,1,int(not case['identity'])]))
        run=subprocess.run(command,cwd=host/'bin/64bit',capture_output=True,timeout=30)
        (target/'stdout.txt').write_bytes(run.stdout);(target/'stderr.txt').write_bytes(run.stderr);(target/'exit.json').write_text(json.dumps(dict(returncode=run.returncode)))
        assert run.returncode==0,f'{case["id"]}: native exit {run.returncode}; inspect {target}'
        native=json.loads(next(l for l in run.stdout.decode(errors='replace').splitlines() if l.startswith('{"runtime":')))
        assert native['runtime'].startswith('30.0.0' if args.version=='30' else '33.0.3')
        assert native['source_creations']==1 and native['filter_creations']==case['filters'] and native['destroyed_all']
        assert len(native['frames'])==len(profile['steps'])
        prior_time=prior_tick=prior_filter_tick=0;checks=[]
        for i,(frame,step) in enumerate(zip(native['frames'],profile['steps'])):
            assert frame['frame_time']>prior_time and frame['input_ticks']>prior_tick and frame['filter_ticks']>prior_filter_tick
            prior_time,prior_tick,prior_filter_tick=frame['frame_time'],frame['input_ticks'],frame['filter_ticks']
            assert frame['enabled']==step['enabled'] and frame['live_objects']==1+case['filters']
            assert frame['filter_calls']==frame['filter_ends']
            assert (frame['filter_calls']>=case['filters']) if step['enabled'] else frame['filter_calls']==0
            assert bool(frame['direct_draws'])==(step['enabled'] and case['expected_direct'])
            for j,state in enumerate(frame['settings']):
                assert state['gain']==state['settings_gain']==step['gains'][j]
                assert state['revision']==state['settings_revision']==step['revision']
                assert state['gain_user_value']==step['user_value']
                assert state['updates']>=i+1
            actual=(target/f'out-{i}-first.bin').read_bytes();assert actual==(target/f'out-{i}-repeat.bin').read_bytes()
            expected=expected_pixels(raw,case,step);measurement=errors(expected,actual,case['format'])
            correct=measurement['rgb']<=case['max_rgb'] and measurement['alpha']<=case['max_alpha']
            if case['identity']:assert correct,f'{case["id"]} step {i}: {measurement}'
            else:
                wanted=not step['enabled'] or all(g==1 for g in step['gains'][:case['filters']])
                assert correct==wanted
                if not correct:assert measurement['rgb']>=profile['negative_min_rgb_error']
            checks.append(dict(index=i,error=measurement,correct=correct))
        rows.append(dict(case=case,metadata=native,checks=checks,files={p.name:digest(p) for p in target.iterdir() if p.is_file()}))
        print(f'settings_case: obs={args.version}, case={case["id"]}, steps=10, settings_callback_pixel_checked=True, negative={not case["identity"]}',flush=True)
    assert digest(PROFILE)==profile_sha
    (directory/'result.json').write_text(json.dumps(dict(version=args.version,results=rows,profile_sha256=profile_sha,executable_sha256=digest(exe),shader_sha256=digest(shader),input_shader_sha256=digest(REPO/'tools/gpu_filter_identity.effect'),obs_dll_sha256=digest(host/'bin/64bit/obs.dll')),indent=2),encoding='utf-8')
    print(f'settings_summary: obs={args.version}, positive={sum(r["case"]["identity"] for r in rows)}, negative={sum(not r["case"]["identity"] for r in rows)}, steps={len(rows)*10}, obs64_launched=0',flush=True)
if __name__=='__main__':main()
