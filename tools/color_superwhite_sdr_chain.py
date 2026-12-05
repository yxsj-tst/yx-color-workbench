"""HLG → color-superwhite/v0 sdr_signal → limited RGB pack (orchestrates existing stages only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from color_superwhite import POLICY_ID as SUPERWHITE_POLICY
from color_superwhite import pipeline_color_superwhite_v0
from sdr_output_quant_limited import pack_limited_rgb
from sdr_ycbcr_limited import pack_limited_ycbcr

POLICY_ID = "color-superwhite-sdr-chain/v0.1"
SDR_QUANT_POLICY = "sdr-output-quant-limited/v0.1"
SDR_YCBCR_POLICY = "sdr-output-ycbcr-limited/v0.1"

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUPERWHITE_PROFILE = ROOT / "tests" / "reference" / "color-superwhite-v0.json"


def load_superwhite_profile(profile_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(profile_path) if profile_path is not None else DEFAULT_SUPERWHITE_PROFILE
    return json.loads(path.read_text(encoding="utf-8"))


def run_color_superwhite_sdr_chain_v01(
    hlg_rgb: list[float],
    *,
    profile_path: Path | str | None = None,
    include_parallel_ycbcr: bool = False,
) -> dict[str, Any]:
    """color-superwhite/v0 pipeline (read-only) → studio/legal 8-bit limited RGB codes."""
    profile = load_superwhite_profile(profile_path)
    stage = pipeline_color_superwhite_v0(hlg_rgb, profile)
    sdr_signal = stage["sdr_signal"]
    limited_rgb_codes, clipped_flag = pack_limited_rgb(sdr_signal)
    result: dict[str, Any] = {
        "policy": POLICY_ID,
        "hlg_rgb": list(hlg_rgb),
        "color_superwhite_policy": SUPERWHITE_POLICY,
        "policy_path": stage["policy_path"],
        "chroma_reduced": stage["chroma_reduced"],
        "sdr_signal": list(sdr_signal),
        "limited_rgb_codes": limited_rgb_codes,
        "clipped_flag": clipped_flag,
        "substage_policies": {
            "color_superwhite": SUPERWHITE_POLICY,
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
