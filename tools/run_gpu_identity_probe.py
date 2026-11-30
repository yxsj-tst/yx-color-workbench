"""D3D11 texture/effect/readback baseline, no OBS process, source/filter or camera."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess

from run_context_gate_probe import ROOT, digest, load

REPO = Path(__file__).resolve().parents[1]
PROFILE = REPO/'tests/reference/gpu-identity-profile.v0.json'


def pixels(case, alternate=False):
    width, height = case['width'], case['height']
    raw = bytearray()
    if case['format'] == 'rgba16f':
        values = [-2.0, -0.5, -0.0, 0.0, 0.00390625, 0.18, 0.5, 1.0, 2.0, 4.0]
        for y in range(height):
            for x in range(width):
                raw.extend(struct.pack('<4e', values[(x+y)%len(values)], values[(3*x+y)%len(values)],
                                       values[(x+2*y)%len(values)], (0.0, 0.25, 0.5, 1.0)[(x+y)%4]))
    else:
        alpha = [0, 1, 64, 128, 192, 254, 255]
        for y in range(height):
            row = bytearray()
            # RGB pattern repeats every 256; alpha does too so large frames are
            # deterministic without per-pixel Python allocation at 4K.
            for x in range(256):
                rgba = [x, (3*x+17*y)%256, 255-x, alpha[((x%256)+y)%len(alpha)]]
                if alternate:
                    rgba = [255-value for value in rgba]
                if case['format'] == 'bgra8':
                    rgba = [rgba[2], rgba[1], rgba[0], rgba[3]]
                row.extend(rgba)
            raw.extend(row*(width//256)+row[:(width%256)*4])
    return bytes(raw)


def errors(expected, actual, format_name):
    assert len(actual) == len(expected)
    if expected == actual:
        return dict(rgb=0, alpha=0, different_components=0)
    left = struct.unpack('<'+'e'*(len(expected)//2), expected) if format_name == 'rgba16f' else expected
    right = struct.unpack('<'+'e'*(len(actual)//2), actual) if format_name == 'rgba16f' else actual
    rgb, alpha, different = 0, 0, 0
    for index, (a, b) in enumerate(zip(left, right)):
        assert math.isfinite(a) and math.isfinite(b), 'nonfinite GPU result'
        error = abs(a-b)
        if index%4 == 3:
            alpha = max(alpha, error)
        else:
            rgb = max(rgb, error)
        different += int(a != b)
    return dict(rgb=rgb, alpha=alpha, different_components=different)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['30', '33'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--case', default='all')
    args = parser.parse_args()
    assert re.fullmatch('[a-zA-Z0-9]+', args.run)
    profile = load(PROFILE)
    selected = [case for case in profile['cases'] if args.case in ('all', case['id'])]
    assert selected, 'unknown GPU case'
    directory = ROOT/f'gpu-identity-{args.version}-{args.run}'
    directory.mkdir(exist_ok=False)
    host = ROOT if args.version == '30' else ROOT/'obs-33.0.3'
    bin_path = host/'bin/64bit'
    executable, effect = ROOT/'gpu-identity-probe.exe', REPO/'tools/gpu_identity.effect'
    profile_sha = digest(PROFILE)
    results = []
    for case in selected:
        case_dir = directory/case['id']
        case_dir.mkdir()
        a, b = pixels(case), pixels(case, True)
        (case_dir/'input-a.bin').write_bytes(a)
        (case_dir/'input-b.bin').write_bytes(b)
        prefix = case_dir/'readback'
        command = [str(executable), str(bin_path), str(effect), str(case_dir/'input-a.bin'), str(case_dir/'input-b.bin'),
                   str(prefix), str(case['width']), str(case['height']), case['format'], str(int(case['sampling_srgb'])),
                   str(int(case['output_srgb'])), str(case['passes']), str(case['cycles'])]
        run = subprocess.run(command, cwd=bin_path, capture_output=True, timeout=30)
        (case_dir/'stdout.txt').write_bytes(run.stdout)
        (case_dir/'stderr.txt').write_bytes(run.stderr)
        assert run.returncode == 0, f'{case["id"]}: GPU worker failed; inspect {case_dir}'
        lines = run.stdout.decode('utf-8', errors='replace').splitlines()
        metadata = json.loads(next(line for line in lines if line.startswith('{"runtime":')))
        assert metadata['runtime'].startswith('30.0.0' if args.version == '30' else '33.0.3')
        assert metadata['sample_srgb'] == case['sampling_srgb'] and metadata['framebuffer_srgb'] == case['output_srgb']
        checks = []
        limit = profile['limits'][case['profile']]
        for cycle in range(case['cycles']):
            output_path = case_dir/f'readback-{cycle}.bin'
            expected = b if cycle%2 else a
            measurement = errors(expected, output_path.read_bytes(), case['format'])
            within = measurement['rgb'] <= limit['rgb'] and measurement['alpha'] <= limit['alpha']
            assert within == case['expect_identity'], f'{case["id"]}: identity mismatch {measurement}'
            if not case['expect_identity']:
                assert measurement['rgb'] >= profile['negative_control_min_rgb_error']
            assert measurement['alpha'] == 0, 'alpha changed'
            checks.append(dict(cycle=cycle, errors=measurement, identity_within_limit=within, output_sha256=digest(output_path)))
        row = dict(case=case, metadata=metadata, checks=checks, files={p.name:digest(p) for p in case_dir.iterdir() if p.is_file()})
        (case_dir/'result.json').write_text(json.dumps(row, indent=2), encoding='utf-8')
        results.append(row)
        print(f'gpu_identity_case: obs={args.version}, case={case["id"]}, max_rgb_error={max(r["errors"]["rgb"] for r in checks)}, alpha_error=0, expected_identity={case["expect_identity"]}', flush=True)
    assert digest(PROFILE) == profile_sha
    summary = dict(version=args.version, results=results, executable_sha256=digest(executable), effect_sha256=digest(effect),
                   profile_sha256=profile_sha, obs_dll_sha256=digest(bin_path/'obs.dll'),
                   backend_sha256=digest(bin_path/'libobs-d3d11.dll'))
    (directory/'result.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    positive = sum(row['case']['expect_identity'] for row in results)
    print(f'gpu_identity_summary: obs={args.version}, identity_cases={positive}, negative_controls={len(results)-positive}, thresholds_unchanged=True, obs_processes_launched=0', flush=True)


if __name__ == '__main__':
    main()
