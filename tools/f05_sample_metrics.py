"""Schema-2 callback evidence, independent of OBS runtime."""
import math


def read_callback_samples(path):
    samples, footer, errors = [], [], []
    try:
        for line in path.read_text(encoding='utf-8').splitlines():
            p = line.split(',')
            if p[0] == 'sample':
                if len(p) != 7:
                    raise ValueError('malformed sample')
                kind, seq, ns = map(int, p[1:4])
                wall, cost, latency = map(float, p[4:7])
                if kind not in (1, 2, 3) or seq <= 0 or ns <= 0 or cost < 0 or not all(map(math.isfinite, (wall,cost,latency))):
                    raise ValueError('invalid sample')
                samples.append(dict(kind=kind,seq=seq,ns=ns,t=wall,cost=cost,latency=latency))
            elif p[0] == 'integrity':
                footer.append(tuple(map(int,p[1:])))
    except (ValueError, UnicodeError) as exc:
        errors.append(f'callback data: {exc}')
    if len(footer) != 1 or footer[0] != (len(samples),len(samples),0):
        errors.append('callback integrity: missing footer, count mismatch or overflow')
    if [s['seq'] for s in samples] != list(range(1,len(samples)+1)):
        errors.append('callback sequence gap/duplicate')
    ticks = [s for s in samples if s['kind']==1]
    if len(ticks)<2 or any(b['ns']<=a['ns'] or b['t']<=a['t'] for a,b in zip(ticks,ticks[1:])):
        errors.append('callback ticks missing or nonmonotonic')
    filters = {}
    for s in samples:
        if s['kind']==2:
            filters[s['ns']] = max(filters.get(s['ns'],0),s['cost'])
    frames=[dict(t=b['t'],delta=(b['ns']-a['ns'])/1e6,
                 filter=filters.get(b['ns'],0),capture=0)
            for a,b in zip(ticks,ticks[1:])]
    return frames,[s for s in samples if s['kind']==3],errors


def clip_resources(rows,start,end):
    result=[]
    for row in rows:
        left=max(start,row['t']-row['interval'])
        right=min(end,row['t'])
        if right>left:
            result.append(dict(t=right,interval=right-left,cpu=row['cpu']))
    return result


def rolling_cpu(rows,window_ms=10000.0):
    """Time-weighted trailing window at each resource sample endpoint.

    Only completely covered windows count; clipping handles partial intervals.
    """
    out=[]
    for row in rows:
        end=row['t']
        pieces=clip_resources(rows,end-window_ms,end)
        coverage=sum(p['interval'] for p in pieces)
        if abs(coverage-window_ms)<0.01:
            out.append(sum(p['cpu']*p['interval'] for p in pieces)/window_ms)
    return out
