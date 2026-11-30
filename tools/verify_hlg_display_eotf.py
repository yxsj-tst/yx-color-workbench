#!/usr/bin/env python3
"""Verify fixed HLG display EOTF vectors from BT.2100 Table 5."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "hlg-display-eotf-vectors.json"


def inverse_hlg_oetf(value: float, a: float, b: float, c: float) -> float:
    if not math.isfinite(value) or value < 0.0:
        raise ValueError("invalid_hlg_encoded_input")
    if value <= 0.5:
        return value * value / 3.0
    return (math.exp((value - c) / a) + b) / 12.0


def hlg_eotf(encoded_rgb: list[float], alpha: float, beta: float, gamma: float) -> tuple[list[float], float, list[float]]:
    a = 0.17883277
    b = 1.0 - 4.0 * a
    c = 0.5 - a * math.log(4.0 * a)
    scene = [inverse_hlg_oetf(max(0.0, (1.0 - beta) * value + beta), a, b, c) for value in encoded_rgb]
    scene_y = 0.2627 * scene[0] + 0.6780 * scene[1] + 0.0593 * scene[2]
    if scene_y == 0.0:
        display = [0.0, 0.0, 0.0]
    else:
        gain = alpha * math.pow(scene_y, gamma - 1.0)
        display = [gain * value for value in scene]
    return scene, scene_y, display


def maximum_error(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    alpha = data["display_reference"]["alpha_cd_m2"]
    beta = data["display_reference"]["black_lift_beta"]
    tolerance = data["tolerance_max_abs"]
    total = 0
    worst = 0.0

    for vector in data["vectors"]:
        if any(not math.isfinite(value) for value in vector["encoded_rgb"]):
            raise AssertionError(f"{vector['id']}: non_finite_input")
        if any(value < 0.0 for value in vector["encoded_rgb"]):
            raise AssertionError(f"{vector['id']}: negative_input_not_in_vector_domain")
        for profile in data["gamma_profiles"]:
            scene, scene_y, display = hlg_eotf(vector["encoded_rgb"], alpha, beta, profile["gamma"])
            gamma_key = "1_03" if profile["gamma"] == 1.03 else "0_994"
            expected_display = vector[f"expected_display_rgb_gamma_{gamma_key}_cd_m2"]
            errors = [
                maximum_error(scene, vector["expected_scene_rgb"]),
                abs(scene_y - vector["expected_scene_luma"]),
                maximum_error(display, expected_display),
            ]
            error = max(errors)
            if error > tolerance:
                raise AssertionError(
                    f"{vector['id']} gamma={profile['gamma']}: max_abs={error:.17g} limit={tolerance:.17g}"
                )
            if not all(math.isfinite(value) for value in display):
                raise AssertionError(f"{vector['id']}: non_finite_display_output")
            worst = max(worst, error)
            total += 1

    superwhite = next(v for v in data["vectors"] if v["id"] == "hlg_eotf.superwhite_105")
    if not all(value > 1.0 for value in superwhite["expected_scene_rgb"]):
        raise AssertionError("superwhite_was_clamped")

    print(f"hlg_display_eotf_vectors: count={len(data['vectors'])}, passed={len(data['vectors'])}, failed=0")
    print(f"gamma_profiles: count={len(data['gamma_profiles'])}, passed={len(data['gamma_profiles'])}, failed=0")
    print(f"max_abs_error={worst:.17g}")
    print("range_policy_check: superwhite_preserved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
