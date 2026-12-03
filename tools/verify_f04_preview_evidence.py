"""Verify the five F04 preview window cases from preserved ledgers.

Checks only what the window side can prove: identity gate decisions, no-frame,
stale, reconnect/rebind, close, and zero OBS writes. It cannot prove a real OBS
frame path, and a passing result must not be reported as F04 complete.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

EXPECT = {
    "normal": {"presented": 6, "rejects": {}, "closed_by": "timeout"},
    "no_frame": {"presented": 0, "rejects": {}, "closed_by": "timeout"},
    "stale": {"presented": 1, "rejects": {"stale": 2}, "closed_by": "timeout"},
    "reconnect": {
        "presented": 5,
        "rejects": {"capture_mismatch": 1, "generation_mismatch": 1, "invalidated": 1},
        "closed_by": "timeout",
    },
    "close": {"presented": 2, "rejects": {}, "closed_by": "feed"},
}


def load_ledger(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def detail(row):
    raw = row.get("detail")
    return raw if isinstance(raw, dict) else {"value": raw}


def check(case, rows):
    problems = []
    spec = EXPECT[case]
    presented = sum(1 for r in rows if r["kind"] == "frame_presented")
    if presented != spec["presented"]:
        problems.append(f"presented {presented} != {spec['presented']}")
    rejects = {}
    for r in rows:
        if r["kind"] == "reject":
            reason = detail(r).get("reason", "?")
            rejects[reason] = rejects.get(reason, 0) + 1
    if rejects != spec["rejects"]:
        problems.append(f"rejects {rejects} != {spec['rejects']}")
    closed = [detail(r).get("by") for r in rows if r["kind"] == "window_closed"]
    if spec["closed_by"] not in closed:
        problems.append(f"closed_by {closed} != {spec['closed_by']}")
    if any(r["kind"] == "window_created" and r["obs_writes"] != 0 for r in rows):
        problems.append("obs_writes not zero")
    if any(r["kind"] == "frame_presented" and r["obs_writes"] != 0 for r in rows):
        problems.append("obs_writes not zero on present")
    return problems, presented, rejects


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    out = REPO / "review/runtime-private" / f"f04-preview-{a.run}"
    if not out.is_dir():
        raise SystemExit(f"missing run dir: {out}")
    failures = 0
    for case in ("normal", "no_frame", "stale", "reconnect", "close"):
        ledger = out / case / "ledger.jsonl"
        if not ledger.exists():
            print(f"{case}: MISSING ledger")
            failures += 1
            continue
        rows = load_ledger(ledger)
        problems, presented, rejects = check(case, rows)
        status = "ok" if not problems else "FAIL"
        print(f"{case}: {status} presented={presented} rejects={rejects}")
        for p in problems:
            print(f"  - {p}")
        failures += len(problems)
    print(f"f04_preview_evidence: cases=5, failures={failures}")
    print("scope=window_gate_and_lifecycle_only; real_obs_frame_path_and_window_visual_similarity=unverified")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

