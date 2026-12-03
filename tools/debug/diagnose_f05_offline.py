"""Read-only F05 evidence audit; never launches OBS or changes a run.

Independent CSV/Decimal T2 recomputation; no production verifier imports.
Output is diagnostic, not a replacement acceptance verdict.
"""
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / 'review/runtime-private'


def audit(run, version, profile):
    directory = PRIVATE / f'f05-perf-{run}' / version / profile
    meta = json.loads((directory / 'meta.json').read_text(encoding='utf-8'))
    done = json.loads((directory / 'done.json').read_text(encoding='utf-8'))
    rows = list(csv.reader((directory / 'stats.csv').read_text(encoding='utf-8').splitlines()))
    ready = [D(r[1]) for r in rows if r[0] == 'ready']
    assert len(ready) == 1, (directory, 'ready count')
    start = ready[0] + D(str(meta['warmup_s'])) * 1000
    end = start + D(str(meta['measure_s'])) * 1000
    all_frames = [[D(x) for x in r[1:5]] for r in rows if r[0] == 'frame']
    frames = [r for r in all_frames if start <= r[0] <= end]
    bad = [(i, r) for i, r in enumerate(frames) if r[1] > 25]
    resources = [[D(x) for x in r[1:4]] for r in rows if r[0] == 'res' and start <= D(r[1]) <= end]
    ids = {k: meta.get(k) for k in ('probe_sha256', 'obs_exe_sha256', 'effect_sha256', 'window_sha256')}
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(directory.iterdir()) if p.is_file()}
    summary = dict(run=run, case=f'{version}/{profile}', n=len(frames), anomalies=len(bad),
                   rate_pct=float(D(len(bad))*100/len(frames)),
                   span_s=float((frames[-1][0]-frames[0][0])/1000),
                   max_delta_ms=float(max(r[1] for r in frames)),
                   nonpositive_delta=sum(r[1] <= 0 for r in frames),
                   nonmonotonic_wall=sum(b[0] <= a[0] for a,b in zip(all_frames, all_frames[1:])),
                   histogram=dict(Counter(str(r[1]) for _,r in bad)),
                   minute_bins=dict(sorted(Counter(int((r[0]-start)/60000) for _,r in bad).items())),
                   identities=ids, hashes=hashes, done=done)
    if run == 'final8' and version == '33' and profile == 'B':
        events=[]
        for i,r in bad:
            nearest=min(resources, key=lambda q: abs(q[0]-r[0]))
            events.append(dict(second=float((r[0]-start)/1000), delta_ms=float(r[1]),
                               wall_gap_ms=float(r[0]-frames[i-1][0]) if i else None,
                               filter_ms=float(r[2]), previous_filter_ms=float(frames[i-1][2]) if i else None,
                               nearest_cpu_pct=float(nearest[2]), cpu_sample_distance_ms=float(nearest[0]-r[0])))
        summary['events']=events
        groups=[]
        for i,r in bad:
            if not groups or i != groups[-1][-1][0]+1:
                groups.append([])
            groups[-1].append((i,r))
        summary['consecutive_groups']=[dict(first_s=float((g[0][1][0]-start)/1000),
                                                last_s=float((g[-1][1][0]-start)/1000), count=len(g)) for g in groups]
        summary['filter_max_ms']=float(max(r[2] for r in frames))
        summary['anomaly_filter_max_ms']=float(max(r[2] for _,r in bad))
    return summary


def demonstrate_polling_alias():
    # Ideal producer advances every 16.666667ms, observer skips one observation.
    producer = [D(i)*D('16.666667') for i in range(6)]
    observed = [producer[i] for i in (0,1,3,4,5)]
    true_bad = sum(b-a > 25 for a,b in zip(producer,producer[1:]))
    sampled_bad = sum(b-a > 25 for a,b in zip(observed,observed[1:]))
    assert true_bad == 0 and sampled_bad == 1
    return dict(actual_frame_anomalies=true_bad, polling_anomalies=sampled_bad,
                scope='synthetic counterexample to polling completeness; not runtime proof')


if __name__ == '__main__':
    cases=[audit(run,v,p) for run in ('final5','final6','final7','final8') for v in ('30','33') for p in ('A','B','C')]
    replay=[]
    for run in ('final5','final6','final7','final8'):
        proc=subprocess.run([sys.executable, '-B', str(ROOT/'tools/verify_f05_performance.py'),
                             '--run', run, '--versions', '30,33'], capture_output=True, text=True, check=False)
        assert proc.returncode in (0,1), proc.stderr
        matched=0
        for line in proc.stdout.splitlines():
            match=re.match(r'(30|33)/([ABC]): (ok|FAIL|INCOMPLETE) (\{.*\})$',line)
            if match:
                case=next(c for c in cases if c['run']==run and c['case']==f'{match[1]}/{match[2]}')
                expected=f"{case['rate_pct']:.4f}%({case['anomalies']})"
                assert json.loads(match[4])['drop_rate']==expected, (run,case['case'])
                matched+=1
        assert matched==6, proc.stdout
        replay.append(dict(run=run, exit_code=proc.returncode, matched_t2_cases=matched, stdout=proc.stdout))
    print(json.dumps(dict(cases=cases, polling_counterexample=demonstrate_polling_alias(), replay=replay), indent=2))
