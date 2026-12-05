"""Rec.709 SDR integer RGB input chain (orchestrates existing synthetic CPU stages only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bt709_oetf import apply_primary_matrix, decode_bt709_v01
from range_expand import expand_range_v01

POLICY_ID = "rec709-input-chain/v0.1"
DEFAULT_PRIMARY_SPACE = "BT.709-D65"
WORKING_DOMAIN_POLICY = "linear-primary-conversion/v1"


def default_working_domain_vectors_path() -> Path:
    return (
        Path(__file__).resolve().parents[1]
        / "tests"
        / "reference"
        / "working-domain-vectors.json"
    )


def load_to_working_matrix(
    primary_space: str = DEFAULT_PRIMARY_SPACE,
    vectors_path: Path | str | None = None,
) -> list[list[float]]:
    path = (
        Path(vectors_path)
        if vectors_path is not None
        else default_working_domain_vectors_path()
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    spaces = data.get("spaces", {})
    if primary_space not in spaces:
        raise ValueError("unknown_primary_space")
    return spaces[primary_space]["to_working_matrix"]


def run_rec709_input_chain_v01(
    rgb_codes: list[int],
    bit_depth: int,
    range_mode: str,
    *,
    primary_space: str = DEFAULT_PRIMARY_SPACE,
    working_domain_vectors_path: Path | str | None = None,
) -> dict[str, Any]:
    """range-expand → inverse BT.709 OETF → BT.709-D65 to_working_matrix."""
    expand = expand_range_v01(rgb_codes, bit_depth, range_mode)
    decode = decode_bt709_v01(expand["normalized_rgb"])
    matrix = load_to_working_matrix(primary_space, working_domain_vectors_path)
    working_rgb = apply_primary_matrix(matrix, decode["scene_linear_rgb"])
    return {
        "policy": POLICY_ID,
        "primary_space": primary_space,
        "bit_depth": expand["bit_depth"],
        "range": expand["range"],
        "rgb_codes": list(expand["rgb_codes"]),
        "normalized_rgb": expand["normalized_rgb"],
        "below_nominal_black": expand["below_nominal_black"],
        "above_nominal_white": expand["above_nominal_white"],
        "bt709_signal_rgb": list(expand["normalized_rgb"]),
        "bt709_signal_rgb_used": decode["bt709_signal_rgb_used"],
        "scene_linear_rgb": decode["scene_linear_rgb"],
        "clipped_flag": decode["clipped_flag"],
        "working_rgb": working_rgb,
        "substage_policies": {
            "range_expand": expand["policy"],
            "bt709_oetf": decode["policy"],
            "working_domain_primary": WORKING_DOMAIN_POLICY,
        },
    }