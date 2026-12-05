"""Project-owned alpha channel policy alongside RGB color stages (synthetic CPU).

RGB color math operates on RGB only; alpha is orthogonal pass-through unless a stage
explicitly documents otherwise. Helpers cover straight (default), premultiply, and
unpremultiply — not display compositing.
"""

from __future__ import annotations

import math
from typing import Any

POLICY_ID = "alpha-policy/v0.1"
DEFAULT_ALPHA_MODE = "straight"

COLOR_STAGE_ALPHA_BEHAVIOR = "orthogonal_passthrough_unless_stage_documents_otherwise"


def validate_alpha(alpha: float) -> dict[str, Any]:
    """Finite alpha in [0,1] after optional clip; reject NaN/Inf and negatives."""
    if not isinstance(alpha, (int, float)) or not math.isfinite(alpha):
        raise ValueError("invalid_alpha")
    if alpha < 0.0:
        raise ValueError("invalid_alpha")
    clipped = False
    value = float(alpha)
    if value > 1.0:
        value = 1.0
        clipped = True
    return {
        "alpha": value,
        "clipped_flag": clipped,
        "mode": DEFAULT_ALPHA_MODE,
    }


def apply_color_stage_passthrough_alpha(
    rgb_out: list[float], alpha_in: float
) -> dict[str, Any]:
    """After an RGB-only color stage, alpha is unchanged."""
    validated = validate_alpha(alpha_in)
    for channel in rgb_out:
        if not isinstance(channel, (int, float)) or not math.isfinite(channel):
            raise ValueError("invalid_rgb_out")
    return {
        "policy": POLICY_ID,
        "rgb_out": [float(channel) for channel in rgb_out],
        "alpha_in": validated["alpha"],
        "alpha_out": validated["alpha"],
        "alpha_clipped_flag": validated["clipped_flag"],
        "color_stage_alpha_behavior": COLOR_STAGE_ALPHA_BEHAVIOR,
    }


def premultiply_rgb(rgb: list[float], alpha: float) -> dict[str, Any]:
    """Straight RGB premultiplied: rgb' = rgb * alpha (componentwise)."""
    validated = validate_alpha(alpha)
    for channel in rgb:
        if not isinstance(channel, (int, float)) or not math.isfinite(channel):
            raise ValueError("invalid_rgb")
    a = validated["alpha"]
    rgb_premul = [float(channel) * a for channel in rgb]
    return {
        "policy": POLICY_ID,
        "mode": "premultiplied",
        "rgb_in": [float(channel) for channel in rgb],
        "alpha": a,
        "rgb_premul": rgb_premul,
        "alpha_clipped_flag": validated["clipped_flag"],
    }


def unpremultiply_rgb(rgb_premul: list[float], alpha: float) -> dict[str, Any]:
    """Unpremultiply; alpha==0 keeps rgb at 0 with zero_alpha flag."""
    validated = validate_alpha(alpha)
    for channel in rgb_premul:
        if not isinstance(channel, (int, float)) or not math.isfinite(channel):
            raise ValueError("invalid_rgb_premul")
    a = validated["alpha"]
    zero_alpha = a == 0.0
    if zero_alpha:
        rgb = [0.0, 0.0, 0.0]
    else:
        rgb = [float(channel) / a for channel in rgb_premul]
    return {
        "policy": POLICY_ID,
        "mode": "straight",
        "rgb_premul_in": [float(channel) for channel in rgb_premul],
        "alpha": a,
        "rgb": rgb,
        "zero_alpha": zero_alpha,
        "alpha_clipped_flag": validated["clipped_flag"],
    }


def describe_alpha_policy() -> dict[str, Any]:
    return {
        "policy": POLICY_ID,
        "default_mode": DEFAULT_ALPHA_MODE,
        "color_stages_rgb_only": True,
        "alpha_orthogonal_passthrough": True,
        "display_compositing": False,
        "method_b_profile_alpha": "out_of_scope_see_docs_08",
    }