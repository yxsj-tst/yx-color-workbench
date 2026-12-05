#!/usr/bin/env python3
"""Verify reference-white/v0.1 named luminance anchor vectors."""

from __future__ import annotations

import json
import math
from pathlib import Path

from reference_white import (
    POLICY_ID,
    HLG_SIGNAL_REFERENCE_WHITE,
    SDR_DIFFUSE_WHITE_CD_M2,
    describe_anchors,
    hlg_reference_white_rgb,
    load_method_b_anchor_profile,
    method_b_reference_white_sdr_signal,
    sdr_diffuse_white_signal,
    scale_scene_relative_to_reference_white,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "reference-white-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, profile: dict, tolerance: float) -> float:
    kind = vector["kind"]
    if kind == "hlg_reference_white_rgb":
        actual = hlg_reference_white_rgb()
        expected = vector["hlg_rgb"]
    elif kind == "scale_scene_relative":
        actual = scale_scene_relative_to_reference_white(
            vector["linear_rgb"],
            float(vector["reference_linear"]),
        )
        expected = vector["scaled_rgb"]
    elif kind == "method_b_sdr_signal_at_reference_white":
        actual = method_b_reference_white_sdr_signal(profile)
        expected = vector["sdr_signal"]
    elif kind == "sdr_diffuse_white_signal":
        actual_value = sdr_diffuse_white_signal()
        if abs(actual_value - float(vector["signal"])) > tolerance:
            raise AssertionError(f"{vector['id']}: sdr_diffuse_white_signal mismatch")
        return 0.0
    elif kind == "describe_anchor_display_luma":
        anchors = describe_anchors(profile)
        actual = anchors["hlg_display_eotf_at_reference_white"]["display_luma_cd_m2"]
        expected = float(vector["display_luma_cd_m2"])
        if abs(actual - expected) > tolerance:
            raise AssertionError(
                f"{vector['id']}: display_luma_cd_m2 max_abs={abs(actual - expected):.17g}"
            )
        return abs(actual - expected)
    else:
        raise AssertionError(f"{vector['id']}: unknown vector kind {kind}")

    err = error_vector(actual, expected)
    if err > tolerance:
        raise AssertionError(
            f"{vector['id']}: max_abs={err:.17g} limit={tolerance:.17g}"
        )
    return err


def verify_invalid_cases(items: list[dict]) -> None:
    for item in items:
        try:
            if item["kind"] == "scale_scene_relative":
                scale_scene_relative_to_reference_white(
                    item["linear_rgb"],
                    float(item["reference_linear"]),
                )
            else:
                raise AssertionError(f"{item['id']}: unknown invalid kind")
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected ValueError")


def verify_named_constants(profile: dict, tolerance: float) -> None:
    if HLG_SIGNAL_REFERENCE_WHITE != 0.75:
        raise AssertionError("hlg_signal_reference_white_constant_mismatch")
    if abs(SDR_DIFFUSE_WHITE_CD_M2 - profile["sdr_display"]["peak_cd_m2"]) > tolerance:
        raise AssertionError("sdr_diffuse_white_cd_m2_not_aligned_with_anchor_profile_peak")
    anchors = describe_anchors(profile)
    if anchors["policy"] != POLICY_ID:
        raise AssertionError("describe_anchors_policy_mismatch")
    if not anchors["method_b_sdr_signal_at_hlg_reference_white"]["not_normative_itu_method_b"]:
        raise AssertionError("describe_anchors_missing_not_normative_flag")


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    if data.get("policy") != POLICY_ID:
        raise AssertionError("json_policy_mismatch")
    tolerance = float(data["tolerance_max_abs"])
    profile_rel = data["method_b_profile"]["json"]
    profile = load_method_b_anchor_profile(ROOT / profile_rel)
    if profile.get("schema") != "yx-color-workbench.method-b-anchor-profile.v0.1":
        raise AssertionError("method_b_profile_schema_mismatch")

    worst_error = 0.0
    for vector in data["vectors"]:
        worst_error = max(worst_error, verify_vector(vector, profile, tolerance))

    verify_invalid_cases(data.get("invalid_vectors", []))
    verify_named_constants(profile, tolerance)

    total = len(data["vectors"])
    invalid_count = len(data.get("invalid_vectors", []))
    print(f"reference_white_vectors: count={total}, passed={total}, failed=0")
    print(f"invalid_reference_white_rejections={invalid_count}")
    print(f"max_abs_error={worst_error:.17g}")
    print(f"method_b_profile={data['method_b_profile']['policy']}")
    print(f"hlg_display_gamma={profile['hlg_display']['gamma']}")
    display_luma = describe_anchors(profile)["hlg_display_eotf_at_reference_white"][
        "display_luma_cd_m2"
    ]
    if not math.isfinite(display_luma):
        raise AssertionError("display_luma_non_finite")
    print(f"hlg_reference_white_display_luma_cd_m2={display_luma:.17g}")
    print(
        "stage_status=synthetic_cpu_reference_white_anchors_not_itu_unique_not_hardware_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())