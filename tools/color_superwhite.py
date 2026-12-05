"""Project-owned colored HLG super-white policy after Method B tone mapping."""

from __future__ import annotations

import math
from typing import Any

from verify_method_b_anchor_profile import (
    RGB2020_TO_XYZ,
    XYZ_TO_RGB709,
    LUMA709,
    hlg_display_eotf,
    matrix_vector,
    neutral_axis_gamut_map,
    snap_boundary,
    tone_map,
)

POLICY_ID = "color-superwhite/v0"
NEUTRAL_HLG_EPSILON = 1e-9


def validate_hlg_rgb(hlg_rgb: list[float]) -> None:
    for value in hlg_rgb:
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("invalid_hlg_signal")


def is_neutral_hlg(hlg_rgb: list[float]) -> bool:
    return max(hlg_rgb) - min(hlg_rgb) <= NEUTRAL_HLG_EPSILON


def has_superwhite_channel(hlg_rgb: list[float]) -> bool:
    return any(value > 1.0 for value in hlg_rgb)


def is_colored_superwhite(hlg_rgb: list[float]) -> bool:
    return has_superwhite_channel(hlg_rgb) and not is_neutral_hlg(hlg_rgb)


def mapped_y_linear(mapped_luma_cd_m2: float, sdr_peak_cd_m2: float) -> float:
    return mapped_luma_cd_m2 / sdr_peak_cd_m2


def gamut_map_at_mapped_y(
    raw_bt709_linear: list[float],
    mapped_luma_cd_m2: float,
    sdr_peak_cd_m2: float,
    epsilon: float,
) -> tuple[list[float], float, bool]:
    """Desaturate toward neutral at tone-mapped Y until inside the BT.709 cube."""
    y_linear = mapped_y_linear(mapped_luma_cd_m2, sdr_peak_cd_m2)
    if y_linear >= 1.0 - epsilon:
        return [1.0, 1.0, 1.0], 0.0, True
    if all(0.0 <= value <= 1.0 for value in raw_bt709_linear):
        return [snap_boundary(value, epsilon) for value in raw_bt709_linear], 1.0, False

    neutral = y_linear
    scale = 1.0
    for value in raw_bt709_linear:
        delta = value - neutral
        if delta > 0.0:
            scale = min(scale, (1.0 - neutral) / delta)
        elif delta < 0.0:
            scale = min(scale, -neutral / delta)
    mapped = [
        snap_boundary(neutral + scale * (value - neutral), epsilon)
        for value in raw_bt709_linear
    ]
    chroma_reduced = scale < 1.0 - epsilon
    return mapped, scale, chroma_reduced


def pipeline_color_superwhite_v0(hlg_rgb: list[float], profile: dict[str, Any]) -> dict[str, Any]:
    validate_hlg_rgb(hlg_rgb)
    display_rgb = hlg_display_eotf(
        hlg_rgb, profile["hlg_display"]["peak_cd_m2"], profile["hlg_display"]["gamma"]
    )
    xyz = matrix_vector(RGB2020_TO_XYZ, display_rgb)
    input_y = xyz[1]
    output_y = tone_map(input_y, profile["tone_curve"])
    mapped_xyz = (
        [0.0, 0.0, 0.0]
        if input_y == 0.0
        else [value * output_y / input_y for value in xyz]
    )
    raw_709 = [
        value / profile["sdr_display"]["peak_cd_m2"]
        for value in matrix_vector(XYZ_TO_RGB709, mapped_xyz)
    ]
    epsilon = profile["gamut_map"]["numeric_boundary_epsilon"]
    sdr_peak = profile["sdr_display"]["peak_cd_m2"]

    if is_colored_superwhite(hlg_rgb):
        mapped_709, gamut_scale, chroma_reduced = gamut_map_at_mapped_y(
            raw_709, output_y, sdr_peak, epsilon
        )
        policy_path = "colored_superwhite_mapped_y_desaturation"
    else:
        mapped_709, gamut_scale = neutral_axis_gamut_map(raw_709, epsilon)
        chroma_reduced = gamut_scale < 1.0 - epsilon
        policy_path = "neutral_or_in_range_gamut_hard_v0"

    signal = [math.pow(value, 1.0 / 2.4) for value in mapped_709]
    return {
        "policy": POLICY_ID,
        "policy_path": policy_path,
        "chroma_reduced": chroma_reduced,
        "hlg_rgb": list(hlg_rgb),
        "display_rgb_cd_m2": display_rgb,
        "display_luma_cd_m2": input_y,
        "mapped_luma_cd_m2": output_y,
        "mapped_y_linear": mapped_y_linear(output_y, sdr_peak),
        "raw_bt709_linear": raw_709,
        "gamut_scale": gamut_scale,
        "mapped_bt709_linear": mapped_709,
        "sdr_signal": signal,
    }