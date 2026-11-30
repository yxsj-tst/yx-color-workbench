"""Independent read-only pixel comparison of retained GPU input/output bytes."""
import argparse
import math
import struct

from run_context_gate_probe import ROOT, digest, load
from pathlib import Path


def channel_errors(left, right, floating):
    assert len(left) == len(right)
    if floating:
        a, b = list(struct.iter_unpack('<4e', left)), list(struct.iter_unpack('<4e', right))
        assert all(math.isfinite(v) for pixel in a+b for v in pixel)
        maximum = [max(abs(x[channel]-y[channel]) for x, y in zip(a, b)) for channel in range(4)]
    elif left == right:
        maximum = [0, 0, 0, 0]
    else:
        maximum = [max(abs(x-y) for x, y in zip(left[channel::4], right[channel::4])) for channel in range(4)]
    return max(maximum[:3]), maximum[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    assert args.run.isalnum()
    repo = Path(__file__).resolve().parents[1]
    profile = load(repo/'tests/reference/gpu-identity-profile.v0.json')
    # Fixed policy values, not inferred from measured GPU errors.
    assert profile['limits'] == dict(raw8=dict(rgb=0, alpha=0), srgb8_roundtrip=dict(rgb=1, alpha=0), raw16f=dict(rgb=0, alpha=0))
    assert profile['negative_control_min_rgb_error'] == 8
    executables, shaders, profiles = set(), set(), set()
    for version in ('30', '33'):
        directory = ROOT/f'gpu-identity-{version}-{args.run}'
        summary = load(directory/'result.json')
        assert [r['case'] for r in summary['results']] == profile['cases']
        executables.add(summary['executable_sha256']); shaders.add(summary['effect_sha256']); profiles.add(summary['profile_sha256'])
        positive, negative, positive_error = 0, 0, 0
        for row in summary['results']:
            case = row['case']
            case_dir = directory/case['id']
            assert load(case_dir/'result.json') == row
            for name, sha in row['files'].items():
                assert digest(case_dir/name) == sha
            metadata = row['metadata']
            assert metadata['runtime'].startswith('30.0.0' if version == '30' else '33.0.3')
            assert metadata['device'] == 'Direct3D 11' and metadata['adapter_zero']
            assert (metadata['width'], metadata['height'], metadata['passes'], metadata['cycles']) == (
                case['width'], case['height'], case['passes'], case['cycles'])
            assert metadata['sample_srgb'] == case['sampling_srgb'] and metadata['framebuffer_srgb'] == case['output_srgb']
            a, b = (case_dir/'input-a.bin').read_bytes(), (case_dir/'input-b.bin').read_bytes()
            floating = case['format'] == 'rgba16f'
            bpp = 8 if floating else 4
            assert len(a) == len(b) == case['width']*case['height']*bpp
            if floating:
                samples = list(struct.iter_unpack('<4e', a))
                assert min(v for p in samples for v in p[:3]) < 0 and max(v for p in samples for v in p[:3]) > 1
                assert {p[3] for p in samples} == {0, 0.25, 0.5, 1}
            else:
                assert 0 in a[3::4]
                if case['width'] == 256:
                    assert all(len(set(a[channel::4])) == 256 for channel in range(3))
            if case['cycles'] == 3:
                assert a != b
            limit = profile['limits'][case['profile']]
            for cycle, measurement in enumerate(row['checks']):
                path = case_dir/f'readback-{cycle}.bin'
                assert digest(path) == measurement['output_sha256']
                actual = path.read_bytes()
                rgb, alpha = channel_errors(b if cycle%2 else a, actual, floating)
                assert rgb == measurement['errors']['rgb'] and alpha == measurement['errors']['alpha']
                assert metadata['readbacks'][cycle]['mapped_pitch'] >= case['width']*bpp
                assert metadata['readbacks'][cycle]['packed_bytes'] == len(actual)
                identity = rgb <= limit['rgb'] and alpha <= limit['alpha']
                assert identity == measurement['identity_within_limit'] == case['expect_identity']
                if case['expect_identity']:
                    positive_error = max(positive_error, rgb)
                else:
                    assert rgb >= profile['negative_control_min_rgb_error'] and alpha == 0
            if case['expect_identity']: positive += 1
            else: negative += 1
        assert positive == 13 and negative == 2
        print(f'gpu_identity_evidence: obs={version}, positive=13/13, negative_controls=2/2, positive_max_rgb_error={positive_error}, alpha_error=0, formats=RGBA8/BGRA8/RGBA16F, includes_4K=True')
    assert len(executables) == len(shaders) == len(profiles) == 1
    assert next(iter(executables)) == digest(ROOT/'gpu-identity-probe.exe')
    assert next(iter(shaders)) == digest(repo/'tools/gpu_identity.effect')
    assert next(iter(profiles)) == digest(repo/'tests/reference/gpu-identity-profile.v0.json')
    print('same_executable_sha256=' + next(iter(executables)))
    print('scope=offscreen_libobs_D3D11_texture_shader_readback; OBS_filter_chain_camera_HLG_Log_preview_and_4K60_performance=unverified')


if __name__ == '__main__':
    main()
