"""ITU-R BT.709-6 OETF and inverse (synthetic CPU reference; project-owned clip policy)."""

from __future__ import annotations

import math
from typing import Any

POLICY_ID = "bt709-oetf/v0.1"

# ITU-R BT.709-6 published OETF break and coefficients.
LINEAR_BREAK = 0.018
V_CUT = 4.5 * LINEAR_BREAK  # 0.081
ALPHA = 1.099
BETA = 0.099
GAMMA = 0.45
INV_GAMMA = 1.0 / GAMMA


def validate_bt709_rgb(rgb: list[float]) -> None:
    for value in rgb:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("invalid_bt709_signal")
        if value < 0.0:
            raise ValueError("invalid_bt709_signal")


def clip_signal_rgb(signal_rgb: list[float]) -> tuple[list[float], bool]:
    clipped = False
    out: list[float] = []
    for value in signal_rgb:
        if value > 1.0:
            clipped = True
            out.append(1.0)
        else:
            out.append(float(value))
    return out, clipped


def clip_scene_linear_rgb(scene_rgb: list[float]) -> tuple[list[float], bool]:
    clipped = False
    out: list[float] = []
    for value in scene_rgb:
        if value > 1.0:
            clipped = True
            out.append(1.0)
        else:
            out.append(float(value))
    return out, clipped


def scene_linear_to_bt709_signal(luminance: float) -> float:
    """Forward OETF: scene-linear L → nonlinear signal V (L >= LINEAR_BREAK uses power branch)."""
    if luminance < LINEAR_BREAK:
        return 4.5 * luminance
    return ALPHA * (luminance**GAMMA) - BETA


def bt709_signal_to_scene_linear(signal: float) -> float:
    """Inverse OETF: nonlinear signal V → scene-linear L (V >= V_CUT uses power branch)."""
    if signal < V_CUT:
        return signal / 4.5
    return ((signal + BETA) / ALPHA) ** INV_GAMMA


def encode_bt709_rgb(scene_linear_rgb: list[float]) -> list[float]:
    return [scene_linear_to_bt709_signal(value) for value in scene_linear_rgb]


def decode_bt709_rgb(signal_rgb: list[float]) -> list[float]:
    return [bt709_signal_to_scene_linear(value) for value in signal_rgb]


def encode_bt709_v01(scene_linear_rgb: list[float]) -> dict[str, Any]:
    validate_bt709_rgb(scene_linear_rgb)
    scene_used, clipped = clip_scene_linear_rgb(scene_linear_rgb)
    signal = encode_bt709_rgb(scene_used)
    return {
        "policy": POLICY_ID,
        "scene_linear_rgb": list(scene_linear_rgb),
        "scene_linear_rgb_used": scene_used,
        "bt709_signal_rgb": signal,
        "clipped_flag": clipped,
    }


def decode_bt709_v01(signal_rgb: list[float]) -> dict[str, Any]:
    validate_bt709_rgb(signal_rgb)
    signal_used, clipped = clip_signal_rgb(signal_rgb)
    linear = decode_bt709_rgb(signal_used)
    return {
        "policy": POLICY_ID,
        "bt709_signal_rgb": list(signal_rgb),
        "bt709_signal_rgb_used": signal_used,
        "scene_linear_rgb": linear,
        "clipped_flag": clipped,
    }


def apply_primary_matrix(matrix: list[list[float]], rgb: list[float]) -> list[float]:
    return [sum(matrix[row][col] * rgb[col] for col in range(3)) for row in range(3)]


def pipeline_bt709_to_working(
    signal_rgb: list[float],
    to_working_matrix: list[list[float]],
) -> dict[str, Any]:
    stage = decode_bt709_v01(signal_rgb)
    working_rgb = apply_primary_matrix(to_working_matrix, stage["scene_linear_rgb"])
    return {
        **stage,
        "working_rgb": working_rgb,
    }