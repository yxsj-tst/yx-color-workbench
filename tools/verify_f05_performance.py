"""Verify F05 performance runs against the approved measurement card (docs/93).

This verifier is fail-closed about evidence completeness: a short run, a missing
exit record, an empty sample set, or a metric whose definition is still
unresolved is reported as INCOMPLETE, never as ok. Thresholds are the approved
ones; this file must not invent a new pass line (for example the old "fps < 58"
check was not part of the card).
"""
import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
PROFILE_KIND = {"A": "bypass", "B": "filter", "C": "preview"}

THRESHOLDS = {
    "T2_drop_rate_pct": 0.1,
    "T3_filter_p99_ms": 1.0,
    "T4_capture_p99_ms": 1.5,
    "T5_latency_p95_ms": 120.0,
    "T5_latency_p99_ms": 200.0,
    "T6_cpu_avg_pct": 25.0,
    "T6_cpu_p99_pct": 60.0,
    "T7_mem_growth_mb": 50.0,
}


def pct(values, q):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil(q / 100.0 * len(ordered))) - 1))
    return ordered[idx]


def load_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def load_stats(path):
    video, filters, captures, res, mem = [], [], [], [], []
    if not path.exists():
        return video, filters, captures, res, mem
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split(",")
        if parts[0] == "video" and len(parts) >= 4:
            video.append({"t": float(parts[1]), "total_frames": int(parts[2]),
                          "lagged_frames": int(parts[3])})
        elif parts[0] == "filter" and len(parts) >= 3:
            filters.append({"t": float(parts[1]), "value": float(parts[2])})
        elif parts[0] == "capture" and len(parts) >= 3:
            captures.append({"t": float(parts[1]), "value": float(parts[2])})
        elif parts[0] == "res" and len(parts) >= 4:
            res.append({"t": float(parts[1]), "interval_ms": float(parts[2]),
                        "cpu": float(parts[3])})
        elif parts[0] == "mem" and len(parts) >= 3:
            mem.append({"t": float(parts[1]), "private_ws": float(parts[2])})
    return video, filters, captures, res, mem


def cpu_windows(samples, seconds=10.0):
    windows = []
    for end in samples:
        start = end["t"] - seconds * 1000.0
        included = [r for r in samples if start < r["t"] <= end["t"]]
        elapsed = sum(r["interval_ms"] for r in included)
        if elapsed >= (seconds - 0.5) * 1000.0:
            windows.append(sum(r["cpu"] * r["interval_ms"] for r in included) / elapsed)
    return windows


def load_latency(path):
    values = []
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("kind") == "frame_presented":
            lat = row.get("detail", {}).get("latency_ms")
            if lat is not None:
                values.append({"t": float(row.get("t", 0)), "value": float(lat)})
    return values


def has_nonzero_byte(path):
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                return False
            if any(chunk):
                return True


