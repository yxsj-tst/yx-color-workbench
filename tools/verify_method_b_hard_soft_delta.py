#!/usr/bin/env python3
"""Verify Method B hard vs soft delta comparison reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from method_b_hard_soft_delta import (
    POLICY_ID,
    _load_hard_pipeline,
    load_soft_profile,
    run_method_b_hard_soft_delta_v01,
)
from reference_white import load_method_b_anchor_profile


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "method-b-hard-soft-delta-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_chain_vector(vector: dict, tolerance: float, luma_tol: float) -> float:
    result = run_method_b_hard_soft_delta_v01(
        vector["hlg_rgb"], include_limited_rgb=True
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["appearance_gate"] is not False:
        raise AssertionError(f"{vector['id']}: appearance_gate must be false")
    worst = 0.0
    for key in (
        "hard_mapped_bt709_linear",
        "soft_mapped_bt709_linear",
        "hard_sdr_signal",
        "soft_sdr_signal",
    ):
        err = error_vector(result[key], vector[key])
        worst = max(worst, err)
        if err > tolerance:
            raise AssertionError(f"{vector['id']}: {key} max_abs={err}")
    for key in (
        "hard_soft_delta_linear_max_abs",
        "hard_soft_delta_sdr_signal_max_abs",
    ):
        if abs(result[key] - vector[key]) > tolerance:
            raise AssertionError(f"{vector['id']}: {key} mismatch")
    if abs(result["tone_mapped_luma_match"] - vector["tone_mapped_luma_match"]) > luma_tol:
        raise AssertionError(f"{vector['id']}: tone_mapped_luma_match mismatch")
    # Soft JSON published linear delta must match within tolerance.
    if (
        abs(
            result["hard_soft_delta_linear_max_abs"]
            - vector["published_soft_json_hard_soft_delta_max_abs"]
        )
        > tolerance
    ):
        raise AssertionError(f"{vector['id']}: published soft JSON linear delta mismatch")
    actual_pack = result["parallel_limited_rgb"]
    expected_pack = vector["parallel_limited_rgb"]
    if actual_pack["hard_limited_rgb_codes"] != expected_pack["hard_limited_rgb_codes"]:
        raise AssertionError(f"{vector['id']}: hard_limited_rgb_codes mismatch")
    if actual_pack["soft_limited_rgb_codes"] != expected_pack["soft_limited_rgb_codes"]:
        raise AssertionError(f"{vector['id']}: soft_limited_rgb_codes mismatch")
    if (
        actual_pack["hard_soft_code_delta_max_abs"]
        != expected_pack["hard_soft_code_delta_max_abs"]
    ):
        raise AssertionError(f"{vector['id']}: hard_soft_code_delta_max_abs mismatch")
    if actual_pack.get("role") != "comparison_pack_not_serial_delivery":
        raise AssertionError(f"{vector['id']}: parallel pack role missing")
    return worst


def verify_invalid_vectors(items: list[dict]) -> None:
    hard = _load_hard_pipeline()
    hard_profile = load_method_b_anchor_profile()
    for item in items:
        try:
            hard(item["hlg_rgb"], hard_profile)
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected reject at hard pipeline entry")


def verify_honesty(profile: dict) -> None:
    honesty = profile.get("honesty", {})
    for key in (
        "p2_gate",
        "hardware_chain",
        "appearance_gate",
        "obs_encode",
        "platform_delivery",
    ):
        if honesty.get(key) is not False:
            raise AssertionError(f"honesty.{key} must be false")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    verify_honesty(profile)
    if profile.get("status") != (
        "synthetic_cpu_method_b_hard_soft_delta_not_appearance_gate_not_obs_not_p2_gate"
    ):
        raise AssertionError("profile status mismatch")
    # Ensure soft profile still loads (orchestrator dependency).
    load_soft_profile()

    tolerance = float(profile["tolerance_max_abs"])
    luma_tol = float(profile["tone_luma_match_tolerance"])
    worst = 0.0
    for vector in profile["vectors"]:
        worst = max(worst, verify_chain_vector(vector, tolerance, luma_tol))
    invalid = profile.get("invalid_hlg_vectors", [])
    verify_invalid_vectors(invalid)

    total = len(profile["vectors"])
    print(
        f"method_b_hard_soft_delta_vectors: count={total}, passed={total}, failed=0"
    )
    print(f"invalid_hlg_rejections={len(invalid)}")
    print(f"max_abs_error={worst:.17g}")
    print(
        "stage_status=synthetic_cpu_method_b_hard_soft_delta_not_appearance_gate_not_obs_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
