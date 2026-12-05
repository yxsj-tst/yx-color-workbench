"""Synthetic CPU display 'over' compositing (Porter-Duff / CSS-compatible).

Orchestrates alpha-policy validate/premultiply helpers for inputs; applies classic
straight or premultiplied source-over math. Not OBS texture compositing and not a
product appearance Gate.
"""

from __future__ import annotations

import math
from typing import Any

from alpha_policy import (
    POLICY_ID as ALPHA_POLICY,
    premultiply_rgb,
    unpremultiply_rgb,
    validate_alpha,
)

POLICY_ID = "display-over/v0.1"
ALLOWED_SRC_MODES = ("straight", "premultiplied")


def _finite_rgb(rgb: list[float], label: str) -> list[float]:
    if len(rgb) != 3:
        raise ValueError(f"invalid_{label}_rgb")
    out: list[float] = []
    for channel in rgb:
        if not isinstance(channel, (int, float)) or not math.isfinite(channel):
            raise ValueError(f"invalid_{label}_rgb")
        out.append(float(channel))
    return out


def composite_over_v01(
    src_rgb: list[float],
    src_alpha: float,
    dst_rgb: list[float],
    dst_alpha: float,
    *,
    src_mode: str = "straight",
) -> dict[str, Any]:
    """Composite src over dst.

    - src_mode=straight: classic Porter-Duff over with straight source.
    - src_mode=premultiplied: source RGB treated as already associated.
    Destination is always interpreted as straight RGBA.
    """
    if src_mode not in ALLOWED_SRC_MODES:
        raise ValueError("invalid_display_over_src_mode")

    src = _finite_rgb(src_rgb, "src")
    dst = _finite_rgb(dst_rgb, "dst")
    src_a = validate_alpha(src_alpha)
    dst_a = validate_alpha(dst_alpha)
    sa = src_a["alpha"]
    da = dst_a["alpha"]
    one_minus = 1.0 - sa

    if src_mode == "straight":
        premul_helper = premultiply_rgb(src, sa)
        associated_src = premul_helper["rgb_premul"]
        out_rgb = [s * sa + d * one_minus for s, d in zip(src, dst)]
    else:
        associated_src = list(src)
        # Document helper use for premul source validation / zero-alpha path.
        unpremultiply_rgb(associated_src, sa)
        out_rgb = [s + d * one_minus for s, d in zip(associated_src, dst)]

    out_a = sa + da * one_minus
    return {
        "policy": POLICY_ID,
        "src_mode": src_mode,
        "src_rgb": src,
        "src_alpha": sa,
        "dst_rgb": dst,
        "dst_alpha": da,
        "out_rgb": out_rgb,
        "out_alpha": out_a,
        "src_alpha_clipped_flag": src_a["clipped_flag"],
        "dst_alpha_clipped_flag": dst_a["clipped_flag"],
        "associated_src_rgb": associated_src,
        "substage_policies": {"alpha_policy": ALPHA_POLICY},
        "obs_texture_compositing": False,
        "appearance_gate": False,
    }


def describe_display_over() -> dict[str, Any]:
    return {
        "policy": POLICY_ID,
        "allowed_src_modes": list(ALLOWED_SRC_MODES),
        "dst_mode": "straight",
        "alpha_policy": ALPHA_POLICY,
        "formula": "porter_duff_src_over",
        "obs_texture_compositing": False,
        "appearance_gate": False,
        "p2_gate": False,
    }
