"""HLG → Method B gamut-soft-a5 sdr_signal → limited RGB pack (orchestrates existing stages only)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from sdr_output_quant_limited import pack_limited_rgb
from sdr_ycbcr_limited import pack_limited_ycbcr

POLICY_ID = "method-b-soft-sdr-chain/v0.1"
SOFT_GAMUT_POLICY = "gamut-soft-a5/v0"
SDR_QUANT_POLICY = "sdr-output-quant-limited/v0.1"
SDR_YCBCR_POLICY = "sdr-output-ycbcr-limited/v0.1"

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOFT_PROFILE = ROOT / "tests" / "reference" / "method-b-gamut-soft-a5-v0.json"


def _load_soft_pipeline():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_gamut_soft_a5",
        ROOT / "tools" / "verify_method_b_gamut_soft_a5.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.pipeline


def load_soft_profile(profile_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(profile_path) if profile_path is not None else DEFAULT_SOFT_PROFILE
    return json.loads(path.read_text(encoding="utf-8"))


def run_method_b_soft_sdr_chain_v01(
    hlg_rgb: list[float],
    *,
    profile_path: Path | str | None = None,
    include_parallel_ycbcr: bool = False,
) -> dict[str, Any]:
    """gamut-soft-a5 pipeline (read-only) → studio/legal 8-bit limited RGB codes."""
    profile = load_soft_profile(profile_path)
    pipeline = _load_soft_pipeline()
    stage = pipeline(hlg_rgb, profile)
    sdr_signal = stage["sdr_signal"]
    limited_rgb_codes, clipped_flag = pack_limited_rgb(sdr_signal)
    result: dict[str, Any] = {
        "policy": POLICY_ID,
        "hlg_rgb": list(hlg_rgb),
        "method_b_soft_policy": SOFT_GAMUT_POLICY,
        "sdr_signal": list(sdr_signal),
        "limited_rgb_codes": limited_rgb_codes,
        "clipped_flag": clipped_flag,
        "substage_policies": {
            "gamut_soft_a5": SOFT_GAMUT_POLICY,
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
