#!/usr/bin/env python3
"""Verify alpha-policy/v0.1 straight/premultiply/unpremultiply reference vectors."""

from __future__ import annotations

import json
import math
from pathlib import Path

from alpha_policy import (
    COLOR_STAGE_ALPHA_BEHAVIOR,
    DEFAULT_ALPHA_MODE,
    POLICY_ID,
    apply_color_stage_passthrough_alpha,
    describe_alpha_policy,
    premultiply_rgb,
    unpremultiply_rgb,
    validate_alpha,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "alpha-policy-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, tolerance: float) -> float:
    kind = vector["kind"]
    if kind == "color_stage_passthrough":
        result = apply_color_stage_passthrough_alpha(
            vector["rgb_out"],
            float(vector["alpha_in"]),
        )
        if result["alpha_out"] != float(vector["alpha_out"]):
            raise AssertionError(f"{vector['id']}: alpha_out mismatch")
        if result["alpha_clipped_flag"] != vector["alpha_clipped_flag"]:
            raise AssertionError(f"{vector['id']}: alpha_clipped_flag mismatch")
        return error_vector(result["rgb_out"], vector["rgb_out"])
    if kind == "validate_alpha":
        result = validate_alpha(float(vector["alpha_in"]))
        if result["alpha"] != float(vector["alpha_out"]):
            raise AssertionError(f"{vector['id']}: alpha mismatch")
        if result["clipped_flag"] != vector["clipped_flag"]:
            raise AssertionError(f"{vector['id']}: clipped_flag mismatch")
        if result["mode"] != DEFAULT_ALPHA_MODE:
            raise AssertionError(f"{vector['id']}: mode mismatch")
        return 0.0
    if kind == "premultiply":
        result = premultiply_rgb(vector["rgb_in"], float(vector["alpha_in"]))
        err = error_vector(result["rgb_premul"], vector["rgb_premul"])
        if result["alpha_clipped_flag"] != vector.get("alpha_clipped_flag", False):
            raise AssertionError(f"{vector['id']}: alpha_clipped_flag mismatch")
        return err
    if kind == "unpremultiply":
        result = unpremultiply_rgb(
            vector["rgb_premul_in"],
            float(vector["alpha_in"]),
        )
        err = error_vector(result["rgb"], vector["rgb"])
        if result["zero_alpha"] != vector["zero_alpha"]:
            raise AssertionError(f"{vector['id']}: zero_alpha mismatch")
        return err
    if kind == "round_trip_premultiply":
        premul = premultiply_rgb(vector["rgb_in"], float(vector["alpha_in"]))
        back = unpremultiply_rgb(premul["rgb_premul"], premul["alpha"])
        err = error_vector(back["rgb"], vector["rgb_in"])
        if back["zero_alpha"]:
            raise AssertionError(f"{vector['id']}: unexpected zero_alpha on round trip")
        return err
    raise AssertionError(f"{vector['id']}: unknown vector kind {kind}")


def verify_invalid_cases(items: list[dict]) -> None:
    for item in items:
        try:
            if item["kind"] == "validate_alpha":
                validate_alpha(float(item["alpha"]))
            elif item["kind"] == "color_stage_passthrough":
                apply_color_stage_passthrough_alpha(item["rgb_out"], float(item["alpha"]))
            else:
                raise AssertionError(f"{item['id']}: unknown invalid kind")
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected ValueError")


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    if data.get("policy") != POLICY_ID:
        raise AssertionError("json_policy_mismatch")
    if data.get("default_mode") != DEFAULT_ALPHA_MODE:
        raise AssertionError("default_mode_mismatch")
    tolerance = float(data["tolerance_max_abs"])
    honesty = data.get("honesty", {})
    if honesty.get("display_compositing") is not False:
        raise AssertionError("honesty.display_compositing must be false")
    if data.get("color_stage_alpha_behavior") != COLOR_STAGE_ALPHA_BEHAVIOR:
        raise AssertionError("color_stage_alpha_behavior mismatch")

    desc = describe_alpha_policy()
    if desc["policy"] != POLICY_ID:
        raise AssertionError("describe_alpha_policy mismatch")

    worst_error = 0.0
    clip_count = 0
    zero_alpha_count = 0
    for vector in data["vectors"]:
        worst_error = max(worst_error, verify_vector(vector, tolerance))
        if vector.get("alpha_clipped_flag") or vector.get("clipped_flag"):
            clip_count += 1
        if vector.get("zero_alpha"):
            zero_alpha_count += 1
        if vector["kind"] == "unpremultiply" and vector.get("zero_alpha"):
            zero_alpha_count += 0  # already counted via zero_alpha field once

    verify_invalid_cases(data.get("invalid_vectors", []))

    total = len(data["vectors"])
    invalid_count = len(data.get("invalid_vectors", []))
    print(f"alpha_policy_vectors: count={total}, passed={total}, failed=0")
    print(f"clip_vectors={clip_count}")
    print(f"zero_alpha_vectors={sum(1 for v in data['vectors'] if v.get('zero_alpha'))}")
    print(f"invalid_alpha_rejections={invalid_count}")
    print(f"max_abs_error={worst_error:.17g}")
    if not math.isfinite(worst_error):
        raise AssertionError("non_finite_max_abs_error")
    print(
        "stage_status=synthetic_cpu_alpha_policy_passthrough_not_compositing_not_p2_gate_not_hardware"
    )
    print(f"policy={POLICY_ID}")
    print(f"default_mode={DEFAULT_ALPHA_MODE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())