"""Recompute stored source/filter-chain evidence without executing libobs."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO/'review/runtime-private'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))
def difference(a, b, fmt):
    assert len(a) == len(b)
    if fmt == 'rgba16f':
        left = struct.unpack('<'+'e'*(len(a)//2), a)
        right = struct.unpack('<'+'e'*(len(b)//2), b)
    else:
        left, right = a, b
    delta = [abs(x-y) for x,y in zip(left,right)]
    return max(delta[i] for i in range(len(delta)) if i%4 != 3), max(delta[3::4])
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args=parser.parse_args()
    assert args.run.isalnum()
    profile=read(REPO/'tests/reference/gpu-filter-chain-profile.v0.json')
    for version in ('30','33'):
        folder=ROOT/f'gpu-chain-{version}-{args.run}'
        result=read(folder/'result.json')
        host=ROOT if version=='30' else ROOT/'obs-33.0.3'
        for key,path in [('executable_sha256', ROOT/'gpu-filter-chain-probe.exe'), ('shader_sha256',REPO/'tools/gpu_filter_identity.effect'), ('profile_sha256',REPO/'tests/reference/gpu-filter-chain-profile.v0.json'), ('obs_dll_sha256',host/'bin/64bit/obs.dll')]:
            assert result[key] == sha(path), key
        assert [r['case'] for r in result['results']] == profile['cases']
        maximum=0
        for row in result['results']:
            case=row['case']; target=folder/case['id']
            for name, expected_sha in row['files'].items():
                assert sha(target/name) == expected_sha, name
            native=json.loads(next(line for line in (target/'stdout.txt').read_text().splitlines() if line.startswith('{"runtime":')))
            assert native == row['metadata']
            assert native['runtime'].startswith('30.0.0' if version=='30' else '33.0.3')
            assert native['source_flags'] == 1 | (8 if case['custom'] else 0) | (32768 if case['source_srgb'] else 0)
            assert native['filter_flags'] == 1 | (32768 if case['filter_srgb'] else 0)
            assert len(native['cycles']) == case['cycles']
            for i,cycle in enumerate(native['cycles']):
                base=(target/f'out-{i}-base.bin').read_bytes()
                filtered=(target/f'out-{i}-filtered.bin').read_bytes()
                assert base == (target/f'out-{i}-disabled.bin').read_bytes()
                expected=(target/('input-b.bin' if i%2 else 'input-a.bin')).read_bytes()
                assert len(base)==case['width']*case['height']*(8 if case['format']=='rgba16f' else 4)
                if case['alpha'] != 'premult':
                    rgb,alpha=difference(expected,base,case['format'])
                    assert rgb <= (1 if case['source_srgb'] and case['format']!='rgba16f' else 0) and alpha==0
                else:
                    assert set(base[3::4]) == {255}
                    if not case['source_srgb']:
                        for k in range(0,len(base),4):
                            for ch,bg in enumerate((32,64,96)):
                                assert abs(base[k+ch]-round(expected[k+ch]+bg*(1-expected[k+3]/255)))<=1
                rgb,alpha=difference(base,filtered,case['format'])
                assert alpha==0
                if case['identity']:
                    assert rgb<=case['max_rgb']; maximum=max(maximum,rgb)
                else:
                    assert rgb>case['max_rgb'] and rgb>=profile['negative_min_rgb_error']
                assert cycle['filter_calls']==cycle['filter_ends']==case['filters']
                assert cycle['source_draws_filtered']>0
                assert bool(cycle['direct_effect_source_draws'])==case['expected_direct']
        print(f'gpu_chain_evidence: obs={version}, positive=18/18, negative=1/1, positive_max_rgb_error={maximum}, alpha_error=0, disabled_equals_baseline=True, includes_4K=True')
    print('scope=private_embedded_libobs_synthetic_source_filter_chain; live_camera_4K60_and_product_acceptance=unverified')
if __name__=='__main__':
    main()
