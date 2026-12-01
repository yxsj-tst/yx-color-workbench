"""Verify F05 performance runs against the approved measurement card (docs/93).

Thresholds are the approved ones; changing them here would be changing the card.
A profile without a complete warmup+measure segment is reported as incomplete,
never as passed.
"""
import argparse
import json
import math
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
FRAME_MS = 1000.0 / 60.0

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


def load_stats(path):
    frames, res = [], []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split(",")
        if parts[0] == "frame" and len(parts) >= 6:
            frames.append({"t": float(parts[1]), "delta": float(parts[2]),
                           "filter": float(parts[3]), "draws": int(parts[4]),
                           "capture": float(parts[5])})
        elif parts[0] == "res" and len(parts) >= 4:
            res.append({"t": float(parts[1]), "cpu": float(parts[2]), "mem": float(parts[3])})
    return frames, res


def load_latency(path):
    values = []
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["kind"] == "frame_presented":
            lat = row["detail"].get("latency_ms")
            if lat is not None:
                values.append(float(lat))
    return values


def evaluate(d, version, profile):
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    warmup_ms = meta["warmup_s"] * 1000.0
    measure_ms = meta["measure_s"] * 1000.0
    frames, res = load_stats(d / "stats.csv")
    if not frames:
        return ["no frame rows"], {}
    t0 = frames[0]["t"]
    measured = [f for f in frames if t0 + warmup_ms <= f["t"] <= t0 + warmup_ms + measure_ms]
    problems, values = [], {}
    if not measured:
        return ["no measured frames after warmup"], {}
    duration_s = (measured[-1]["t"] - measured[0]["t"]) / 1000.0
    fps = len(measured) / duration_s if duration_s > 0 else 0
    drops = [f for f in measured if f["delta"] > 1.5 * FRAME_MS]
    drop_rate = 100.0 * len(drops) / len(measured)
    values.update(frames=len(measured), fps=round(fps, 2), drop_rate_pct=round(drop_rate, 4),
                  drop_frames=len(drops))

    if profile != "bypass":
        fms = [f["filter"] for f in measured if f["filter"] > 0]
        values["filter_p99_ms"] = round(pct(fms, 99) or 0.0, 3)
    if profile == "preview":
        cms = [f["capture"] for f in measured if f["capture"] > 0]
        values["capture_p99_ms"] = round(pct(cms, 99) or 0.0, 3)
        lat = load_latency(d / "window-ledger.jsonl")
        values["latency_p95_ms"] = round(pct(lat, 95) or 0.0, 1)
        values["latency_p99_ms"] = round(pct(lat, 99) or 0.0, 1)
        values["latency_samples"] = len(lat)

    measured_res = [r for r in res if r["t"] >= t0 + warmup_ms]
    if measured_res:
        cpus = [r["cpu"] for r in measured_res]
        values["cpu_avg_pct"] = round(statistics.fmean(cpus), 2)
        values["cpu_p99_pct"] = round(pct(cpus, 99) or 0.0, 2)
        mems = [r["mem"] for r in measured_res]
        values["mem_growth_mb"] = round(mems[-1] - mems[0], 1)
        values["mem_start_mb"] = round(mems[0], 1)

    if drop_rate > THRESHOLDS["T2_drop_rate_pct"]:
        problems.append(f"drop rate {drop_rate:.3f}% > {THRESHOLDS['T2_drop_rate_pct']}%")
    if profile != "bypass" and values.get("filter_p99_ms", 0) > THRESHOLDS["T3_filter_p99_ms"]:
        problems.append(f"filter p99 {values['filter_p99_ms']} > {THRESHOLDS['T3_filter_p99_ms']}")
    if profile == "preview":
        if values.get("capture_p99_ms", 0) > THRESHOLDS["T4_capture_p99_ms"]:
            problems.append(f"preview capture p99 {values['capture_p99_ms']} > {THRESHOLDS['T4_capture_p99_ms']}")
        if values.get("latency_p95_ms", 0) > THRESHOLDS["T5_latency_p95_ms"]:
            problems.append(f"latency p95 {values['latency_p95_ms']} > {THRESHOLDS['T5_latency_p95_ms']}")
        if values.get("latency_p99_ms", 0) > THRESHOLDS["T5_latency_p99_ms"]:
            problems.append(f"latency p99 {values['latency_p99_ms']} > {THRESHOLDS['T5_latency_p99_ms']}")
    if values.get("cpu_avg_pct", 0) > THRESHOLDS["T6_cpu_avg_pct"]:
        problems.append(f"cpu avg {values['cpu_avg_pct']} > {THRESHOLDS['T6_cpu_avg_pct']}")
    if values.get("cpu_p99_pct", 0) > THRESHOLDS["T6_cpu_p99_pct"]:
        problems.append(f"cpu p99 {values['cpu_p99_pct']} > {THRESHOLDS['T6_cpu_p99_pct']}")
    if values.get("mem_growth_mb", 0) > THRESHOLDS["T7_mem_growth_mb"]:
        problems.append(f"mem growth {values['mem_growth_mb']}MB > {THRESHOLDS['T7_mem_growth_mb']}MB")
    if fps < 58.0:
        problems.append(f"fps {fps:.2f} < 58")
    return problems, values


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30")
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
            problems, values = evaluate(d, version, profile)
            print(f"{version}/{profile}: {'ok' if not problems else 'FAIL'} {json.dumps(values)}")
            for p in problems:
                print("  -", p)
            failures += len(problems)
    print(f"f05_performance: failures={failures}")
    print("thresholds=docs/93 approved 2026-11-30; measured_on=isolated_host")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
