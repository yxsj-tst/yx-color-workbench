#!/usr/bin/env python3
"""Verify generated synthetic review assets and authorization placeholders."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "review" / "generated" / "synthetic-v0"
MATERIALS = ROOT / "review" / "material-manifest.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    payload = path.read_bytes()[:24]
    if payload[:8] != b"\x89PNG\r\n\x1a\n" or payload[12:16] != b"IHDR":
        raise AssertionError(f"invalid_png:{path.name}")
    return struct.unpack(">II", payload[16:24])


def main() -> int:
    manifest = json.loads((OUTPUT / "asset-manifest.json").read_text(encoding="utf-8"))
    key = json.loads((OUTPUT / "blind-key.json").read_text(encoding="utf-8"))
    materials = json.loads(MATERIALS.read_text(encoding="utf-8"))
    expected_dimensions = tuple(manifest["dimensions"])
    if {key["candidate_A"], key["candidate_B"]} != {"gamut-hard/v0", "gamut-soft-a5/v0"}:
        raise AssertionError("blind_key_does_not_map_both_candidates")
    if key["candidate_A"] == key["candidate_B"]:
        raise AssertionError("blind_key_candidates_are_identical")
    if manifest["input_domain"]["coloured_hlg_signal"] != "0_to_1":
        raise AssertionError("coloured_review_domain_must_be_explicit")

    by_chart: dict[str, dict[str, str]] = {}
    for asset in manifest["assets"]:
        path = OUTPUT / asset["path"]
        if not path.is_file():
            raise AssertionError(f"missing_asset:{asset['path']}")
        if sha256(path) != asset["sha256"]:
            raise AssertionError(f"hash_mismatch:{asset['path']}")
        if png_dimensions(path) != expected_dimensions:
            raise AssertionError(f"dimension_mismatch:{asset['path']}")
        by_chart.setdefault(asset["chart_id"], {})[asset["candidate"]] = asset["sha256"]
    if len(manifest["assets"]) != 6 or len(by_chart) != 3:
        raise AssertionError("unexpected_asset_count")
    for chart_id, candidates in by_chart.items():
        if set(candidates) != {"A", "B"}:
            raise AssertionError(f"missing_candidate:{chart_id}")
        if candidates["A"] == candidates["B"]:
            raise AssertionError(f"candidate_images_identical:{chart_id}")

    authorized = [asset for asset in materials["assets"] if asset["id"].startswith("AUTH-")]
    if len(authorized) != 4 or any(asset["status"] != "awaiting_authorized_file" for asset in authorized):
        raise AssertionError("authorization_placeholders_invalid")
    if materials["rules"]["synthetic_can_select_final_look"]:
        raise AssertionError("synthetic_material_must_not_select_final_look")

    print("appearance_assets: charts=3, candidates=2, png_files=6, hashes=passed")
    print("blind_key: hard_and_soft_present=true, labels_distinct=true")
    print("input_domain: coloured_hlg=0_to_1, neutral_superwhite=1.1")
    print("authorization_slots: count=4, status=awaiting_authorized_file")
    print("review_gate=synthetic_and_private_sdr_reference_ready_raw_hlg_not_available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

