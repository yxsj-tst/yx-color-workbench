"""Run the F04 preview window against five contract cases; preserve raw ledgers.

The frame source here is a synthetic feed: this proves the window side of the
contract (identity gate, no-frame, stale, reconnect, close, zero OBS writes).
A native OBS frame source is NOT part of this run and must not be inferred.

The window process is started BEFORE the feed is written, otherwise older frames
arrive already past the display budget and every case would look stale.
"""
import argparse
import ctypes
import json
import os
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXE = REPO / "review/runtime-private/f04-preview-window.exe"
W, H = 320, 180


def tick():
    return ctypes.windll.kernel32.GetTickCount64()


def frame_bytes(seed, w=W, h=H):
    data = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            data[i] = (x * 3 + seed * 17) % 256
            data[i + 1] = (y * 5 + seed * 11) % 256
            data[i + 2] = (x * y + seed * 7) % 256
            data[i + 3] = 255
    return bytes(data)


class Feed:
    def __init__(self, path):
        self.path = path
        self.f = open(path, "a", encoding="utf-8", buffering=1)

    def bind(self, gen, cap):
        self.f.write(f"bind gen={gen} cap={cap}\n")

    def frame(self, case, seq, gen, cap, produced, stage="graded", fmt="RGBA8", w=W, h=H):
        p = self.path.parent / f"frame-{case}-{seq}-{gen}.rgba"
        p.write_bytes(frame_bytes(seq + gen * 3, w, h))
        self.f.write(
            f"frame seq={seq} gen={gen} cap={cap} produced={produced} w={w} h={h} "
            f"stage={stage} fmt={fmt} path={str(p).replace(os.sep, '/')}\n"
        )

    def close_signal(self):
        self.f.write("close\n")
        self.f.close()


def script(case, feed):
    now = tick
    if case == "normal":
        feed.bind(1, "cap-a")
        for seq in range(1, 7):
            feed.frame(case, seq, 1, "cap-a", now())
            time.sleep(0.04)
    elif case == "no_frame":
        feed.bind(1, "cap-a")
        time.sleep(0.9)
    elif case == "stale":
        feed.bind(1, "cap-a")
        feed.frame(case, 1, 1, "cap-a", now() - 1200)
        time.sleep(0.05)
        feed.frame(case, 2, 1, "cap-a", now() - 900)
        time.sleep(0.05)
        feed.frame(case, 3, 1, "cap-a", now())
    elif case == "reconnect":
        feed.bind(1, "cap-a")
        feed.frame(case, 1, 1, "cap-a", now())
        time.sleep(0.04)
        feed.frame(case, 2, 1, "cap-a", now())
        time.sleep(0.04)
        feed.bind(2, "cap-b")          # reconnect to a new capture session
        feed.frame(case, 3, 1, "cap-a", now())  # late frame from old capture
        time.sleep(0.04)
        feed.frame(case, 1, 2, "cap-b", now())
        time.sleep(0.04)
        feed.frame(case, 2, 2, "cap-b", now())
        time.sleep(0.04)
        feed.frame(case, 3, 3, "cap-b", now())  # generation changed without rebind
        time.sleep(0.04)
        feed.frame(case, 4, 3, "cap-b", now())  # now invalidated
        time.sleep(0.04)
        feed.bind(3, "cap-b")
        feed.frame(case, 1, 3, "cap-b", now())
    elif case == "close":
        feed.bind(1, "cap-a")
        feed.frame(case, 1, 1, "cap-a", now())
        time.sleep(0.05)
        feed.frame(case, 2, 1, "cap-a", now())
        time.sleep(0.05)
        feed.close_signal()
    else:
        raise SystemExit("unknown case " + case)


def run_case(case, outdir, exe):
    case_dir = outdir / case
    case_dir.mkdir()
    ledger = case_dir / "ledger.jsonl"
    feed_path = case_dir / "feed.txt"
    feed_path.write_text("", encoding="utf-8")  # window opens on an empty feed
    shot = case_dir / "window.bmp"
    cmd = [str(exe), "--feed", str(feed_path), "--ledger", str(ledger),
           "--screenshot", str(shot), "--title", f"F04 Preview {case}",
           "--max-seconds", "3", "--capture-after", "2" if case in ("normal", "reconnect") else "99"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(0.35)  # let the window come up before the first frame
    feed = Feed(feed_path)
    try:
        script(case, feed)
    finally:
        if not feed.f.closed:
            feed.f.flush()
            feed.f.close()
    try:
        stdout, stderr = proc.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate()
    (case_dir / "process.txt").write_text(
        f"exit={proc.returncode}\nstdout={stdout}\nstderr={stderr}\n", encoding="utf-8")
    return case_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    assert a.run.isalnum()
    if not EXE.exists():
        raise SystemExit("build first: tools/build_f04_preview_window.ps1")
    out = REPO / "review/runtime-private" / f"f04-preview-{a.run}"
    out.mkdir(exist_ok=False)
    started = tick()
    for case in ("normal", "no_frame", "stale", "reconnect", "close"):
        d = run_case(case, out, EXE)
        rows = [json.loads(x) for x in (d / "ledger.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        summary = next((r["detail"] for r in rows if r["kind"] == "summary"), {})
        exit_code = (d / "process.txt").read_text(encoding="utf-8").splitlines()[0]
        print(f"{case}: rows={len(rows)} {exit_code} summary={summary}")
    print(f"elapsed_ms={tick() - started}")


if __name__ == "__main__":
    main()
