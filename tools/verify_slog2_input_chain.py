#!/usr/bin/env python3
"""Verify S-Log2 → working-domain input chain reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from slog2_input_chain import POLICY_ID, run_slog2_input_chain_v01
from slog2_normalize import normalize_slog2_v01


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "slog2-input-chain-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_chain_vector(vector: dict, tolerance: float) -> float:
    result = run_slog2_input_chain_v01(
        vector["slog2_rgb"],
        primary_space=vector.get("primary_space", "S-Gamut3-D65"),
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    worst = 0.0
    for key in ("slog2_rgb_used", "scene_linear_rgb", "working_rgb"):
        err = error_vector(result[key], vector[key])
        worst = max(worst, err)
        if err > tolerance:
            raise AssertionError(
                f"{vector['id']}: {key} max_abs={err:.17g} limit={tolerance:.17g}"
            )
    if result["clipped_flag"] != vector["clipped_flag"]:
        raise AssertionError(f"{vector['id']}: clipped_flag mismatch")
    return worst


def verify_invalid_vectors(items: list[dict]) -> None:
    for item in items:
        try:
            normalize_slog2_v01(item["slog2_rgb"])
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected reject at slog2-normalize")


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
        "synthetic_cpu_slog2_input_chain_not_camera_hdmi_not_p2_gate"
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
        f"slog2_input_chain_vectors: count={total}, passed={total}, failed=0"
    )
    print(f"invalid_chain_input_rejections={len(invalid)}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_slog2_input_chain_not_camera_hdmi_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
