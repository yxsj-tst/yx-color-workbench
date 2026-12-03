"""Verify F05 runs against the approved card (docs/93) with the card's own metrics.

T2 uses per-frame intervals from OBS video frame time (delta > 1.5 x 16.67 ms),
then requires each product profile to stay at the v1-approved absolute 0.1% line
(the same-round A baseline is recorded as a diagnostic only).
T4 uses the OBS profiler difference between the preview profile and the filter
profile (same machine, same OBS version), matching "preview adds to render cost".
Fail-closed: missing evidence is INCOMPLETE, never ok.
"""
import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path
from f05_sample_metrics import read_callback_samples, clip_resources, rolling_cpu
from f05_sample_metrics import profiler_window, check_rgb_coverage
from f05_sample_metrics import observed_black_frames

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
FRAME_MS = 1000.0 / 60.0
DROP_MS = 1.5 * FRAME_MS
THRESHOLDS = {
    "drop_relative_pp": 0.1,
    "drop_absolute_pct": 0.1,
    "filter_p99_ms": 1.0,
    "preview_diff_p99_ms": 1.5,
    "latency_p95_ms": 120.0,
    "latency_p99_ms": 200.0,
    "cpu_avg_pct": 25.0,
    "cpu_p99_pct": 60.0,
    "mem_growth_mb": 50.0,
}
OUTPUT_FRAME_RE = re.compile(r"output_frame:.*?99th percentile=([0-9.]+)\s*ms")
RENDER_DISPLAYS_RE = re.compile(r"render_displays:.*?99th percentile=([0-9.]+)\s*ms")


def pct(values, q):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil(q / 100.0 * len(ordered))) - 1))
    return ordered[idx]


def load_stats(path):
    frames, res, mem, ready = [], [], [], None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        p = line.split(",")
        if p[0] == "frame" and len(p) >= 5:
            frames.append({"t": float(p[1]), "delta": float(p[2]),
                           "filter": float(p[3]), "capture": float(p[4])})
        elif p[0] == "res" and len(p) >= 4:
            res.append({"t": float(p[1]), "interval": float(p[2]), "cpu": float(p[3])})
        elif p[0] == "mem" and len(p) >= 3:
            mem.append({"t": float(p[1]), "ws": float(p[2])})
        elif p[0] == "ready":
            ready = float(p[1])
    return frames, res, mem, ready


def load_latency(path):
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("kind") == "frame_presented":
            lat = row.get("detail", {}).get("latency_ms")
            if lat is not None:
                out.append(float(lat))
    return out


def sliding_windows(res, window_ms=10000.0):
    windows, acc, start = [], 0.0, None
    for row in res:
        if start is None:
            start = row["t"]
        acc += row["cpu"] * row["interval"]
        if row["t"] - start >= window_ms:
            span = row["t"] - start
            windows.append(acc / span if span else 0.0)
            acc, start = 0.0, row["t"]
    return windows


