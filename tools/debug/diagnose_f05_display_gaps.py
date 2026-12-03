"""Read-only correlation of video ticks, display callbacks, and window state."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from f05_sample_metrics import read_callback_samples

ROOT = Path(__file__).resolve().parents[2]
BITS = {'display_created': 1, 'hwnd_valid': 2, 'window_visible': 4, 'window_iconic': 8}


def diagnose(run, version):
    directory = ROOT / 'review' / 'runtime-private' / f'f05-perf-{run}' / version / 'C'
    meta = json.loads((directory / 'meta.json').read_text(encoding='utf-8'))
    raw = (directory / 'stats.csv').read_text(encoding='utf-8')
    ready = [float(line.split(',')[1]) for line in raw.splitlines() if line.startswith('ready,')]
    if len(ready) != 1:
        raise ValueError('ready marker missing or repeated')
    frames, presents, errors = read_callback_samples(directory / 'stats.csv')
    start = ready[0] + meta['warmup_s'] * 1000
    end = start + meta['measure_s'] * 1000
    measured = [f for f in frames if start <= f['t'] <= end]
    by_ns = {p['ns']: p for p in presents}
    if len(by_ns) != len(presents):
        errors.append('duplicate display frame timestamp')
    missing = []
    for i, frame in enumerate(measured):
        if frame['ns'] not in by_ns:
            flags = frame['display_state']
            missing.append({
                'second': round((frame['t'] - start) / 1000, 6),
                'frame_ns': frame['ns'], 'video_delta_ms': round(frame['delta'], 6),
                'tick_state': ({name: bool(flags & bit) for name, bit in BITS.items()}
                               if meta.get('diagnose_display_state') else None),
                'previous_display': i > 0 and measured[i-1]['ns'] in by_ns,
                'next_display': i+1 < len(measured) and measured[i+1]['ns'] in by_ns,
            })
    states = Counter(f['display_state'] for f in measured) if meta.get('diagnose_display_state') else Counter()
    return dict(run=run, version=version, warmup_s=meta['warmup_s'],
                measure_s=meta['measure_s'], diagnostic_flag=meta.get('diagnose_display_state'),
                tick_count=len(measured), matched_draws=len(measured)-len(missing),
                missing=missing, state_counts={str(k):v for k,v in sorted(states.items())},
                integrity_errors=errors)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--versions', default='30,33')
    args = ap.parse_args()
    print(json.dumps([diagnose(args.run, v) for v in args.versions.split(',')], indent=2))
