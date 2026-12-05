"""Hard vs soft Method B comparison (orchestrates existing pipelines only).

Runs read-only gamut-hard anchor pipeline and gamut-soft-a5/v0 on the same HLG
input, records linear/sdr_signal deltas, and optionally packs both to limited RGB.
Not an appearance Gate and not OBS/platform delivery.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from reference_white import (
    METHOD_B_ANCHOR_PROFILE_POLICY,
    load_method_b_anchor_profile,
)
from sdr_output_quant_limited import pack_limited_rgb

POLICY_ID = "method-b-hard-soft-delta/v0.1"
SOFT_POLICY = "gamut-soft-a5/v0"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOFT_PROFILE = ROOT / "tests" / "reference" / "method-b-gamut-soft-a5-v0.json"


def _load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _load_hard_pipeline():
    return _load_module(
        "verify_method_b_anchor_profile",
        "tools/verify_method_b_anchor_profile.py",
    ).pipeline


def _load_soft_pipeline():
    return _load_module(
        "verify_method_b_gamut_soft_a5",
        "tools/verify_method_b_gamut_soft_a5.py",
    ).pipeline


def load_soft_profile(profile_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(profile_path) if profile_path is not None else DEFAULT_SOFT_PROFILE
    return json.loads(path.read_text(encoding="utf-8"))


def _max_abs(a: list[float], b: list[float]) -> float:
    return max(abs(x - y) for x, y in zip(a, b))


def run_method_b_hard_soft_delta_v01(
    hlg_rgb: list[float],
    *,
    soft_profile_path: Path | str | None = None,
    include_limited_rgb: bool = False,
) -> dict[str, Any]:
    """Compare hard anchor vs soft-a5 on one HLG vector (read-only pipelines)."""
    soft_profile = load_soft_profile(soft_profile_path)
    hard_profile = load_method_b_anchor_profile()
    hard = _load_hard_pipeline()(hlg_rgb, hard_profile)
    soft = _load_soft_pipeline()(hlg_rgb, soft_profile)
    hard_linear = hard["mapped_bt709_linear"]
    soft_linear = soft["mapped_bt709_linear"]
    hard_sdr = hard["sdr_signal"]
    soft_sdr = soft["sdr_signal"]
    result: dict[str, Any] = {
        "policy": POLICY_ID,
        "hlg_rgb": list(hlg_rgb),
        "hard_policy": METHOD_B_ANCHOR_PROFILE_POLICY,
        "soft_policy": SOFT_POLICY,
        "hard_mapped_bt709_linear": list(hard_linear),
        "soft_mapped_bt709_linear": list(soft_linear),
        "hard_sdr_signal": list(hard_sdr),
        "soft_sdr_signal": list(soft_sdr),
        "hard_soft_delta_linear_max_abs": _max_abs(hard_linear, soft_linear),
        "hard_soft_delta_sdr_signal_max_abs": _max_abs(hard_sdr, soft_sdr),
        "tone_mapped_luma_match": abs(
            hard["mapped_luma_cd_m2"] - soft["mapped_luma_cd_m2"]
        ),
        "substage_policies": {
            "method_b_anchor": METHOD_B_ANCHOR_PROFILE_POLICY,
            "gamut_soft_a5": SOFT_POLICY,
        },
        "appearance_gate": False,
        "obs_encode": False,
        "platform_delivery": False,
    }
    if include_limited_rgb:
        hard_codes, hard_clip = pack_limited_rgb(hard_sdr)
        soft_codes, soft_clip = pack_limited_rgb(soft_sdr)
        code_delta = max(abs(a - b) for a, b in zip(hard_codes, soft_codes))
        result["parallel_limited_rgb"] = {
            "role": "comparison_pack_not_serial_delivery",
            "hard_limited_rgb_codes": hard_codes,
            "soft_limited_rgb_codes": soft_codes,
            "hard_clipped_flag": hard_clip,
            "soft_clipped_flag": soft_clip,
            "hard_soft_code_delta_max_abs": code_delta,
        }
        result["substage_policies"]["sdr_output_quant_limited"] = (
            "sdr-output-quant-limited/v0.1"
        )
    return result
