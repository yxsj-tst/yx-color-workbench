"""Run stand-in cross-process DXGI producer+consumer; write evidence summary (no OBS)."""

from __future__ import annotations

import hashlib
import json
import mmap
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "product"))
from yx_cwb_s4p import decode_publish  # noqa: E402

PRIVATE = REPO / "review" / "runtime-private"
PRODUCER = PRIVATE / "s4p-crossproc-dxgi-producer.exe"
CONSUMER = PRIVATE / "s4p-crossproc-dxgi-consumer.exe"
SUMMARY = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S6-crossproc-dxgi-summary.json"
MAPPING = "Local\\YXColorWorkbenchPreview-v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_mapping_blob() -> bytes:
    # Windows named mapping via mmap tagname (size ignored when opening existing).
    with mmap.mmap(-1, 128, tagname=MAPPING, access=mmap.ACCESS_READ) as view:
        return bytes(view[:128])


def main() -> int:
    if not PRODUCER.is_file() or not CONSUMER.is_file():
        print("missing producer/consumer exe; build first", file=sys.stderr)
        return 2
    out = Path(tempfile.mkdtemp(prefix="yx-s4p-crossproc-"))
    prod = subprocess.Popen(
        [str(PRODUCER), "--width", "64", "--height", "36", "--seconds", "10"],
        cwd=str(PRIVATE),
    )
    time.sleep(0.8)
    decode_ok = False
    decode_detail: dict = {}
    try:
        try:
            blob = read_mapping_blob()
            header = decode_publish(blob)
            decode_ok = True
            decode_detail = {
                "flags": header.flags,
                "short_edge": header.short_edge,
                "width": header.width,
                "height": header.height,
                "gpu_handle_key": header.gpu_handle_key,
                "sync_state": header.sync_state,
            }
        except Exception as exc:  # ProtocolError or OSError
            decode_detail = {"error": str(exc)}

        completed = subprocess.run(
            [str(CONSUMER), "--out", str(out)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    finally:
        if prod.poll() is None:
            prod.terminate()
            try:
                prod.wait(timeout=5)
            except subprocess.TimeoutExpired:
                prod.kill()

    report_path = out / "s4p-crossproc.json"
    raw_path = out / "s4p-crossproc.bgra8"
    if not report_path.is_file():
        print(completed.stdout)
        print(completed.stderr, file=sys.stderr)
        print("consumer json missing", file=sys.stderr)
        return 2
    report = json.loads(report_path.read_text(encoding="utf-8"))
    summary = {
        "schema": "yx-cwb.p7-ui-s6.crossproc.summary.v1",
        "status": report.get("status"),
        "marker_ok": report.get("marker_ok"),
        "adapter": report.get("adapter"),
        "width": report.get("width"),
        "height": report.get("height"),
        "bytes": report.get("bytes"),
        "obs_producer": False,
        "claim": "crossproc_dxgi_shared_handle",
        "consumer_exit": completed.returncode,
        "cwbp_decode_ok": decode_ok,
        "cwbp_decode": decode_detail,
        "producer_sha256": sha256(PRODUCER),
        "consumer_sha256": sha256(CONSUMER),
        "report_sha256": sha256(report_path),
        "raw_sha256": sha256(raw_path) if raw_path.is_file() else None,
        "work_dir": str(out),
    }
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    ok = (
        summary.get("status") == "pass"
        and summary.get("marker_ok") is True
        and decode_ok
        and decode_detail.get("flags") == 1
        and decode_detail.get("short_edge") == 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
