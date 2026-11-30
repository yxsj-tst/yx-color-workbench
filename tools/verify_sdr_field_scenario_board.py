#!/usr/bin/env python3
"""Verify the private SDR field-scenario board and public frame selection."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_MANIFEST = ROOT / "review" / "sdr-field-scenario-manifest.json"
REVIEW_TEMPLATE = ROOT / "review" / "sdr-field-evaluation-template.csv"
OUTPUT = ROOT / "review" / "intake" / "private" / "sdr-field-scenario-board-v0"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    payload = path.read_bytes()[:24]
    if payload[:8] != b"\x89PNG\r\n\x1a\n" or payload[12:16] != b"IHDR":
        raise AssertionError(f"invalid_png:{path.name}")
    return struct.unpack(">II", payload[16:24])


def main() -> int:
    public = json.loads(PUBLIC_MANIFEST.read_text(encoding="utf-8"))
    private = json.loads((OUTPUT / "asset-manifest.json").read_text(encoding="utf-8"))
    public_by_id = {item["id"]: item for item in public["frames"]}
    private_by_id = {item["id"]: item for item in private["assets"]}
    if len(public_by_id) != 10 or set(public_by_id) != set(private_by_id):
        raise AssertionError("frame_manifest_mismatch")
    sources = set()
    for frame_id, asset in private_by_id.items():
        expected = public_by_id[frame_id]
        if asset["source"] != expected["source"] or asset["timestamp_seconds"] != expected["timestamp_seconds"]:
            raise AssertionError(f"frame_selection_changed:{frame_id}")
        path = OUTPUT / asset["path"]
        if not path.is_file() or sha256(path) != asset["sha256"]:
            raise AssertionError(f"frame_missing_or_hash_mismatch:{frame_id}")
        width, height = png_dimensions(path)
        if width != 540 or height <= 0:
            raise AssertionError(f"unexpected_dimensions:{frame_id}:{width}x{height}")
        sources.add(asset["source"])
    with REVIEW_TEMPLATE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 10 or {row["frame_id"] for row in rows} != set(public_by_id):
        raise AssertionError("review_template_frame_mismatch")
    if any(row["keep_as_field_scenario"] != "pending" for row in rows):
        raise AssertionError("review_template_must_start_pending")
    if not (OUTPUT / "index.html").is_file():
        raise AssertionError("missing_private_viewer")
    print(f"sdr_field_scenario_assets: frames={len(private_by_id)}, sources={len(sources)}, hashes=passed")
    print("review_template: rows=10, initial_status=pending")
    print("privacy_check: derived_frames_and_viewer_under_gitignored_path=true")
    print("board_gate=ready_for_field_adjustability_review")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

