"""Minimal two-pixel sprite-geometry regression. Debug harness, not product code."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO/'tools'))
from run_context_gate_probe import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--executable', default=str(ROOT/'gpu-identity-probe.exe'))
    parser.add_argument('--effect', default=str(REPO/'tools/gpu_identity.effect'))
    args = parser.parse_args()
    assert args.run.isalnum()
    directory = ROOT/f'gpu-geometry-{args.run}'
    directory.mkdir(exist_ok=False)
    expected = bytes([20, 30, 40, 255, 220, 230, 240, 255])
    input_path = directory/'two-pixels.bin'
    input_path.write_bytes(expected)
    all_passed = True
    for version in ('30', '33'):
        host = ROOT if version == '30' else ROOT/'obs-33.0.3'
        command = [args.executable, str(host/'bin/64bit'), args.effect,
                   str(input_path), str(input_path), str(directory/version), '2', '1', 'rgba8', '0', '0', '1', '1']
        run = subprocess.run(command, cwd=host/'bin/64bit', capture_output=True, timeout=15)
        (directory/f'{version}.stdout').write_bytes(run.stdout)
        (directory/f'{version}.stderr').write_bytes(run.stderr)
        assert run.returncode == 0
        actual = (directory/f'{version}-0.bin').read_bytes()
        passed = actual == expected
        print(json.dumps(dict(obs=version, expected=list(expected), actual=list(actual), identity=passed)), flush=True)
        all_passed &= passed
    assert all_passed, 'two-pixel sprite geometry regression'


if __name__ == '__main__':
    main()
