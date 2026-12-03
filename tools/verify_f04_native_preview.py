"""Verify the F04 native frame-path evidence from preserved artifacts.

Reads only what the run left on disk: feed lines written by the OBS-side probe,
the window ledger, the captured RGBA bytes, and the collection hash before/after.
A pass means the real OBS render reached the window; it says nothing about
performance, visual colour accuracy beyond the exact source colour, or OBS 33
until that version is in the same run.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"

EXPECT = {
    "normal": {"frames": 6, "presented": 6, "rejects": {}},
    "no_frame": {"frames": 0, "presented": 0, "rejects": {}},
    "stale": {"frames": 2, "presented": 1, "rejects": {"stale": 1}},
    "reconnect": {"frames": 8, "presented": 5,
                  "rejects": {"capture_mismatch": 1, "generation_mismatch": 1, "invalidated": 1}},
    "close": {"frames": 2, "presented": 2, "rejects": {}},
}


def parse_feed(path):
    frames, notes, binds = [], [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("frame "):
            frames.append(dict(kv.split("=", 1) for kv in line.split()[1:]))
        elif line.startswith("note "):
            notes.append(line[5:].strip())
        elif line.startswith("bind "):
            binds.append(line)
    return frames, notes, binds


def window_rows(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def check_case(case, d):
    problems = []
    feed, notes, _ = parse_feed(d / "feed.txt")
    if "module_ready" not in notes:
        problems.append("probe never signalled module_ready")
    if "emit_failed" in notes:
        problems.append("probe reported emit_failed")
    if len(feed) != EXPECT[case]["frames"]:
        problems.append(f"frames {len(feed)} != {EXPECT[case]['frames']}")

    rows = window_rows(d / "window-ledger.jsonl")
    summary = next((r for r in rows if r["kind"] == "summary"), None)
    if not summary:
        problems.append("window ledger has no summary")
        return problems
    presented = summary["detail"].get("presented", -1)
    if presented != EXPECT[case]["presented"]:
        problems.append(f"presented {presented} != {EXPECT[case]['presented']}")
    rejects = {}
    for r in rows:
        if r["kind"] == "reject":
            reason = r["detail"].get("reason")
            rejects[reason] = rejects.get(reason, 0) + 1
    if rejects != EXPECT[case]["rejects"]:
        problems.append(f"rejects {rejects} != {EXPECT[case]['rejects']}")
    if any(r["obs_writes"] for r in rows):
        problems.append("window reported obs_writes")

    proc = dict(l.split("=", 1) for l in (d / "process.txt").read_text(encoding="utf-8").splitlines()
                if "=" in l)
    if proc.get("sha_before") != proc.get("sha_after"):
        problems.append("collection hash changed")
    if case == "close" and "{\"by\":\"feed\"}" not in (d / "window-ledger.jsonl").read_text(encoding="utf-8"):
        problems.append("close case did not close by feed command")

    for f in feed:
        p = Path(f["path"])
        if not p.exists():
            problems.append(f"missing frame file {p.name}")
            continue
        data = p.read_bytes()
        if len(data) != int(f["w"]) * int(f["h"]) * 4:
            problems.append(f"frame size mismatch {p.name}")
        if case == "normal" and any(data[i:i + 3] != b"\x00\xff\x00" for i in range(0, len(data), 4)):
            problems.append(f"pixels are not the expected colour source output in {p.name}")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30,33")
    a = ap.parse_args()
    failures = 0
    for version in a.versions.split(","):
        root = PRIVATE / f"f04-native-{a.run}" / version
        if not root.is_dir():
            print(f"{version}: MISSING run dir {root}")
            failures += 1
            continue
        for case in EXPECT:
            d = root / case
            if not d.is_dir():
                print(f"{version}/{case}: MISSING")
                failures += 1
                continue
            problems = check_case(case, d)
            print(f"{version}/{case}: {'ok' if not problems else 'FAIL'}")
            for p in problems:
                print("  -", p)
            failures += len(problems)
    print(f"f04_native_evidence: failures={failures}")
    print("scope=real_obs_scene_render_to_window; performance_and_visual_colour_accuracy=unverified")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
