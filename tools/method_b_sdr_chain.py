"""HLG → Method B anchor sdr_signal → limited RGB pack (orchestrates existing stages only)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from reference_white import (
    METHOD_B_ANCHOR_PROFILE_POLICY,
    load_method_b_anchor_profile,
)
from sdr_output_quant_limited import pack_limited_rgb
from sdr_ycbcr_limited import pack_limited_ycbcr

POLICY_ID = "method-b-sdr-chain/v0.1"
SDR_QUANT_POLICY = "sdr-output-quant-limited/v0.1"
SDR_YCBCR_POLICY = "sdr-output-ycbcr-limited/v0.1"

ROOT = Path(__file__).resolve().parents[1]


def _load_method_b_pipeline():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_anchor_profile",
        ROOT / "tools" / "verify_method_b_anchor_profile.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.pipeline


def run_method_b_sdr_chain_v01(
    hlg_rgb: list[float],
    *,
    profile_path: Path | str | None = None,
    include_parallel_ycbcr: bool = False,
) -> dict[str, Any]:
    """Method B anchor pipeline (read-only) → studio/legal 8-bit limited RGB codes."""
    profile = load_method_b_anchor_profile(profile_path)
    pipeline = _load_method_b_pipeline()
    stage = pipeline(hlg_rgb, profile)
    sdr_signal = stage["sdr_signal"]
    limited_rgb_codes, clipped_flag = pack_limited_rgb(sdr_signal)
    result: dict[str, Any] = {
        "policy": POLICY_ID,
        "hlg_rgb": list(hlg_rgb),
        "method_b_profile_policy": METHOD_B_ANCHOR_PROFILE_POLICY,
        "sdr_signal": list(sdr_signal),
        "limited_rgb_codes": limited_rgb_codes,
        "clipped_flag": clipped_flag,
        "substage_policies": {
            "method_b_anchor": METHOD_B_ANCHOR_PROFILE_POLICY,
            "sdr_output_quant_limited": SDR_QUANT_POLICY,
        },
    }
    if include_parallel_ycbcr:
        ycbcr_codes, ycbcr_clipped = pack_limited_ycbcr(sdr_signal)
        result["parallel_output"] = {
            "role": "parallel_output_not_serial_after_rgb_quant",
            SDR_YCBCR_POLICY: {
                "limited_ycbcr_codes": ycbcr_codes,
                "clipped_flag": ycbcr_clipped,
            },
        }
    return result