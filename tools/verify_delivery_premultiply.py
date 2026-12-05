#!/usr/bin/env python3
"""Verify delivery-premultiply/v0.1 reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from delivery_premultiply import (
    POLICY_ID,
    prepare_delivery_rgba_v01,
    restore_straight_rgba_v01,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "delivery-premultiply-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, tolerance: float) -> float:
    result = prepare_delivery_rgba_v01(
        vector["rgb_in"], vector["alpha_in"], mode=vector["mode"]
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["mode"] != vector["mode"]:
        raise AssertionError(f"{vector['id']}: mode mismatch")
    if result["limited_pack_carries_alpha"] is not False:
        raise AssertionError(f"{vector['id']}: limited_pack_carries_alpha must be false")
    if result["display_over"] is not False:
        raise AssertionError(f"{vector['id']}: display_over must be false")
    worst = error_vector(result["rgb"], vector["rgb"])
    if worst > tolerance:
        raise AssertionError(f"{vector['id']}: rgb max_abs={worst}")
    if abs(result["alpha"] - vector["alpha"]) > tolerance:
        raise AssertionError(f"{vector['id']}: alpha mismatch")
    if result["alpha_clipped_flag"] != vector["alpha_clipped_flag"]:
        raise AssertionError(f"{vector['id']}: alpha_clipped_flag mismatch")
    if vector["mode"] == "premultiplied":
        back = restore_straight_rgba_v01(result["rgb"], result["alpha"])
        rt_err = error_vector(back["rgb"], vector["round_trip_rgb"])
        if rt_err > tolerance:
            raise AssertionError(f"{vector['id']}: round_trip_rgb max_abs={rt_err}")
        if back["zero_alpha"] != vector["round_trip_zero_alpha"]:
            raise AssertionError(f"{vector['id']}: round_trip_zero_alpha mismatch")
        worst = max(worst, rt_err)
    return worst


def verify_invalid_vectors(items: list[dict]) -> None:
    for item in items:
        try:
            prepare_delivery_rgba_v01(
                item["rgb_in"], item["alpha_in"], mode=item["mode"]
            )
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected reject")


def verify_honesty(profile: dict) -> None:
    honesty = profile.get("honesty", {})
    for key in (
        "p2_gate",
        "hardware_chain",
        "display_over",
        "obs_texture_delivery",
    ):
        if honesty.get(key) is not False:
            raise AssertionError(f"honesty.{key} must be false")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    verify_honesty(profile)
    if profile.get("status") != (
        "synthetic_cpu_delivery_premultiply_not_display_over_not_obs_not_p2_gate"
    ):
        raise AssertionError("profile status mismatch")

    tolerance = float(profile["tolerance_max_abs"])
    worst = 0.0
    for vector in profile["vectors"]:
        worst = max(worst, verify_vector(vector, tolerance))
    invalid = profile.get("invalid_vectors", [])
    verify_invalid_vectors(invalid)

    total = len(profile["vectors"])
    print(f"delivery_premultiply_vectors: count={total}, passed={total}, failed=0")
    print(f"invalid_delivery_rejections={len(invalid)}")
    print(f"max_abs_error={worst:.17g}")
    print(
        "stage_status=synthetic_cpu_delivery_premultiply_not_display_over_not_obs_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
