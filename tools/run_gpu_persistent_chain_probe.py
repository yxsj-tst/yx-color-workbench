"""Same native source/filter instances across actual libobs video ticks."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from run_context_gate_probe import ROOT, digest, load
from run_gpu_filter_chain_probe import fixture_pixels
from run_gpu_identity_probe import errors
REPO=Path(__file__).resolve().parents[1]
PROFILE=REPO/'tests/reference/gpu-persistent-chain-profile.v0.json'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--version',choices=['30','33'],required=True)
    p.add_argument('--run',required=True)
    p.add_argument('--case',default='all')
    args=p.parse_args(); assert re.fullmatch('[a-zA-Z0-9]+',args.run)
    profile=load(PROFILE); profile_hash=digest(PROFILE)
    selected=[c for c in profile['cases'] if args.case in ('all',c['id'])]; assert selected
    directory=ROOT/f'gpu-persistent-{args.version}-{args.run}'; directory.mkdir(exist_ok=False)
    host=ROOT if args.version=='30' else ROOT/'obs-33.0.3'
    exe=ROOT/'gpu-persistent-chain-probe.exe'; shader=REPO/'tools/gpu_filter_identity.effect'
    rows=[]
    for case in selected:
        target=directory/case['id']; target.mkdir()
        a,b=fixture_pixels(case),fixture_pixels(case,True)
        if case["format"]=="rgba16f":
            b=b"".join(a[k+2:k+6]+a[k:k+2]+a[k+6:k+8] for k in range(0,len(a),8))
        assert a!=b
        (target/'input-a.bin').write_bytes(a); (target/'input-b.bin').write_bytes(b)
        command=list(map(str,[exe,host/'bin/64bit',host/'data/libobs',shader,target/'input-a.bin',target/'input-b.bin',target/'out',case['width'],case['height'],case['format'],int(case['custom']),int(case['source_srgb']),int(case['filter_srgb']),int(case['allow_direct']),case['filters'],0,1,int(not case['identity'])]))
        run=subprocess.run(command,cwd=host/'bin/64bit',capture_output=True,timeout=30)
        (target/'stdout.txt').write_bytes(run.stdout); (target/'stderr.txt').write_bytes(run.stderr)
        (target/'exit.json').write_text(json.dumps(dict(returncode=run.returncode)))
        assert run.returncode==0, f'{case["id"]}: native exit {run.returncode}; inspect {target}'
        native=json.loads(next(l for l in run.stdout.decode(errors='replace').splitlines() if l.startswith('{"runtime":')))
        assert native['runtime'].startswith('30.0.0' if args.version=='30' else '33.0.3')
        assert native['source_creations']==1 and native['filter_creations']==case['filters'] and native['destroyed_all']
        assert len(native['frames'])==len(profile['steps'])
        checks=[]; prior_time=prior_tick=0
        for i,(frame,step) in enumerate(zip(native['frames'],profile['steps'])):
            assert frame['frame_time']>prior_time and frame['input_ticks']>prior_tick
            prior_time,prior_tick=frame['frame_time'],frame['input_ticks']
            assert frame['enabled']==step['enabled'] and frame['live_objects']==1+case['filters']
            assert frame['filter_calls']==frame['filter_ends']
            assert (frame['filter_calls']>=case['filters']) if step['enabled'] else frame['filter_calls']==0
            assert bool(frame['direct_draws']) == (step['enabled'] and case['expected_direct'])
            first=(target/f'out-{i}-first.bin').read_bytes(); repeat=(target/f'out-{i}-repeat.bin').read_bytes()
            assert first==repeat, 'same-frame repeat differs'
            expected=a if step['input']=='a' else b
            measure=errors(expected,first,case['format'])
            correct=measure['rgb']<=case['max_rgb'] and measure['alpha']<=case['max_alpha']
            if case['identity']: assert correct, f'{case["id"]} stale/incorrect frame {i}: {measure}'
            else:
                assert correct == (step['input']=='a')
                if not correct: assert measure['rgb']>=profile['negative_min_rgb_error']
            checks.append(dict(index=i,correct=correct,error=measure))
        row=dict(case=case,metadata=native,checks=checks,files={p.name:digest(p) for p in target.iterdir() if p.is_file()})
        rows.append(row)
        print(f'persistent_case: obs={args.version}, case={case["id"]}, frames=9, same_graph=True, unexpected_frames=0, negative_detected={not case["identity"]}',flush=True)
    assert digest(PROFILE)==profile_hash
    result=dict(version=args.version,results=rows,profile_sha256=profile_hash,executable_sha256=digest(exe),shader_sha256=digest(shader),obs_dll_sha256=digest(host/'bin/64bit/obs.dll'))
    (directory/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(f'persistent_summary: obs={args.version}, positive={sum(r["case"]["identity"] for r in rows)}, negative={sum(not r["case"]["identity"] for r in rows)}, frames={len(rows)*9}, obs64_launched=0',flush=True)
if __name__=='__main__': main()
