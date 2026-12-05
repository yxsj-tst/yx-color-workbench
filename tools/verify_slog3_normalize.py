#!/usr/bin/env python3
"""Verify S-Log3 → scene-linear normalization reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from slog3_normalize import (
    CUT_LINEAR_REFLECTION,
    CUT_NORMALIZED_CODE,
    POLICY_ID,
    decode_slog3_rgb,
    normalize_slog3_v01,
    pipeline_slog3_to_working,
    scene_linear_to_slog3,
    validate_slog3_rgb,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "slog3-normalize-v0.1.json"
WORKING_DOMAIN_PATH = ROOT / "tests" / "reference" / "working-domain-vectors.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_decode_vector(vector: dict, tolerance: float) -> None:
    result = normalize_slog3_v01(vector["slog3_rgb"])
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["clipped_flag"] != vector["clipped_flag"]:
        raise AssertionError(f"{vector['id']}: clipped_flag mismatch")
    if result["slog3_rgb_used"] != vector.get("slog3_rgb_used", vector["slog3_rgb"]):
        raise AssertionError(f"{vector['id']}: slog3_rgb_used mismatch")
    err = error_vector(result["scene_linear_rgb"], vector["scene_linear_rgb"])
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: scene_linear max_abs={err:.17g} limit={tolerance:.17g}")


def verify_working_chain(vector: dict, tolerance: float) -> None:
    wd = json.loads(WORKING_DOMAIN_PATH.read_text(encoding="utf-8"))
    matrix = wd["spaces"][vector["primary_space"]]["to_working_matrix"]
    result = pipeline_slog3_to_working(vector["slog3_rgb"], matrix)
    verify_decode_vector(vector, tolerance)
    err = error_vector(result["working_rgb"], vector["working_rgb"])
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: working_rgb max_abs={err:.17g} limit={tolerance:.17g}")


def verify_round_trip(vector: dict, tolerance: float) -> None:
    rebuilt = [scene_linear_to_slog3(value) for value in vector["scene_linear_rgb"]]
    err = error_vector(rebuilt, vector["slog3_rgb_round_trip"])
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: encode_round_trip max_abs={err:.17g} limit={tolerance:.17g}")


def verify_invalid_vectors(items: list[dict]) -> None:
    for item in items:
        try:
            validate_slog3_rgb(item["slog3_rgb"])
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(f"{item['id']}: expected {item['expected_error']} got {exc}")
        else:
            raise AssertionError(f"{item['id']}: expected invalid_slog3_signal")


def verify_knee_continuity(tolerance: float) -> None:
    left = decode_slog3_rgb([CUT_NORMALIZED_CODE - 1e-12])[0]
    right = decode_slog3_rgb([CUT_NORMALIZED_CODE])[0]
    if abs(left - CUT_LINEAR_REFLECTION) > tolerance or abs(right - CUT_LINEAR_REFLECTION) > tolerance:
        raise AssertionError("knee_continuity_failed")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = float(profile["tolerance_max_abs"])
    decode_count = 0
    chain_count = 0
    round_trip_count = 0
    worst_error = 0.0

    for vector in profile["vectors"]:
        if vector.get("stage") == "working_chain":
            verify_working_chain(vector, tolerance)
            chain_count += 1
        else:
            verify_decode_vector(vector, tolerance)
        decode_count += 1
        result = normalize_slog3_v01(vector["slog3_rgb"])
        worst_error = max(worst_error, error_vector(result["scene_linear_rgb"], vector["scene_linear_rgb"]))
        if "slog3_rgb_round_trip" in vector:
            verify_round_trip(vector, tolerance)
            round_trip_count += 1

    verify_invalid_vectors(profile.get("invalid_slog3_vectors", []))
    verify_knee_continuity(tolerance)

    published = profile.get("published_anchor_checks", [])
    for item in published:
        linear = decode_slog3_rgb([item["slog3_code"]])[0]
        if abs(linear - item["expected_reflection"]) > tolerance:
            raise AssertionError(f"{item['id']}: published_anchor_failed")

    print(
        f"slog3_normalize_vectors: count={decode_count}, passed={decode_count}, failed=0"
    )
    print(f"working_domain_chained={chain_count}")
    print(f"encode_round_trip_vectors={round_trip_count}")
    print(f"invalid_slog3_rejections={len(profile.get('invalid_slog3_vectors', []))}")
    print(f"published_anchor_checks={len(published)}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_reference_sony_published_curve_not_camera_hdmi_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())