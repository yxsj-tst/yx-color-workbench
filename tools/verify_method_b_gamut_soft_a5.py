#!/usr/bin/env python3
"""Verify the project-owned Annex 5 soft-gamut comparison profile."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from verify_method_b_anchor_profile import (
    RGB2020_TO_XYZ,
    XYZ_TO_RGB709,
    hlg_display_eotf,
    matrix_vector,
    pipeline as hard_pipeline,
    tone_map,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "method-b-gamut-soft-a5-v0.json"

RGB709_TO_XYZ = (
    (0.41239079926595934, 0.35758433938387796, 0.1804807884018343),
    (0.21263900587151036, 0.7151686787677559, 0.07219231536073371),
    (0.01933081871559185, 0.11919477979462599, 0.9505321522496607),
)
D65_XYZ = (0.9504559270516716, 1.0, 1.0890577507598784)
CUBE_VERTICES = tuple((r, g, b) for r in (0.0, 1.0) for g in (0.0, 1.0) for b in (0.0, 1.0))
CUBE_EDGES = tuple(
    (first, second)
    for first_index, first in enumerate(CUBE_VERTICES)
    for second in CUBE_VERTICES[first_index + 1 :]
    if sum(a != b for a, b in zip(first, second)) == 1
)


def xyz_to_uv(xyz: list[float] | tuple[float, float, float]) -> tuple[float, float]:
    x_value, y_value, z_value = xyz
    denominator = x_value + 15.0 * y_value + 3.0 * z_value
    if denominator <= 0.0:
        raise ValueError("uv_undefined_for_nonpositive_denominator")
    return 4.0 * x_value / denominator, 9.0 * y_value / denominator


def uv_y_to_xyz(uv: tuple[float, float], luminance: float) -> list[float]:
    u_value, v_value = uv
    if luminance == 0.0:
        return [0.0, 0.0, 0.0]
    if v_value <= 0.0:
        raise ValueError("xyz_undefined_for_nonpositive_v_prime")
    x_value = 9.0 * luminance * u_value / (4.0 * v_value)
    z_value = luminance * (12.0 - 3.0 * u_value - 20.0 * v_value) / (4.0 * v_value)
    return [x_value, luminance, z_value]


def cross_2d(first: tuple[float, float], second: tuple[float, float]) -> float:
    return first[0] * second[1] - first[1] * second[0]


def effective_gamut_polygon(
    luminance: float,
    rgb_to_xyz: tuple[tuple[float, float, float], ...],
    epsilon: float,
) -> list[tuple[float, float]]:
    if not epsilon < luminance < 1.0 - epsilon:
        return []
    luma = rgb_to_xyz[1]
    points: list[tuple[float, float]] = []
    for first, second in CUBE_EDGES:
        first_y = sum(weight * value for weight, value in zip(luma, first))
        second_y = sum(weight * value for weight, value in zip(luma, second))
        edge_delta = second_y - first_y
        if abs(edge_delta) <= epsilon:
            continue
        position = (luminance - first_y) / edge_delta
        if position < -epsilon or position > 1.0 + epsilon:
            continue
        position = min(1.0, max(0.0, position))
        rgb = [a + position * (b - a) for a, b in zip(first, second)]
        uv = xyz_to_uv(matrix_vector(rgb_to_xyz, rgb))
        if not any(math.dist(uv, existing) <= epsilon for existing in points):
            points.append(uv)
    if len(points) < 3:
        raise ValueError(f"effective_gamut_degenerate:luminance={luminance:.17g}:vertices={len(points)}")
    white = xyz_to_uv(D65_XYZ)
    points.sort(key=lambda point: math.atan2(point[1] - white[1], point[0] - white[0]))
    return points


def ray_boundary_multiplier(
    white: tuple[float, float],
    colour: tuple[float, float],
    polygon: list[tuple[float, float]],
    epsilon: float,
) -> float:
    direction = (colour[0] - white[0], colour[1] - white[1])
    if math.hypot(*direction) <= epsilon:
        return math.inf
    candidates: list[float] = []
    for index, first in enumerate(polygon):
        second = polygon[(index + 1) % len(polygon)]
        edge = (second[0] - first[0], second[1] - first[1])
        denominator = cross_2d(direction, edge)
        if abs(denominator) <= epsilon:
            continue
        offset = (first[0] - white[0], first[1] - white[1])
        ray_position = cross_2d(offset, edge) / denominator
        edge_position = cross_2d(offset, direction) / denominator
        if ray_position >= -epsilon and -epsilon <= edge_position <= 1.0 + epsilon:
            candidates.append(max(0.0, ray_position))
    if not candidates:
        raise ValueError("ray_did_not_intersect_effective_gamut")
    return min(value for value in candidates if value > epsilon)


def soft_clip(value: float, alpha: float, beta: float) -> float:
    if value <= 1.0 - beta:
        return value
    if value > 1.0 + alpha:
        return 1.0
    discriminant = beta * beta + (alpha - beta) * (value + beta - 1.0)
    if discriminant < -1e-14:
        raise ValueError("negative_soft_clip_discriminant")
    root = math.sqrt(max(0.0, discriminant))
    bezier_parameter = (value + beta - 1.0) / (beta + root)
    return value - alpha * bezier_parameter * bezier_parameter


def soft_gamut_map(
    xyz_normalized: list[float], beta: float, epsilon: float
) -> tuple[list[float], dict[str, float | int | bool]]:
    luminance = xyz_normalized[1]
    if luminance <= epsilon:
        return [0.0, 0.0, 0.0], {"mapped": False, "r": 0.0, "alpha": 0.0, "f_r": 0.0}
    if luminance >= 1.0 - epsilon:
        return [1.0, 1.0, 1.0], {"mapped": False, "r": math.inf, "alpha": 0.0, "f_r": 1.0}

    white = xyz_to_uv(D65_XYZ)
    colour = xyz_to_uv(xyz_normalized)
    if math.dist(white, colour) <= epsilon:
        neutral = min(1.0, max(0.0, luminance))
        return [neutral, neutral, neutral], {"mapped": False, "r": 0.0, "alpha": 0.0, "f_r": 0.0}

    target_polygon = effective_gamut_polygon(luminance, RGB709_TO_XYZ, epsilon)
    source_polygon = effective_gamut_polygon(luminance, RGB2020_TO_XYZ, epsilon)
    target_multiplier = ray_boundary_multiplier(white, colour, target_polygon, epsilon)
    source_multiplier = ray_boundary_multiplier(white, colour, source_polygon, epsilon)
    alpha = source_multiplier / target_multiplier - 1.0
    if alpha < -1e-10:
        raise ValueError(f"source_boundary_inside_target:alpha={alpha:.17g}")
    alpha = max(0.0, alpha)
    radial_position = 1.0 / target_multiplier
    mapped_position = soft_clip(radial_position, alpha, beta)
    output_scale = target_multiplier * mapped_position
    output_uv = (
        white[0] + output_scale * (colour[0] - white[0]),
        white[1] + output_scale * (colour[1] - white[1]),
    )
    output_xyz = uv_y_to_xyz(output_uv, luminance)
    output_rgb = matrix_vector(XYZ_TO_RGB709, output_xyz)
    output_rgb = [0.0 if abs(value) <= epsilon else 1.0 if abs(value - 1.0) <= epsilon else value for value in output_rgb]
    if any(value < -1e-10 or value > 1.0 + 1e-10 for value in output_rgb):
        raise ValueError(f"soft_gamut_output_out_of_range:{output_rgb}")
    output_rgb = [min(1.0, max(0.0, value)) for value in output_rgb]
    return output_rgb, {
        "mapped": mapped_position + epsilon < radial_position,
        "r": radial_position,
        "alpha": alpha,
        "f_r": mapped_position,
        "target_vertices": len(target_polygon),
        "source_vertices": len(source_polygon),
    }


def pipeline(hlg_rgb: list[float], data: dict) -> dict:
    display_rgb = hlg_display_eotf(hlg_rgb, data["hlg_display"]["peak_cd_m2"], data["hlg_display"]["gamma"])
    xyz = matrix_vector(RGB2020_TO_XYZ, display_rgb)
    input_y = xyz[1]
    output_y = tone_map(input_y, data["tone_curve"])
    mapped_xyz_cd = [0.0, 0.0, 0.0] if input_y == 0.0 else [value * output_y / input_y for value in xyz]
    mapped_xyz_normalized = [value / data["sdr_display"]["peak_cd_m2"] for value in mapped_xyz_cd]
    mapped_rgb, trace = soft_gamut_map(
        mapped_xyz_normalized,
        data["gamut_map"]["beta"],
        data["gamut_map"]["numeric_boundary_epsilon"],
    )
    return {
        "mapped_luma_cd_m2": output_y,
        "mapped_bt709_linear": mapped_rgb,
        "sdr_signal": [math.pow(value, 1.0 / 2.4) for value in mapped_rgb],
        **trace,
    }


def max_error(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - b) for a, b in zip(actual, expected))


def verify_soft_clip(beta: float, tolerance: float) -> None:
    for alpha in (0.05, 0.2, 0.7, 1.5):
        if abs(soft_clip(1.0 - beta, alpha, beta) - (1.0 - beta)) > tolerance:
            raise AssertionError(f"soft_clip_identity_join_value:alpha={alpha}")
        if abs(soft_clip(1.0 + alpha, alpha, beta) - 1.0) > tolerance:
            raise AssertionError(f"soft_clip_source_boundary_value:alpha={alpha}")
        delta = 1e-6
        identity_slope = (
            soft_clip(1.0 - beta + delta, alpha, beta) - soft_clip(1.0 - beta, alpha, beta)
        ) / delta
        plateau_slope = (
            soft_clip(1.0 + alpha, alpha, beta) - soft_clip(1.0 + alpha - delta, alpha, beta)
        ) / delta
        if abs(identity_slope - 1.0) > 1e-4:
            raise AssertionError(f"soft_clip_identity_join_slope:alpha={alpha}:slope={identity_slope}")
        if abs(plateau_slope) > 1e-4:
            raise AssertionError(f"soft_clip_plateau_join_slope:alpha={alpha}:slope={plateau_slope}")


def verify_effective_gamut_geometry(epsilon: float) -> None:
    expected_counts = {
        "BT.709": (RGB709_TO_XYZ, {0.05: 3, 0.15: 4, 0.25: 5, 0.50: 4, 0.75: 5, 0.95: 3}),
        "BT.2020": (RGB2020_TO_XYZ, {0.05: 3, 0.15: 4, 0.25: 4, 0.50: 4, 0.75: 4, 0.95: 3}),
    }
    white = xyz_to_uv(D65_XYZ)
    for name, (matrix, samples) in expected_counts.items():
        for luminance, expected_count in samples.items():
            polygon = effective_gamut_polygon(luminance, matrix, epsilon)
            if len(polygon) != expected_count:
                raise AssertionError(
                    f"effective_gamut_vertex_count:{name}:Y={luminance}:"
                    f"actual={len(polygon)}:expected={expected_count}"
                )
            for vertex in polygon:
                boundary = ray_boundary_multiplier(white, vertex, polygon, epsilon)
                if abs(boundary - 1.0) > 1e-9:
                    raise AssertionError(
                        f"effective_gamut_vertex_not_on_boundary:{name}:Y={luminance}:t={boundary}"
                    )


def verify_randomized_domain(data: dict, sample_count: int) -> None:
    generator = random.Random(2407)
    peak = data["sdr_display"]["peak_cd_m2"]
    for index in range(sample_count):
        hlg_rgb = [generator.uniform(0.0, 1.1) for _ in range(3)]
        result = pipeline(hlg_rgb, data)
        if not all(math.isfinite(value) and 0.0 <= value <= 1.0 for value in result["mapped_bt709_linear"]):
            raise AssertionError(f"randomized_output_invalid:index={index}")
        output_luma = sum(
            weight * value for weight, value in zip(RGB709_TO_XYZ[1], result["mapped_bt709_linear"])
        )
        if abs(output_luma * peak - result["mapped_luma_cd_m2"]) > 1e-8:
            raise AssertionError(f"randomized_luminance_not_preserved:index={index}")


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = data["tolerance_max_abs"]
    verify_soft_clip(data["gamut_map"]["beta"], tolerance)
    verify_effective_gamut_geometry(data["gamut_map"]["numeric_boundary_epsilon"])
    verify_randomized_domain(data, 2000)
    worst_error = 0.0
    mapped_count = 0
    identity_count = 0
    for vector in data["vectors"]:
        result = pipeline(vector["hlg_rgb"], data)
        hard_result = hard_pipeline(vector["hlg_rgb"], data)
        hard_soft_delta = max_error(result["mapped_bt709_linear"], hard_result["mapped_bt709_linear"])
        errors = [
            abs(result["mapped_luma_cd_m2"] - vector["mapped_luma_cd_m2"]),
            max_error(result["mapped_bt709_linear"], vector["mapped_bt709_linear"]),
            max_error(result["sdr_signal"], vector["sdr_signal"]),
            abs(result["r"] - vector["r"]) if vector["r"] is not None else 0.0,
            abs(result["alpha"] - vector["alpha"]),
            abs(result["f_r"] - vector["f_r"]),
            max_error(hard_result["mapped_bt709_linear"], vector["hard_bt709_linear"]),
            abs(hard_soft_delta - vector["hard_soft_delta_max_abs"]),
        ]
        vector_error = max(errors)
        if vector_error > tolerance:
            raise AssertionError(f"{vector['id']}:max_abs={vector_error:.17g}:limit={tolerance:.17g}")
        if any(value < 0.0 or value > 1.0 for value in result["mapped_bt709_linear"]):
            raise AssertionError(f"{vector['id']}:output_out_of_range")
        output_luma = sum(weight * value for weight, value in zip(RGB709_TO_XYZ[1], result["mapped_bt709_linear"]))
        if abs(output_luma * data["sdr_display"]["peak_cd_m2"] - result["mapped_luma_cd_m2"]) > 1e-8:
            raise AssertionError(f"{vector['id']}:luminance_not_preserved")
        if abs(hard_result["mapped_luma_cd_m2"] - result["mapped_luma_cd_m2"]) > tolerance:
            raise AssertionError(f"{vector['id']}:tone_curve_changed_between_gamut_candidates")
        if result["mapped"]:
            mapped_count += 1
        else:
            identity_count += 1
        worst_error = max(worst_error, vector_error)

    print(f"method_b_soft_a5_vectors: count={len(data['vectors'])}, passed={len(data['vectors'])}, failed=0")
    print("soft_clip_checks: alpha_profiles=4, joins=2, values_and_first_derivatives=passed")
    print("effective_gamut_checks: standards=2, luminance_planes=12, polygon_vertices_and_rays=passed")
    print("randomized_domain_checks: seed=2407, samples=2000, finite_range_and_luminance=passed")
    print(f"mapping_paths: compressed={mapped_count}, identity_or_neutral={identity_count}")
    print(f"max_abs_error={worst_error:.17g}")
    print("profile_status=project_owned_annex5_comparison_not_normative_method_b")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
