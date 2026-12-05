"""S-Cinetone look integer RGB input chain (orchestrates existing synthetic CPU stages only).

range-expand → scinetone-look identity. Does NOT decode to scene-linear or enter working-domain
primary conversion (no published S-Cinetone inverse OETF in this repo).
"""

from __future__ import annotations

from typing import Any

from range_expand import expand_range_v01
from scinetone_look import WORKING_DOMAIN_STATUS, apply_scinetone_look_v01

POLICY_ID = "scinetone-input-chain/v0.1"


def run_scinetone_input_chain_v01(
    rgb_codes: list[int],
    bit_depth: int,
    range_mode: str,
) -> dict[str, Any]:
    """range-expand → scinetone-look; terminal is look RGB, not working-domain scene-linear."""
    expand = expand_range_v01(rgb_codes, bit_depth, range_mode)
    look = apply_scinetone_look_v01(expand["normalized_rgb"])
    return {
        "policy": POLICY_ID,
        "bit_depth": expand["bit_depth"],
        "range": expand["range"],
        "rgb_codes": list(expand["rgb_codes"]),
        "normalized_rgb": expand["normalized_rgb"],
        "below_nominal_black": expand["below_nominal_black"],
        "above_nominal_white": expand["above_nominal_white"],
        "look_rgb_in": look["look_rgb_in"],
        "look_rgb": look["look_rgb"],
        "clipped_flag": look["clipped_flag"],
        "scene_linear_decode": False,
        "working_domain": WORKING_DOMAIN_STATUS,
        "substage_policies": {
            "range_expand": expand["policy"],
            "scinetone_look": look["policy"],
        },
    }