def evaluate(d, version, profile, root):
    problems, pending, values = [], [], []
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    warmup_ms = float(meta["warmup_s"]) * 1000.0
    measure_ms = float(meta["measure_s"]) * 1000.0
    frames, res, mem, _ready = load_stats(d / "stats.csv")
    schema = (d / "stats.csv").read_text(encoding="utf-8").splitlines()[0]
    window_schema = schema == 'schema,3'
    callback_schema = schema in ('schema,2','schema,3')
    present_samples = []
    if callback_schema:
        frames, present_samples, integrity_errors = read_callback_samples(d / "stats.csv")
        pending.extend(integrity_errors)
        if meta.get('diagnose_display_state'):
            pending.append("diagnostic display/window state sampling enabled")
        if meta.get('test_black_at') is not None:
            pending.append("diagnostic black-frame injection enabled")
        if warmup_ms != 60000 or measure_ms != 600000:
            pending.append("T1: diagnostic duration, requires 60s warmup and 600s measurement")
        if _ready is None:
            pending.append("callback ready marker missing")
    if len(frames) < 100:
        return [f"only {len(frames)} frame rows"], [], {}, None
    t0 = _ready if _ready is not None else frames[0]["t"]
    start, end = t0 + warmup_ms, t0 + warmup_ms + measure_ms
    measured = [f for f in frames if start <= f["t"] <= end]
    if not measured:
        return ["no frames inside the measured window"], [], {}, None
    span = (measured[-1]["t"] - measured[0]["t"]) / 1000.0
    values.append(f"span_s={span:.1f}")
    if span < measure_ms / 1000.0 - 2.0:
        pending.append(f"T1: span {span:.1f}s shorter than {measure_ms/1000:.0f}s")

    fps = len(measured) / span if span else 0
    zero_deltas = sum(1 for f in measured if f["delta"] <= 0.0)
    if zero_deltas > len(measured) * 0.5:
        pending.append(f"T2: {zero_deltas} zero frame deltas; sampler suspect")
    drops = [f for f in measured if f["delta"] > DROP_MS]
    rate = 100.0 * len(drops) / len(measured)
    values.append(f"fps={fps:.2f}")
    values.append(f"drop_rate={rate:.4f}%({len(drops)})")
    if profile not in ("A", "bypass"):
        fms = [f["filter"] for f in measured if f["filter"] > 0]
        required_filter_samples = len(measured) if callback_schema else len(measured) * 0.9
        if len(fms) < required_filter_samples:
            pending.append(f"T3: only {len(fms)} filter samples for {len(measured)} frames")
        else:
            fp99 = pct(fms, 99)
            values.append(f"filter_p99={fp99:.3f}ms")
            if fp99 > THRESHOLDS["filter_p99_ms"]:
                problems.append(f"T3: filter p99 {fp99:.3f}ms > {THRESHOLDS['filter_p99_ms']}ms")

    if profile == "C":
        mode = meta.get("preview_mode") or "window"
        if mode == "display" and window_schema:
            try:
                cp99, count = profiler_window(d,start,end)
                if abs(count-len(measured))>2:
                    pending.append("T4: profiler/frame coverage mismatch")
                values.append(f"display_p99={cp99:.3f}ms")
                values.append(f"display_samples={count}")
                if cp99>THRESHOLDS['preview_diff_p99_ms']:
                    problems.append(f"T4: display render p99 {cp99:.3f}ms > 1.5ms")
            except (ValueError,OSError) as exc:
                pending.append(f"T4: {exc}")
        elif mode == "display":
            text = (d / "obs.log").read_text(encoding="utf-8", errors="replace") if (d / "obs.log").exists() else ""
            matches = RENDER_DISPLAYS_RE.findall(text)
            if not matches:
                pending.append("T4: no render_displays profiler line for display mode")
            else:
                cp99 = float(matches[-1])
                values.append(f"display_p99={cp99:.3f}ms")
                if cp99 > THRESHOLDS["preview_diff_p99_ms"]:
                    problems.append(f"T4: display render p99 {cp99:.3f}ms > {THRESHOLDS['preview_diff_p99_ms']}ms")
        else:
            caps = [f["capture"] for f in measured if f["capture"] > 0]
            if len(caps) < 30:
                pending.append(f"T4: only {len(caps)} readback samples")
            else:
                cp99 = pct(caps, 99)
                values.append(f"capture_p99={cp99:.3f}ms")
                if cp99 > THRESHOLDS["preview_diff_p99_ms"]:
                    problems.append(f"T4: preview readback p99 {cp99:.3f}ms > {THRESHOLDS['preview_diff_p99_ms']}ms")
        lat = load_latency(d / "window-ledger.jsonl")
        if mode == "display":
            if callback_schema:
                selected = [s for s in present_samples if start <= s['t'] <= end]
                lat = [s['latency'] for s in selected]
                if any(x < 0 for x in lat):
                    pending.append("T5: negative callback offset")
                if not window_schema:
                    pending.append("T4: OBS profiler covers full lifecycle, not isolated measurement window")
                    pending.append("T8: black-frame evidence is startup-only, not continuous")
                else:
                    observed_black=observed_black_frames(frames,present_samples,start,end)
                    values.append(f"black_frames={observed_black}")
                    if observed_black:
                        problems.append(f"T8: {observed_black} observed black preview texture frame(s)")
                    try:
                        black,count=check_rgb_coverage(frames,present_samples,start,end)
                        values.append(f"rgb_checked={count}")
                    except ValueError as exc:
                        pending.append(f"T8: {exc}")
            else:
                lat = [float(l.split(",")[3]) for l in (d / "stats.csv").read_text(encoding="utf-8").splitlines()
                       if l.startswith("present,")]
        if len(lat) < 100:
            pending.append(f"T5: only {len(lat)} latency samples")
        else:
            values.append(f"latency_p95={pct(lat,95):.1f}ms")
            values.append(f"latency_p99={pct(lat,99):.1f}ms")
            if pct(lat, 95) > THRESHOLDS["latency_p95_ms"]:
                problems.append(f"T5: latency p95 {pct(lat,95):.1f} > {THRESHOLDS['latency_p95_ms']}")
            if pct(lat, 99) > THRESHOLDS["latency_p99_ms"]:
                problems.append(f"T5: latency p99 {pct(lat,99):.1f} > {THRESHOLDS['latency_p99_ms']}")

    mres = [r for r in res if start <= r["t"] <= end]
    if callback_schema:
        mres = clip_resources(res, start, end)
    if mres:
        elapsed = sum(r["interval"] for r in mres)
        cpu_avg = sum(r["cpu"] * r["interval"] for r in mres) / elapsed
        windows = rolling_cpu(mres) if callback_schema else sliding_windows(mres)
        if callback_schema and not windows:
            pending.append("T6: no fully covered rolling CPU window")
        values.append(f"cpu_avg={cpu_avg:.2f}%")
        if windows:
            values.append(f"cpu_p99={pct(windows,99):.2f}%")
            if pct(windows, 99) > THRESHOLDS["cpu_p99_pct"]:
                problems.append(f"T6: cpu p99 {pct(windows,99):.1f} > {THRESHOLDS['cpu_p99_pct']}")
        if cpu_avg > THRESHOLDS["cpu_avg_pct"]:
            problems.append(f"T6: cpu avg {cpu_avg:.1f} > {THRESHOLDS['cpu_avg_pct']}")
    else:
        pending.append("T6: no resource samples")

    mmem = [m for m in mem if start - 50.0 <= m["t"] <= end + 1500.0]
    if len(mmem) >= 11:
        span_m = (mmem[-1]["t"] - mmem[0]["t"]) / 1000.0
        gaps = [(b["t"] - a["t"]) / 1000.0 for a, b in zip(mmem, mmem[1:])]
        growth = mmem[-1]["ws"] - mmem[0]["ws"]
        values.append(f"mem_growth={growth:.1f}MB")
        if span_m < 599.0 or any(not 50.0 <= g <= 70.0 for g in gaps):
            pending.append(f"T7: cadence/coverage wrong (span {span_m:.0f}s)")
        if growth > THRESHOLDS["mem_growth_mb"]:
            problems.append(f"T7: growth {growth:.1f}MB > {THRESHOLDS['mem_growth_mb']}MB")
        rises = sum(1 for a, b in zip(mmem, mmem[1:]) if b["ws"] > a["ws"])
        if growth > 10.0 and rises > 0 and rises / (len(mmem) - 1) > 0.8:
            problems.append(f"T7: memory rises on {rises}/{len(mmem)-1} samples (+{growth:.1f}MB)")
    else:
        pending.append(f"T7: only {len(mmem)} memory samples")

    done = json.loads((d / "done.json").read_text(encoding="utf-8")) if (d / "done.json").exists() else None
    if not done:
        pending.append("T8: done.json missing")
    else:
        if done.get("obs_exit") != 0 or not done.get("obs_clean"):
            pending.append(f"T8: OBS exit {done.get('obs_exit')} not clean")
        if not done.get("probe_stopped"):
            pending.append("T8: probe stop handshake missing")
        if done.get("forced_close"):
            pending.append("T8: forced close used")
        if not (d / "obs.log").exists():
            pending.append("T8: no OBS log retained")
    if profile == "C" and not window_schema:
        mode = meta.get("preview_mode") or "window"
        frame = d / ("black-check.rgba" if mode == "display" else "preview-frame.rgba")
        if not frame.exists() or not any(frame.read_bytes()[:65536]):
            problems.append("T8: preview frame missing or all zero")
    return problems, pending, dict(v.split("=", 1) for v in values), rate


