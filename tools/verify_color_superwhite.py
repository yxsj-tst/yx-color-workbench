#!/usr/bin/env python3
"""Verify project-owned color-superwhite/v0 policy after Method B tone mapping."""

from __future__ import annotations

import json
import math
from pathlib import Path

from color_superwhite import (
    POLICY_ID,
    is_colored_superwhite,
    pipeline_color_superwhite_v0,
    validate_hlg_rgb,
)
from verify_method_b_anchor_profile import LUMA709, pipeline as method_b_pipeline


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "color-superwhite-v0.json"
METHOD_B_ANCHOR_PATH = ROOT / "tests" / "reference" / "method-b-anchor-profile-v0.1.json"


def error_scalar(actual: float, expected: float) -> float:
    return abs(actual - expected)


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, profile: dict, tolerance: float) -> None:
    result = pipeline_color_superwhite_v0(vector["hlg_rgb"], profile)
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["policy_path"] != vector["policy_path"]:
        raise AssertionError(f"{vector['id']}: policy_path mismatch")
    if result["chroma_reduced"] != vector["chroma_reduced"]:
        raise AssertionError(f"{vector['id']}: chroma_reduced mismatch")

    if is_colored_superwhite(vector["hlg_rgb"]):
        if vector["policy_path"] != "colored_superwhite_mapped_y_desaturation":
            raise AssertionError(f"{vector['id']}: expected colored super-white path")

    errors = [
        error_vector(result["display_rgb_cd_m2"], vector["display_rgb_cd_m2"]),
        error_scalar(result["display_luma_cd_m2"], vector["display_luma_cd_m2"]),
        error_scalar(result["mapped_luma_cd_m2"], vector["mapped_luma_cd_m2"]),
        error_scalar(result["mapped_y_linear"], vector["mapped_y_linear"]),
        error_vector(result["raw_bt709_linear"], vector["raw_bt709_linear"]),
        error_scalar(result["gamut_scale"], vector["gamut_scale"]),
        error_vector(result["mapped_bt709_linear"], vector["mapped_bt709_linear"]),
        error_vector(result["sdr_signal"], vector["sdr_signal"]),
    ]
    vector_error = max(errors)
    if vector_error > tolerance:
        raise AssertionError(f"{vector['id']}: max_abs={vector_error:.17g} limit={tolerance:.17g}")

    if not all(0.0 <= value <= 1.0 for value in result["mapped_bt709_linear"]):
        raise AssertionError(f"{vector['id']}: mapped_bt709_out_of_range")

    mapped_y = result["mapped_y_linear"]
    output_luma = sum(weight * value for weight, value in zip(LUMA709, result["mapped_bt709_linear"]))
    if mapped_y >= 1.0 - profile["gamut_map"]["numeric_boundary_epsilon"]:
        if result["mapped_bt709_linear"] != [1.0, 1.0, 1.0]:
            raise AssertionError(f"{vector['id']}: peak_mapped_y_must_collapse_to_white")
    elif is_colored_superwhite(vector["hlg_rgb"]):
        luma_tol = float(profile.get("luminance_preserve_max_abs", 1e-5))
        if abs(output_luma - mapped_y) > luma_tol:
            raise AssertionError(f"{vector['id']}: colored_superwhite_luminance_drift")


def verify_in_range_matches_method_b(vector: dict, profile: dict, tolerance: float) -> None:
    if not all(0.0 <= value <= 1.0 for value in vector["hlg_rgb"]):
        return
    anchor = json.loads(METHOD_B_ANCHOR_PATH.read_text(encoding="utf-8"))
    anchor_profile = {
        "hlg_display": profile["hlg_display"],
        "sdr_display": profile["sdr_display"],
        "tone_curve": profile["tone_curve"],
        "gamut_map": profile["gamut_map"],
    }
    legacy = method_b_pipeline(vector["hlg_rgb"], anchor_profile)
    current = pipeline_color_superwhite_v0(vector["hlg_rgb"], profile)
    delta = max(abs(a - b) for a, b in zip(legacy["mapped_bt709_linear"], current["mapped_bt709_linear"]))
    if delta > tolerance:
        raise AssertionError(f"{vector['id']}: in_range_diverges_from_gamut_hard_v0 delta={delta}")


def verify_invalid_vectors(invalid_vectors: list[dict]) -> None:
    for item in invalid_vectors:
        try:
            validate_hlg_rgb(item["hlg_rgb"])
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(f"{item['id']}: expected {item['expected_error']} got {exc}")
        else:
            raise AssertionError(f"{item['id']}: expected invalid_hlg_signal")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = profile["tolerance_max_abs"]
    colored_superwhite = 0
    worst_error = 0.0

    for vector in profile["vectors"]:
        result = pipeline_color_superwhite_v0(vector["hlg_rgb"], profile)
        verify_vector(vector, profile, tolerance)
        verify_in_range_matches_method_b(vector, profile, tolerance)
        if is_colored_superwhite(vector["hlg_rgb"]):
            colored_superwhite += 1
        worst_error = max(
            worst_error,
            max(
                error_vector(result["mapped_bt709_linear"], vector["mapped_bt709_linear"]),
                error_vector(result["sdr_signal"], vector["sdr_signal"]),
            ),
        )

    verify_invalid_vectors(profile.get("invalid_hlg_vectors", []))

    print(
        f"color_superwhite_vectors: count={len(profile['vectors'])}, "
        f"passed={len(profile['vectors'])}, failed=0"
    )
    print(f"colored_superwhite_vectors={colored_superwhite}")
    print(f"invalid_hlg_rejections={len(profile.get('invalid_hlg_vectors', []))}")
    print(f"max_abs_error={worst_error:.17g}")
    print("policy_status=project_owned_not_normative_itu_not_appearance_gate_not_p2_gate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())