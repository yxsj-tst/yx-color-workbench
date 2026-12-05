"""Delivery alpha premultiply policy (orchestrates alpha-policy helpers only).

Documents project convention for RGBA buffers destined for delivery-side surfaces:
default straight alpha; optional explicit premultiply via alpha-policy helpers.
Does not pack alpha into limited RGB/Y′CbCr codes and does not perform display over.
"""

from __future__ import annotations

from typing import Any

from alpha_policy import (
    POLICY_ID as ALPHA_POLICY,
    apply_color_stage_passthrough_alpha,
    premultiply_rgb,
    unpremultiply_rgb,
    validate_alpha,
)

POLICY_ID = "delivery-premultiply/v0.1"
DEFAULT_DELIVERY_MODE = "straight"
ALLOWED_MODES = ("straight", "premultiplied")


def prepare_delivery_rgba_v01(
    rgb: list[float],
    alpha: float,
    *,
    mode: str = DEFAULT_DELIVERY_MODE,
) -> dict[str, Any]:
    """Prepare RGBA for delivery using only alpha-policy helpers.

    - straight: validate alpha; RGB unchanged (color-stage passthrough semantics).
    - premultiplied: rgb' = rgb * alpha via premultiply_rgb.
    Limited RGB/Y′CbCr pack stages remain RGB-only; alpha is not encoded into those codes.
    """
    if mode not in ALLOWED_MODES:
        raise ValueError("invalid_delivery_alpha_mode")
    if mode == "straight":
        passthrough = apply_color_stage_passthrough_alpha(rgb, alpha)
        return {
            "policy": POLICY_ID,
            "mode": "straight",
            "rgb": passthrough["rgb_out"],
            "alpha": passthrough["alpha_out"],
            "alpha_clipped_flag": passthrough["alpha_clipped_flag"],
            "substage_policies": {"alpha_policy": ALPHA_POLICY},
            "limited_pack_carries_alpha": False,
            "display_over": False,
        }
    premul = premultiply_rgb(rgb, alpha)
    return {
        "policy": POLICY_ID,
        "mode": "premultiplied",
        "rgb": premul["rgb_premul"],
        "alpha": premul["alpha"],
        "alpha_clipped_flag": premul["alpha_clipped_flag"],
        "rgb_straight_in": premul["rgb_in"],
        "substage_policies": {"alpha_policy": ALPHA_POLICY},
        "limited_pack_carries_alpha": False,
        "display_over": False,
    }


def restore_straight_rgba_v01(rgb_premul: list[float], alpha: float) -> dict[str, Any]:
    """Unpremultiply delivery buffer back to straight via alpha-policy helper."""
    restored = unpremultiply_rgb(rgb_premul, alpha)
    return {
        "policy": POLICY_ID,
        "mode": "straight",
        "rgb": restored["rgb"],
        "alpha": restored["alpha"],
        "zero_alpha": restored["zero_alpha"],
        "alpha_clipped_flag": restored["alpha_clipped_flag"],
        "substage_policies": {"alpha_policy": ALPHA_POLICY},
        "limited_pack_carries_alpha": False,
        "display_over": False,
    }


def describe_delivery_premultiply() -> dict[str, Any]:
    validated = validate_alpha(1.0)
    return {
        "policy": POLICY_ID,
        "default_mode": DEFAULT_DELIVERY_MODE,
        "allowed_modes": list(ALLOWED_MODES),
        "alpha_policy": ALPHA_POLICY,
        "limited_pack_carries_alpha": False,
        "display_over": False,
        "obs_texture_delivery": False,
        "sample_alpha_ok": validated["alpha"] == 1.0,
    }
