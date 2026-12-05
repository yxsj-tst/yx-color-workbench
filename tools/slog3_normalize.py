"""S-Log3 code to scene-linear reflection (Sony published curve, project-owned stage)."""

from __future__ import annotations

import math
from typing import Any

POLICY_ID = "slog3-normalize/v0.1"

# Sony Technical Summary appendix (S-Gamut3 / S-Log3 V1.0) — published constants.
CUT_LINEAR_REFLECTION = 0.01125000
CUT_NORMALIZED_CODE = 171.2102946929 / 1023.0
LOG_OFFSET = 0.01
REFLECTION_18 = 0.18
LOG_DENOM = REFLECTION_18 + LOG_OFFSET
LOG_SLOPE = 261.5
LOG_CODE_OFFSET = 420.0
LINEAR_CODE_OFFSET = 95.0
LINEAR_CODE_SLOPE = (171.2102946929 - LINEAR_CODE_OFFSET) / CUT_LINEAR_REFLECTION
CODE_SCALE = 1023.0


def validate_slog3_rgb(slog3_rgb: list[float]) -> None:
    for value in slog3_rgb:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("invalid_slog3_signal")
        if value < 0.0:
            raise ValueError("invalid_slog3_signal")


def clip_slog3_rgb(slog3_rgb: list[float]) -> tuple[list[float], bool]:
    clipped = False
    out: list[float] = []
    for value in slog3_rgb:
        if value > 1.0:
            clipped = True
            out.append(1.0)
        else:
            out.append(float(value))
    return out, clipped


def slog3_to_scene_linear(code: float) -> float:
    """Decode one normalized full-range S-Log3 code (0–1) to scene-linear reflection."""
    if code >= CUT_NORMALIZED_CODE:
        exponent = (code * CODE_SCALE - LOG_CODE_OFFSET) / LOG_SLOPE
        return (10.0**exponent) * LOG_DENOM - LOG_OFFSET
    return (code * CODE_SCALE - LINEAR_CODE_OFFSET) * CUT_LINEAR_REFLECTION / (171.2102946929 - LINEAR_CODE_OFFSET)


def scene_linear_to_slog3(reflection: float) -> float:
    """Encode scene-linear reflection to normalized full-range S-Log3 code."""
    if reflection >= CUT_LINEAR_REFLECTION:
        return (
            LOG_CODE_OFFSET + math.log10((reflection + LOG_OFFSET) / LOG_DENOM) * LOG_SLOPE
        ) / CODE_SCALE
    return (reflection * LINEAR_CODE_SLOPE + LINEAR_CODE_OFFSET) / CODE_SCALE


def decode_slog3_rgb(slog3_rgb: list[float]) -> list[float]:
    return [slog3_to_scene_linear(value) for value in slog3_rgb]


def normalize_slog3_v01(slog3_rgb: list[float]) -> dict[str, Any]:
    """S-Log3 RGB → scene-linear reflection RGB in the encoding gamut (per-channel curve)."""
    validate_slog3_rgb(slog3_rgb)
    codes, clipped = clip_slog3_rgb(slog3_rgb)
    linear = decode_slog3_rgb(codes)
    return {
        "policy": POLICY_ID,
        "slog3_rgb": list(slog3_rgb),
        "slog3_rgb_used": codes,
        "scene_linear_rgb": linear,
        "clipped_flag": clipped,
    }


def apply_primary_matrix(matrix: list[list[float]], rgb: list[float]) -> list[float]:
    return [sum(matrix[row][col] * rgb[col] for col in range(3)) for row in range(3)]


def pipeline_slog3_to_working(
    slog3_rgb: list[float],
    to_working_matrix: list[list[float]],
) -> dict[str, Any]:
    stage = normalize_slog3_v01(slog3_rgb)
    working_rgb = apply_primary_matrix(to_working_matrix, stage["scene_linear_rgb"])
    return {
        **stage,
        "working_rgb": working_rgb,
    }