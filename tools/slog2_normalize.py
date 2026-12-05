"""S-Log2 code to scene-linear reflection (Sony published curve, project-owned stage)."""

from __future__ import annotations

import math
from typing import Any

POLICY_ID = "slog2-normalize/v0.1"

# Sony S-Log2 Technical Paper V1.0 (Jun/6/2012) — published IRE-base constants.
LOG_SLOPE = 0.432699
LOG_NUM = 155.0
LOG_DEN = 219.0
LOG_OFFSET = 0.037584
LOG_IRE_OFFSET = 0.616596
LOG_IRE_ADD = 0.03
LINEAR_SLOPE = 3.53881278538813
LINEAR_IRE_OFFSET = 0.030001222851889303
REFLECTION_SCALE = 0.9
BLACK_CV = 64.0
WHITE_CV_WITHOUT_BLACK = 876.0
CODE_SCALE = 1023.0
CUT_NORMALIZED_CODE = (LINEAR_IRE_OFFSET * WHITE_CV_WITHOUT_BLACK + BLACK_CV) / CODE_SCALE


def _slog2_ire_from_normalized_code(code: float) -> float:
    cv = code * CODE_SCALE
    return (cv - BLACK_CV) / WHITE_CV_WITHOUT_BLACK


def _normalized_code_from_slog2_ire(ire: float) -> float:
    cv = ire * WHITE_CV_WITHOUT_BLACK + BLACK_CV
    return cv / CODE_SCALE


def validate_slog2_rgb(slog2_rgb: list[float]) -> None:
    for value in slog2_rgb:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("invalid_slog2_signal")
        if value < 0.0:
            raise ValueError("invalid_slog2_signal")


def clip_slog2_rgb(slog2_rgb: list[float]) -> tuple[list[float], bool]:
    clipped = False
    out: list[float] = []
    for value in slog2_rgb:
        if value > 1.0:
            clipped = True
            out.append(1.0)
        else:
            out.append(float(value))
    return out, clipped


def slog2_to_scene_linear(code: float) -> float:
    """Decode normalized full-range S-Log2 code (0–1, 10-bit/1023) to scene-linear reflection."""
    ire_slog2 = _slog2_ire_from_normalized_code(code)
    if ire_slog2 >= LINEAR_IRE_OFFSET:
        ire_scene = (
            LOG_DEN
            * (10.0 ** ((ire_slog2 - LOG_IRE_OFFSET - LOG_IRE_ADD) / LOG_SLOPE) - LOG_OFFSET)
            / LOG_NUM
        )
    else:
        ire_scene = (ire_slog2 - LINEAR_IRE_OFFSET) / LINEAR_SLOPE
    return ire_scene * REFLECTION_SCALE


def scene_linear_to_slog2(reflection: float) -> float:
    """Encode scene-linear reflection to normalized full-range S-Log2 code."""
    ire_scene = reflection / REFLECTION_SCALE
    if ire_scene >= 0.0:
        ire_slog2 = (
            LOG_SLOPE * math.log10(LOG_NUM * ire_scene / LOG_DEN + LOG_OFFSET) + LOG_IRE_OFFSET
        ) + LOG_IRE_ADD
    else:
        ire_slog2 = ire_scene * LINEAR_SLOPE + LINEAR_IRE_OFFSET
    return _normalized_code_from_slog2_ire(ire_slog2)


def decode_slog2_rgb(slog2_rgb: list[float]) -> list[float]:
    return [slog2_to_scene_linear(value) for value in slog2_rgb]


def normalize_slog2_v01(slog2_rgb: list[float]) -> dict[str, Any]:
    """S-Log2 RGB → scene-linear reflection RGB in the encoding gamut (per-channel curve)."""
    validate_slog2_rgb(slog2_rgb)
    codes, clipped = clip_slog2_rgb(slog2_rgb)
    linear = decode_slog2_rgb(codes)
    return {
        "policy": POLICY_ID,
        "slog2_rgb": list(slog2_rgb),
        "slog2_rgb_used": codes,
        "scene_linear_rgb": linear,
        "clipped_flag": clipped,
    }


def apply_primary_matrix(matrix: list[list[float]], rgb: list[float]) -> list[float]:
    return [sum(matrix[row][col] * rgb[col] for col in range(3)) for row in range(3)]


def pipeline_slog2_to_working(
    slog2_rgb: list[float],
    to_working_matrix: list[list[float]],
) -> dict[str, Any]:
    stage = normalize_slog2_v01(slog2_rgb)
    working_rgb = apply_primary_matrix(to_working_matrix, stage["scene_linear_rgb"])
    return {
        **stage,
        "working_rgb": working_rgb,
    }