"""S-Cinetone camera-rendered look input path (synthetic CPU identity reference).

Sony help pages describe S-Cinetone as a Gamma/Color Mode look on camera output.
There is no published inverse OETF used here; this stage does not scene-linear decode.
"""

from __future__ import annotations

import math
from typing import Any

POLICY_ID = "scinetone-look/v0.1"

WORKING_DOMAIN_STATUS = "not_applicable_no_published_inverse"


def validate_scinetone_rgb(rgb: list[float]) -> None:
    for value in rgb:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("invalid_scinetone_signal")
        if value < 0.0:
            raise ValueError("invalid_scinetone_signal")


def clip_look_rgb(look_rgb: list[float]) -> tuple[list[float], bool]:
    clipped = False
    out: list[float] = []
    for value in look_rgb:
        if value > 1.0:
            clipped = True
            out.append(1.0)
        else:
            out.append(float(value))
    return out, clipped


def apply_scinetone_look_v01(look_rgb: list[float]) -> dict[str, Any]:
    """Pass through camera-rendered look RGB after validation and optional superwhite clip."""
    validate_scinetone_rgb(look_rgb)
    look_used, clipped = clip_look_rgb(look_rgb)
    return {
        "policy": POLICY_ID,
        "look_rgb_in": list(look_rgb),
        "look_rgb": look_used,
        "clipped_flag": clipped,
        "scene_linear_decode": False,
        "working_domain": WORKING_DOMAIN_STATUS,
    }