def evaluate(d, version, profile):
    """Return (problems, values, pending, warnings)."""
    kind = PROFILE_KIND.get(profile)
    problems, values, pending, warnings = [], {}, [], []
    if kind is None:
        return ["unknown profile " + profile], {}, [], []

    meta = load_json(d / "meta.json")
    if not isinstance(meta, dict):
        return ["meta.json missing or unreadable"], {}, [], []
    if meta.get("profile") != profile or meta.get("version") != version:
        problems.append("meta version/profile does not match directory")
    if not meta.get("probe_ready"):
        pending.append("T1: probe_ready is not true")
    if meta.get("warmup_s") != 60 or meta.get("measure_s") != 600:
        pending.append(
            f"T1: warmup/measure is {meta.get('warmup_s')}/{meta.get('measure_s')} s, card requires 60/600 s")
    done_for_duration = load_json(d / "done.json", {})
    post_ready_s = float(done_for_duration.get("elapsed_s", 0)) - float(meta.get("probe_ready_s", 0))
    if post_ready_s < float(meta.get("warmup_s", 0)) + float(meta.get("measure_s", 0)):
        pending.append(f"T1: post-ready runtime {post_ready_s:.3f}s is shorter than requested duration")

    video, filters, captures, res, mem = load_stats(d / "stats.csv")
    if not video:
        return ["no OBS video counter rows"], {}, pending, warnings
    t0 = video[0]["t"]
    warmup_ms = float(meta.get("warmup_s", 0)) * 1000.0
    measure_ms = float(meta.get("measure_s", 0)) * 1000.0
    formal_start_ms = t0 + warmup_ms
    formal_end_ms = formal_start_ms + measure_ms
    starts = [r for r in video if r["t"] >= formal_start_ms]
    ends = [r for r in video if r["t"] >= formal_end_ms]
    if not ends and video and video[-1]["t"] >= formal_end_ms - 1500.0:
        ends = [video[-1]]
    if not starts or not ends:
        return ["insufficient OBS counters after warmup"], {}, pending, warnings
    measured = [starts[0], ends[0]]

    span_s = (measured[-1]["t"] - measured[0]["t"]) / 1000.0
    total_frames = measured[-1]["total_frames"] - measured[0]["total_frames"]
    values["frames"] = total_frames
    values["span_s"] = round(span_s, 3)
    values["fps"] = round(total_frames / span_s, 2) if span_s > 0 else 0.0
    if span_s < float(meta.get("measure_s", 0)) - 1.5:
        pending.append(f"T1: measured span {span_s:.1f}s is shorter than {meta.get('measure_s')}s")

    drop_frames = measured[-1]["lagged_frames"] - measured[0]["lagged_frames"]
    drop_rate = 100.0 * drop_frames / total_frames if total_frames > 0 else 0.0
    values["drop_rate_pct"] = round(drop_rate, 4)
    values["drop_frames"] = drop_frames
    values["obs_total_frames"] = total_frames

    if kind != "bypass":
        fms = [r["value"] for r in filters if formal_start_ms <= r["t"] <= formal_end_ms]
        if not fms:
            pending.append("T3: no filter timing samples")
        else:
            values["filter_p99_ms"] = round(pct(fms, 99), 3)
            values["filter_samples"] = len(fms)
        if len(fms) < 0.9 * total_frames:
            pending.append(f"T3: only {len(fms)} filter samples for {total_frames} OBS frames")

    lat = []
    if kind == "preview":
        cms = [r["value"] for r in captures if formal_start_ms <= r["t"] <= formal_end_ms]
        if not cms:
            pending.append("T4: no capture timing samples")
        else:
            values["capture_p99_ms"] = round(pct(cms, 99), 3)
            values["capture_samples"] = len(cms)
            if len(cms) < max(30.0, float(meta.get("measure_s", 0)) * 10.0):
                pending.append(f"T4: only {len(cms)} capture samples; expected at least 10 fps")

        latency_rows = load_latency(d / "window-ledger.jsonl")
        window_started = meta.get("window_started_unix")
        if window_started is None:
            lat = []
            pending.append("T5: window start time is missing")
        else:
            formal_start = ((meta["started_unix"] - window_started) + meta["probe_ready_s"] +
                            float(meta["warmup_s"])) * 1000.0
            formal_end = formal_start + float(meta["measure_s"]) * 1000.0
            lat = [r["value"] for r in latency_rows if formal_start <= r["t"] <= formal_end]
        if len(lat) < max(30.0, float(meta.get("measure_s", 0)) * 10.0):
            pending.append(f"T5: only {len(lat)} latency samples; expected at least 10 fps")
        else:
            values["latency_p95_ms"] = round(pct(lat, 95), 1)
            values["latency_p99_ms"] = round(pct(lat, 99), 1)
            values["latency_samples"] = len(lat)

    measured_res = [r for r in res if t0 + warmup_ms <= r["t"] <= t0 + warmup_ms + measure_ms]
    cpus = [r["cpu"] for r in measured_res]
    if cpus:
        windows = cpu_windows(measured_res)
        elapsed = sum(r["interval_ms"] for r in measured_res)
        values["cpu_avg_pct"] = round(
            sum(r["cpu"] * r["interval_ms"] for r in measured_res) / elapsed, 2)
        if windows:
            values["cpu_p99_pct"] = round(pct(windows, 99), 2)
            values["cpu_windows"] = len(windows)
        else:
            pending.append(f"T6: {len(cpus)} CPU samples cannot form a real 10 s sliding window")
    else:
        pending.append("T6: no resource samples")

    measured_mem = [r for r in mem if formal_start_ms <= r["t"] <= formal_end_ms + 1500.0]
    mems = [r["private_ws"] for r in measured_mem]
    if mems:
        growth = mems[-1] - mems[0]
        values["mem_growth_mb"] = round(growth, 1)
        values["mem_start_mb"] = round(mems[0], 1)
        values["mem_samples"] = len(mems)
        mem_span_s = (measured_mem[-1]["t"] - measured_mem[0]["t"]) / 1000.0
        values["mem_span_s"] = round(mem_span_s, 1)
        intervals = [(b["t"] - a["t"]) / 1000.0 for a, b in zip(measured_mem, measured_mem[1:])]
        if len(mems) < 11 or mem_span_s < 599.0 or any(not 50.0 <= x <= 70.0 for x in intervals):
            pending.append("T7: private-working-set samples do not cover the run at 60 s cadence")
        if len(mems) >= 3:
            rises = sum(1 for a, b in zip(mems, mems[1:]) if b > a)
            ratio = rises / (len(mems) - 1)
            values["mem_rise_ratio"] = round(ratio, 2)
            if growth > 10.0 and ratio > 0.9:
                problems.append(f"mem rises on {ratio:.0%} of samples (+{growth:.1f} MB)")
    else:
        pending.append("T7: no memory samples")

    # T8: exit, crash dump, log, black frame. None of these are inferred from
    # the stats file alone.
    done = load_json(d / "done.json")
    if not isinstance(done, dict):
        pending.append("T8: done.json missing (run did not finish cleanly)")
    else:
        values["obs_exit"] = done.get("obs_exit")
        values["window_exit"] = done.get("window_exit")
        if done.get("obs_exit") != 0 or not done.get("obs_clean"):
            pending.append(f"T8: OBS exit {done.get('obs_exit')} is not a clean exit")
        if not done.get("probe_stopped"):
            pending.append("T8: probe stop handshake did not complete")
        if done.get("forced_close"):
            pending.append("T8: run used forced termination")
        if kind == "preview" and (done.get("window_exit") != 0 or not done.get("window_clean")):
            pending.append(f"T8: preview window exit {done.get('window_exit')} is not clean")
    if not (d / "obs.log").exists():
        pending.append("T8: OBS log not retained in the run directory")
    crashes = []
    for crash_dir in (d / "crashes", d / "obs-crashes"):
        if crash_dir.is_dir():
            crashes.extend(p for p in crash_dir.rglob("*") if p.is_file())
    if crashes:
        problems.append(f"T8: {len(crashes)} crash dump file(s) found")
    frame = d / "black-check.rgba"
    if not frame.exists():
        pending.append("T8: black-check frame missing")
    elif not has_nonzero_byte(frame):
        problems.append("T8: captured frame is all zero (black frame)")

    if drop_rate > THRESHOLDS["T2_drop_rate_pct"]:
        problems.append(f"drop rate {drop_rate:.3f}% > {THRESHOLDS['T2_drop_rate_pct']}%")
    if kind != "bypass" and values.get("filter_p99_ms") is not None:
        if values["filter_p99_ms"] > THRESHOLDS["T3_filter_p99_ms"]:
            problems.append(f"filter p99 {values['filter_p99_ms']} > {THRESHOLDS['T3_filter_p99_ms']}")
    if kind == "preview":
        if values.get("capture_p99_ms") is not None and values["capture_p99_ms"] > THRESHOLDS["T4_capture_p99_ms"]:
            problems.append(f"preview capture p99 {values['capture_p99_ms']} > {THRESHOLDS['T4_capture_p99_ms']}")
        if values.get("latency_p95_ms") is not None and values["latency_p95_ms"] > THRESHOLDS["T5_latency_p95_ms"]:
            problems.append(f"latency p95 {values['latency_p95_ms']} > {THRESHOLDS['T5_latency_p95_ms']}")
        if values.get("latency_p99_ms") is not None and values["latency_p99_ms"] > THRESHOLDS["T5_latency_p99_ms"]:
            problems.append(f"latency p99 {values['latency_p99_ms']} > {THRESHOLDS['T5_latency_p99_ms']}")
    if values.get("cpu_avg_pct") is not None and values["cpu_avg_pct"] > THRESHOLDS["T6_cpu_avg_pct"]:
        problems.append(f"cpu avg {values['cpu_avg_pct']} > {THRESHOLDS['T6_cpu_avg_pct']}")
    if values.get("cpu_p99_pct") is not None and values["cpu_p99_pct"] > THRESHOLDS["T6_cpu_p99_pct"]:
        problems.append(f"cpu p99 {values['cpu_p99_pct']} > {THRESHOLDS['T6_cpu_p99_pct']}")
    if values.get("mem_growth_mb") is not None and values["mem_growth_mb"] > THRESHOLDS["T7_mem_growth_mb"]:
        problems.append(f"mem growth {values['mem_growth_mb']}MB > {THRESHOLDS['T7_mem_growth_mb']}MB")

    return problems, values, pending, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30,33")
    a = ap.parse_args()
    root = PRIVATE / f"f05-perf-{a.run}"
    failures = 0
    for version in a.versions.split(","):
        for profile in ("A", "B", "C"):
            d = root / version / profile
            if not (d / "stats.csv").exists():
                print(f"{version}/{profile}: MISSING")
                failures += 1
                continue
            problems, values, pending, warnings = evaluate(d, version, profile)
            if problems:
                status = "FAIL"
            elif pending:
                status = "INCOMPLETE"
            else:
                status = "ok"
            print(f"{version}/{profile}: {status} {json.dumps(values)}")
            for p in problems:
                print("  - problem:", p)
            for p in pending:
                print("  - pending:", p)
            for w in warnings:
                print("  - warning:", w)
            if status != "ok":
                failures += 1
    print(f"f05_performance: failures={failures}")
    print("thresholds=docs/93 approved 2026-11-30; evidence_gates=fail-closed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
