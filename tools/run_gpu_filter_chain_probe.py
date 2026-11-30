"""Private synthetic sources through actual libobs source/filter rendering APIs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from run_context_gate_probe import ROOT, digest, load
from run_gpu_identity_probe import pixels, errors

REPO = Path(__file__).resolve().parents[1]
PROFILE = REPO/'tests/reference/gpu-filter-chain-profile.v0.json'


def fixture_pixels(case, alternate=False):
    raw = bytearray(pixels(case, alternate))
    if case['format'] == 'rgba16f':
        return bytes(raw)
    if case['alpha'] == 'opaque':
        raw[3::4] = b'\xff'*(len(raw)//4)
    elif case['alpha'] == 'premult':
        for index in range(0, len(raw), 4):
            alpha = raw[index+3]/255
            for channel in range(3):
                value = raw[index+channel]/255
                if case['source_srgb']:
                    value = value/12.92 if value <= 0.04045 else ((value+0.055)/1.055)**2.4
                    value *= alpha
                    value = 12.92*value if value <= 0.0031308 else 1.055*value**(1/2.4)-0.055
                else:
                    value *= alpha
                raw[index+channel] = round(value*255)
    return bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--case', default='all')
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    profile = load(PROFILE)
    selected = [case for case in profile['cases'] if args.case in ('all', case['id'])]
    assert selected
    directory = ROOT/f'gpu-chain-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    executable, shader = ROOT/'gpu-filter-chain-probe.exe', REPO/'tools/gpu_filter_identity.effect'
    expected_profile_sha = digest(PROFILE)
    rows = []
    for case in selected:
        target = directory/case['id']
        target.mkdir()
        a, b = fixture_pixels(case), fixture_pixels(case, True)
        (target/'input-a.bin').write_bytes(a); (target/'input-b.bin').write_bytes(b)
        command = [str(executable), str(host/'bin/64bit'), str(host/'data/libobs'), str(shader),
            str(target/'input-a.bin'), str(target/'input-b.bin'), str(target/'out'), str(case['width']), str(case['height']),
            case['format'], str(int(case['custom'])), str(int(case['source_srgb'])), str(int(case['filter_srgb'])),
            str(int(case['allow_direct'])), str(case['filters']), str(int(case['alpha']=='premult')), str(case['cycles'])]
        run = subprocess.run(command, cwd=host/'bin/64bit', capture_output=True, timeout=30)
        (target/'stdout.txt').write_bytes(run.stdout); (target/'stderr.txt').write_bytes(run.stderr)
        assert run.returncode == 0, f'{case["id"]}: native worker failed, inspect {target}'
        metadata = json.loads(next(line for line in run.stdout.decode('utf-8', errors='replace').splitlines() if line.startswith('{"runtime":')))
        assert metadata['runtime'].startswith('30.0.0' if args.version=='30' else '33.0.3')
        assert metadata['source_flags'] == 1 | (8 if case['custom'] else 0) | (32768 if case['source_srgb'] else 0)
        assert metadata['filter_flags'] == 1 | (32768 if case['filter_srgb'] else 0)
        checks = []
        for cycle, native in enumerate(metadata['cycles']):
            base = (target/f'out-{cycle}-base.bin').read_bytes()
            filtered = (target/f'out-{cycle}-filtered.bin').read_bytes()
            disabled = (target/f'out-{cycle}-disabled.bin').read_bytes()
            expected = b if cycle%2 else a
            assert base == disabled, 'disabled filter changed output'
            if case['alpha'] != 'premult':
                source_error = errors(expected, base, case['format'])
                assert source_error['rgb'] <= (1 if case['source_srgb'] and case['format']!='rgba16f' else 0)
                assert source_error['alpha'] == 0
            else:
                source_error = None
                assert set(base[3::4]) == {255}, 'opaque background alpha not preserved'
                if not case['source_srgb']:
                    for index in range(0, len(base), 4):
                        alpha = expected[index+3]/255
                        for channel, background in enumerate((32,64,96)):
                            wanted = min(255, round(expected[index+channel]+background*(1-alpha)))
                            assert abs(base[index+channel]-wanted) <= 1, 'premult linear reference mismatch'
            measurement = errors(base, filtered, case['format'])
            identity = measurement['rgb'] <= case['max_rgb'] and measurement['alpha'] <= case['max_alpha']
            assert identity == case['identity'], f'{case["id"]}: filter identity error {measurement}'
            if not case['identity']:
                assert measurement['rgb'] >= profile['negative_min_rgb_error']
            assert measurement['alpha'] == 0
            assert native['filter_calls'] == native['filter_ends'] == case['filters']
            assert bool(native['direct_effect_source_draws']) == case['expected_direct']
            checks.append(dict(cycle=cycle, source_error=source_error, filter_error=measurement, identity_within_limit=identity))
        row = dict(case=case, metadata=metadata, checks=checks, files={p.name:digest(p) for p in target.iterdir() if p.is_file()})
        (target/'result.json').write_text(json.dumps(row, indent=2), encoding='utf-8')
        rows.append(row)
        print(f'gpu_chain_case: obs={args.version}, case={case["id"]}, max_rgb_error={max(c["filter_error"]["rgb"] for c in checks)}, alpha_error=0, direct={case["expected_direct"]}, identity={case["identity"]}', flush=True)
    assert digest(PROFILE) == expected_profile_sha
    result = dict(version=args.version, results=rows, executable_sha256=digest(executable), shader_sha256=digest(shader),
                  profile_sha256=expected_profile_sha, obs_dll_sha256=digest(host/'bin/64bit/obs.dll'))
    (directory/'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'gpu_chain_summary: obs={args.version}, positive={sum(r["case"]["identity"] for r in rows)}, negative={sum(not r["case"]["identity"] for r in rows)}, source_filter_api=True, obs64_launched=0', flush=True)


if __name__ == '__main__':
    main()
