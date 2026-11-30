#!/usr/bin/env python3
"""Verify the project-owned Method B anchor proxy profile v0.1."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "method-b-anchor-profile-v0.1.json"

RGB2020_TO_XYZ = (
    (0.6369580483012914, 0.14461690358620838, 0.1688809751641721),
    (0.2627002120112671, 0.6779980715188708, 0.0593017164698620),
    (0.0, 0.028072693049087428, 1.060985057710791),
)
XYZ_TO_RGB709 = (
    (3.2409699419045226, -1.537383177570094, -0.4986107602930034),
    (-0.9692436362808796, 1.8759675015077202, 0.04155505740717559),
    (0.05563007969699366, -0.20397695888897652, 1.0569715142428786),
)
LUMA709 = (0.2126, 0.7152, 0.0722)


def matrix_vector(matrix, vector):
    return [sum(row[index] * vector[index] for index in range(3)) for row in matrix]


def hlg_inverse_oetf(value: float) -> float:
    if not math.isfinite(value) or value < 0.0:
        raise ValueError("invalid_hlg_signal")
    a = 0.17883277
    b = 1.0 - 4.0 * a
    c = 0.5 - a * math.log(4.0 * a)
    if value <= 0.5:
        return value * value / 3.0
    return (math.exp((value - c) / a) + b) / 12.0


def hlg_display_eotf(rgb: list[float], peak: float, gamma: float) -> list[float]:
    scene = [hlg_inverse_oetf(value) for value in rgb]
    luminance = 0.2627 * scene[0] + 0.6780 * scene[1] + 0.0593 * scene[2]
    if luminance == 0.0:
        return [0.0, 0.0, 0.0]
    gain = peak * math.pow(luminance, gamma - 1.0)
    return [gain * value for value in scene]


def hermite(value, x0, x1, y0, y1, slope0, slope1):
    width = x1 - x0
    t = (value - x0) / width
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * y0
        + (t3 - 2.0 * t2 + t) * width * slope0
        + (-2.0 * t3 + 3.0 * t2) * y1
        + (t3 - t2) * width * slope1
    )


def tone_map(value: float, curve: dict) -> float:
    knee_x, knee_y = curve["knee"]
    reference_x, reference_y = curve["reference_white"]
    peak_x, peak_y = curve["nominal_peak"]
    slopes = curve["slopes"]
    if value <= knee_x:
        return max(0.0, value)
    if value <= reference_x:
        return hermite(value, knee_x, reference_x, knee_y, reference_y, slopes["knee"], slopes["reference_white"])
    if value <= peak_x:
        return hermite(value, reference_x, peak_x, reference_y, peak_y, slopes["reference_white"], slopes["nominal_peak"])
    return peak_y


def snap_boundary(value: float, epsilon: float) -> float:
    if abs(value) <= epsilon:
        return 0.0
    if abs(value - 1.0) <= epsilon:
        return 1.0
    return value


def neutral_axis_gamut_map(rgb: list[float], epsilon: float) -> tuple[list[float], float]:
    rgb = [snap_boundary(value, epsilon) for value in rgb]
    if all(0.0 <= value <= 1.0 for value in rgb):
        return rgb, 1.0
    neutral = sum(weight * value for weight, value in zip(LUMA709, rgb))
    if not 0.0 <= neutral <= 1.0:
        raise ValueError("tone_mapped_luminance_outside_target_volume")
    scale = 1.0
    for value in rgb:
        delta = value - neutral
        if delta > 0.0:
            scale = min(scale, (1.0 - neutral) / delta)
        elif delta < 0.0:
            scale = min(scale, -neutral / delta)
    mapped = [snap_boundary(neutral + scale * (value - neutral), epsilon) for value in rgb]
    return mapped, scale


def pipeline(hlg_rgb: list[float], data: dict) -> dict:
    display_rgb = hlg_display_eotf(hlg_rgb, data["hlg_display"]["peak_cd_m2"], data["hlg_display"]["gamma"])
    xyz = matrix_vector(RGB2020_TO_XYZ, display_rgb)
    input_y = xyz[1]
    output_y = tone_map(input_y, data["tone_curve"])
    mapped_xyz = [0.0, 0.0, 0.0] if input_y == 0.0 else [value * output_y / input_y for value in xyz]
    raw_709 = [value / data["sdr_display"]["peak_cd_m2"] for value in matrix_vector(XYZ_TO_RGB709, mapped_xyz)]
    mapped_709, gamut_scale = neutral_axis_gamut_map(raw_709, data["gamut_map"]["numeric_boundary_epsilon"])
    signal = [math.pow(value, 1.0 / 2.4) for value in mapped_709]
    return {
        "display_rgb_cd_m2": display_rgb,
        "display_luma_cd_m2": input_y,
        "mapped_luma_cd_m2": output_y,
        "raw_bt709_linear": raw_709,
        "gamut_scale": gamut_scale,
        "mapped_bt709_linear": mapped_709,
        "sdr_signal": signal,
    }


def error_scalar(actual: float, expected: float) -> float:
    return abs(actual - expected)


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_curve(curve: dict, tolerance: float) -> None:
    for key in ("knee", "reference_white", "nominal_peak"):
        x_value, expected = curve[key]
        if abs(tone_map(x_value, curve) - expected) > tolerance:
            raise AssertionError(f"tone_anchor_failed:{key}")
    peak_x = curve["nominal_peak"][0]
    previous = tone_map(0.0, curve)
    for index in range(1, 10001):
        current = tone_map(peak_x * index / 10000.0, curve)
        if current + tolerance < previous:
            raise AssertionError(f"tone_not_monotonic:index={index}")
        previous = current
    epsilon = 1e-5
    for key in ("knee", "reference_white"):
        x_value = curve[key][0]
        left = (tone_map(x_value, curve) - tone_map(x_value - epsilon, curve)) / epsilon
        right = (tone_map(x_value + epsilon, curve) - tone_map(x_value, curve)) / epsilon
        if abs(left - right) > 1e-5:
            raise AssertionError(f"tone_first_derivative_discontinuous:{key}:{left}:{right}")


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = data["tolerance_max_abs"]
    verify_curve(data["tone_curve"], tolerance)
    worst_error = 0.0
    gamut_vectors = 0

    for vector in data["vectors"]:
        result = pipeline(vector["hlg_rgb"], data)
        errors = [
            error_vector(result["display_rgb_cd_m2"], vector["display_rgb_cd_m2"]),
            error_scalar(result["display_luma_cd_m2"], vector["display_luma_cd_m2"]),
            error_scalar(result["mapped_luma_cd_m2"], vector["mapped_luma_cd_m2"]),
            error_vector(result["raw_bt709_linear"], vector["raw_bt709_linear"]),
            error_scalar(result["gamut_scale"], vector["gamut_scale"]),
            error_vector(result["mapped_bt709_linear"], vector["mapped_bt709_linear"]),
            error_vector(result["sdr_signal"], vector["sdr_signal"]),
        ]
        vector_error = max(errors)
        if vector_error > tolerance:
            raise AssertionError(f"{vector['id']}: max_abs={vector_error:.17g} limit={tolerance:.17g}")
        if not all(0.0 <= value <= 1.0 for value in result["mapped_bt709_linear"]):
            raise AssertionError(f"{vector['id']}: gamut_output_out_of_range")
        input_luma = sum(weight * value for weight, value in zip(LUMA709, result["raw_bt709_linear"]))
        output_luma = sum(weight * value for weight, value in zip(LUMA709, result["mapped_bt709_linear"]))
        if abs(input_luma - output_luma) > tolerance:
            raise AssertionError(f"{vector['id']}: gamut_map_changed_luminance")
        if result["gamut_scale"] < 1.0:
            gamut_vectors += 1
            if not any(value == 0.0 or value == 1.0 for value in result["mapped_bt709_linear"]):
                raise AssertionError(f"{vector['id']}: compressed_colour_did_not_reach_boundary")
        worst_error = max(worst_error, vector_error)

    print(f"method_b_anchor_vectors: count={len(data['vectors'])}, passed={len(data['vectors'])}, failed=0")
    print("tone_curve_checks: anchors=3, monotonic_samples=10001, c1_joins=2")
    print(f"gamut_mapped_vectors={gamut_vectors}")
    print(f"max_abs_error={worst_error:.17g}")
    print("profile_status=project_owned_comparison_baseline_not_normative_ITU_method")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
