#!/usr/bin/env python3
"""Verify RGB integer code range-expand reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from range_expand import (
    POLICY_ID,
    expand_range_v01,
    expand_single_code,
    validate_rgb_code,
    validate_rgb_codes,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "range-expand-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, tolerance: float) -> float:
    result = expand_range_v01(
        vector["rgb_codes"],
        int(vector["bit_depth"]),
        vector["range"],
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["range"] != vector.get("range_canonical", vector["range"]):
        raise AssertionError(f"{vector['id']}: canonical range mismatch")
    if result["below_nominal_black"] != vector["below_nominal_black"]:
        raise AssertionError(f"{vector['id']}: below_nominal_black mismatch")
    if result["above_nominal_white"] != vector["above_nominal_white"]:
        raise AssertionError(f"{vector['id']}: above_nominal_white mismatch")
    err = error_vector(result["normalized_rgb"], vector["normalized_rgb"])
    if err > tolerance:
        raise AssertionError(
            f"{vector['id']}: normalized_rgb max_abs={err:.17g} limit={tolerance:.17g}"
        )
    return err


def verify_invalid_cases(items: list[dict]) -> None:
    for item in items:
        kind = item["kind"]
        try:
            if kind == "validate_code":
                validate_rgb_code(item["code"], item["max_code"])
            elif kind == "validate_codes":
                validate_rgb_codes(item["rgb_codes"], item["bit_depth"])
            elif kind == "expand":
                expand_range_v01(
                    item["rgb_codes"],
                    item["bit_depth"],
                    item["range"],
                )
            else:
                raise AssertionError(f"{item['id']}: unknown invalid kind {kind}")
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected ValueError")


def verify_narrow_formula_anchors(tolerance: float) -> None:
    sw8, b8, a8 = expand_single_code(255, 8, "narrow")
    if abs(sw8 - 1.091324200913242) > tolerance:
        raise AssertionError("narrow_8_superwhite_formula_mismatch")
    if not a8:
        raise AssertionError("narrow_8_superwhite_above_flag_expected")
    sw10, _, a10 = expand_single_code(1023, 10, "narrow")
    if abs(sw10 - 1.0947488584474885) > tolerance:
        raise AssertionError("narrow_10_superwhite_formula_mismatch")
    if not a10:
        raise AssertionError("narrow_10_superwhite_above_flag_expected")
    below10, bl10, _ = expand_single_code(32, 10, "narrow")
    if not bl10:
        raise AssertionError("narrow_10_below_black_flag_expected")
    if below10 >= 0.0:
        raise AssertionError("narrow_10_below_black_negative_norm_expected")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = float(profile["tolerance_max_abs"])
    worst_error = 0.0

    for vector in profile["vectors"]:
        worst_error = max(worst_error, verify_vector(vector, tolerance))

    verify_invalid_cases(profile.get("invalid_vectors", []))
    verify_narrow_formula_anchors(tolerance)

    total = len(profile["vectors"])
    invalid_count = len(profile.get("invalid_vectors", []))
    print(f"range_expand_vectors: count={total}, passed={total}, failed=0")
    print(f"invalid_range_expand_rejections={invalid_count}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_reference_range_expand_not_camera_hdmi_not_p2_gate_not_delivery_pack"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())