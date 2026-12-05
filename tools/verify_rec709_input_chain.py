#!/usr/bin/env python3
"""Verify Rec.709 SDR integer RGB input chain reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from rec709_input_chain import POLICY_ID, run_rec709_input_chain_v01
from range_expand import expand_range_v01


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "rec709-input-chain-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_chain_vector(vector: dict, tolerance: float) -> float:
    result = run_rec709_input_chain_v01(
        vector["rgb_codes"],
        int(vector["bit_depth"]),
        vector["range"],
        primary_space=vector.get("primary_space", "BT.709-D65"),
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    worst = 0.0
    for key in (
        "normalized_rgb",
        "bt709_signal_rgb",
        "bt709_signal_rgb_used",
        "scene_linear_rgb",
        "working_rgb",
    ):
        err = error_vector(result[key], vector[key])
        worst = max(worst, err)
        if err > tolerance:
            raise AssertionError(
                f"{vector['id']}: {key} max_abs={err:.17g} limit={tolerance:.17g}"
            )
    for flag_key in ("below_nominal_black", "above_nominal_white", "clipped_flag"):
        if result[flag_key] != vector[flag_key]:
            raise AssertionError(f"{vector['id']}: {flag_key} mismatch")
    return worst


def verify_invalid_vectors(items: list[dict]) -> None:
    for item in items:
        try:
            expand_range_v01(
                item["rgb_codes"],
                item["bit_depth"],
                item["range"],
            )
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected reject at range-expand")


def verify_honesty(profile: dict) -> None:
    honesty = profile.get("honesty", {})
    if honesty.get("p2_gate") is not False:
        raise AssertionError("honesty.p2_gate must be false")
    if honesty.get("hardware_chain") is not False:
        raise AssertionError("honesty.hardware_chain must be false")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    verify_honesty(profile)
    if profile.get("status") != (
        "synthetic_cpu_rec709_input_chain_not_camera_hdmi_not_p2_gate"
    ):
        raise AssertionError("profile status mismatch")

    tolerance = float(profile["tolerance_max_abs"])
    worst_error = 0.0
    for vector in profile["vectors"]:
        worst_error = max(worst_error, verify_chain_vector(vector, tolerance))

    invalid = profile.get("invalid_vectors", [])
    verify_invalid_vectors(invalid)

    total = len(profile["vectors"])
    print(
        f"rec709_input_chain_vectors: count={total}, passed={total}, failed=0"
    )
    print(f"invalid_chain_input_rejections={len(invalid)}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_rec709_input_chain_not_camera_hdmi_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())