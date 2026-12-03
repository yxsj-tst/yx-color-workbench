"""Schema-2/3 callback evidence, independent of OBS runtime."""
import math
import csv
from collections import Counter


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
                if kind not in (1, 2, 3, 4) or seq <= 0 or ns <= 0 or cost < 0 or not all(map(math.isfinite, (wall,cost,latency))):
                    raise ValueError('invalid sample')
                if kind == 4 and (cost != int(cost) or cost > 0xffffff or latency != int(latency) or not 0 <= latency < 640*360):
                    raise ValueError('invalid RGB witness')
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
    frames=[dict(t=b['t'],ns=b['ns'],delta=(b['ns']-a['ns'])/1e6,display_state=int(b['cost']),
                 filter=filters.get(b['ns'],0),capture=0)
            for a,b in zip(ticks,ticks[1:])]
    witnesses={}
    for s in samples:
        if s['kind']==4:
            if s['ns'] in witnesses:
                errors.append('duplicate RGB witness frame')
            witnesses[s['ns']]=s
    presents=[dict(s, witness=witnesses.get(s['ns'])) for s in samples if s['kind']==3]
    return frames,presents,errors


def profiler_window(directory,start,end):
    """Subtract cumulative histograms, never subtract percentile scalars."""
    markers={}
    for line in (directory/'stats.csv').read_text(encoding='utf-8').splitlines():
        p=line.split(',')
        if p[0] in ('profile_start','profile_end'):
            if p[0] in markers or len(p)!=4:
                raise ValueError('duplicate/malformed profiler boundary')
            markers[p[0]]=tuple(map(float,p[1:]))
    for label,target in (('start',start),('end',end)):
        before,after,ok=markers.get('profile_'+label,(float('nan'),)*3)
        if not all(map(math.isfinite,(before,after,ok))) or ok!=1 or not target<=before<=after<=target+1000/60:
            raise ValueError('profiler boundary missing or outside one-frame bracket')
    def histogram(label):
        with (directory/f'profiler-{label}.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.reader(stream))
        selected=[r for r in rows[1:] if len(r)==8 and r[4]=='render_displays' and r[5]=='0']
        if not selected or len({r[2] for r in selected})!=1:
            raise ValueError('missing/ambiguous render_displays histogram')
        h=Counter()
        for row in selected:
            delta,count=int(row[6]),int(row[7])
            if delta<0 or count<0:
                raise ValueError('negative profiler bucket')
            h[delta]+=count
        return h
    before,after=histogram('start'),histogram('end')
    result={k:after[k]-before[k] for k in before.keys()|after.keys()}
    if any(v<0 for v in result.values()) or sum(result.values())==0:
        raise ValueError('profiler histogram regressed or empty')
    count=sum(result.values())
    threshold=math.ceil(count*0.99)
    cumulative=0
    for us,n in sorted(result.items()):
        cumulative+=n
        if cumulative>=threshold:
            return us/1000,count


def check_rgb_coverage(frames,presents,start,end):
    wanted={f['ns'] for f in frames if start<=f['t']<=end}
    # Use tick identities at the interval boundary, not different callback wall times.
    selected=[s for s in presents if s['ns'] in wanted]
    ids=[s['ns'] for s in selected]
    if len(set(ids))!=len(ids) or set(ids)!=wanted or any(s['witness'] is None for s in selected):
        raise ValueError('RGB/display coverage incomplete or duplicated')
    return sum(s['witness']['cost']==0 for s in selected),len(selected)


def observed_black_frames(frames,presents,start,end):
    wanted={f['ns'] for f in frames if start<=f['t']<=end}
    return len({s['ns'] for s in presents if s['ns'] in wanted and s['witness'] is not None
                and s['witness']['cost']==0})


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