def apply_t2(profile, drop_rate, baseline, problems, pending, values):
    """Apply card v4 T2.

    Product profiles must stay at the v1-approved absolute line (0.1%). The
    same-round A baseline is recorded as a diagnostic only: final5 showed the
    jitter is not common-mode, so a relative rule cannot carry the verdict.
    """
    if drop_rate is None:
        return
    if baseline is None:
        values["baseline"] = "missing"
        values["relative_delta"] = "unknown"
        values["relative_result"] = "unknown"
        values["guardrail"] = "unknown"
        pending.append("T2: same-round A baseline missing")
        return

    delta = drop_rate - baseline
    values["baseline"] = f"{baseline:.4f}%"
    values["relative_delta"] = f"{delta:+.4f}pp"
    if profile == "A":
        values["relative_result"] = "baseline_only"
        values["guardrail"] = "not_applicable"
        return

    relative_limit = baseline + THRESHOLDS["drop_relative_pp"]
    relative_ok = drop_rate <= relative_limit
    absolute_ok = drop_rate <= THRESHOLDS["drop_absolute_pct"]
    values["relative_result"] = "pass" if relative_ok else "fail"
    values["absolute_result"] = "pass" if absolute_ok else "fail"
    if not absolute_ok:
        problems.append(
            f"T2 absolute exceeded: {profile} {drop_rate:.3f}% > "
            f"{THRESHOLDS['drop_absolute_pct']:.2f}%")
    if not relative_ok:
        values["relative_diagnostic"] = "above_baseline_but_not_a_gate"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30,33")
    a = ap.parse_args()
    root = PRIVATE / f"f05-perf-{a.run}"
    failures = 0
    for version in a.versions.split(","):
        results = []
        for profile in ("A", "B", "C"):
            d = root / version / profile
            if not (d / "stats.csv").exists():
                results.append((profile, ["run data missing"], [], {}, None, True))
                continue
            problems, pending, values, drop_rate = evaluate(d, version, profile, root)
            results.append((profile, problems, pending, values, drop_rate, False))

        identities = {}
        for profile in ("A", "B", "C"):
            d = root / version / profile
            if (d / "meta.json").exists():
                m = json.loads((d / "meta.json").read_text(encoding="utf-8"))
                identities[profile] = (m.get("probe_sha256"), m.get("obs_exe_sha256"),
                                       m.get("effect_sha256"), m.get("window_sha256"))
        if any(None in key for key in identities.values()) or len(set(identities.values())) > 1:
            for profile, _problems, pending, _values, _rate, missing in results:
                if not missing:
                    pending.append("evidence: A/B/C were produced by different binaries")
        baseline = next((r[4] for r in results if r[0] == "A"), None)
        for profile, problems, pending, values, drop_rate, missing in results:
            if missing:
                print(f"{version}/{profile}: MISSING")
                failures += 1
                continue
            apply_t2(profile, drop_rate, baseline, problems, pending, values)
            status = "ok" if not problems and not pending else ("FAIL" if problems else "INCOMPLETE")
            print(f"{version}/{profile}: {status} {json.dumps(values)}")
            for p in problems:
                print("  -", p)
            for p in pending:
                print("  - pending:", p)
            failures += len(problems) + len(pending)
    print(f"f05_performance: failures={failures}")
    print("thresholds=docs/93 v4 approved; T2 absolute 0.1% with same-round A diagnostic; T4 preview render p99")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
