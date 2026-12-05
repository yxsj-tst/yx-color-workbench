"""Project-owned named luminance anchors linking HLG, HDR display, and SDR diffuse white."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from typing import Any

POLICY_ID = "reference-white/v0.1"

HLG_SIGNAL_REFERENCE_WHITE = 0.75
SDR_DIFFUSE_WHITE_CD_M2 = 100.0
METHOD_B_ANCHOR_PROFILE_POLICY = "yx-method-b-anchor-profile-v0.1"

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_METHOD_B_PROFILE_PATH = (
    ROOT / "tests" / "reference" / "method-b-anchor-profile-v0.1.json"
)


def _load_method_b_module():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_anchor_profile",
        ROOT / "tools" / "verify_method_b_anchor_profile.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_method_b_anchor_profile(path: Path | str | None = None) -> dict[str, Any]:
    profile_path = Path(path) if path is not None else DEFAULT_METHOD_B_PROFILE_PATH
    return json.loads(profile_path.read_text(encoding="utf-8"))


def hlg_reference_white_rgb() -> list[float]:
    value = HLG_SIGNAL_REFERENCE_WHITE
    return [value, value, value]


def sdr_diffuse_white_signal() -> float:
    """Full-range normalized inverse-BT.1886 display white before limited pack."""
    return 1.0


def scale_scene_relative_to_reference_white(
    linear_rgb: list[float],
    reference_linear: float,
) -> list[float]:
    if not math.isfinite(reference_linear) or reference_linear <= 0.0:
        raise ValueError("invalid_reference_linear")
    for value in linear_rgb:
        if not math.isfinite(value):
            raise ValueError("invalid_linear_rgb")
    return [value / reference_linear for value in linear_rgb]


def hlg_display_luma_at_signal_reference_white(profile: dict[str, Any]) -> float:
    """HLG encoded reference-white triplet through profile display EOTF (cd/m² Y)."""
    mb = _load_method_b_module()
    hlg_rgb = hlg_reference_white_rgb()
    display_rgb = mb.hlg_display_eotf(
        hlg_rgb,
        profile["hlg_display"]["peak_cd_m2"],
        profile["hlg_display"]["gamma"],
    )
    return display_rgb[1]


def method_b_reference_white_sdr_signal(profile: dict[str, Any]) -> list[float]:
    """Read-only Method B anchor pipeline at HLG reference-white; does not modify profile."""
    mb = _load_method_b_module()
    result = mb.pipeline(hlg_reference_white_rgb(), profile)
    return result["sdr_signal"]


def describe_anchors(profile: dict[str, Any] | None = None) -> dict[str, Any]:
    """Named anchors with provenance; recomputes Method B-linked numbers from repo tools."""
    if profile is None:
        profile = load_method_b_anchor_profile()
    display_luma = hlg_display_luma_at_signal_reference_white(profile)
    sdr_signal = method_b_reference_white_sdr_signal(profile)
    return {
        "policy": POLICY_ID,
        "hlg_signal_reference_white": {
            "value": HLG_SIGNAL_REFERENCE_WHITE,
            "provenance": "published_convention",
            "note": "BT.2100 HLG reference white at 75% signal; BT.2446 Method B example uses same code point.",
        },
        "hlg_display_eotf_at_reference_white": {
            "profile_policy": METHOD_B_ANCHOR_PROFILE_POLICY,
            "hlg_display_peak_cd_m2": profile["hlg_display"]["peak_cd_m2"],
            "hlg_display_gamma": profile["hlg_display"]["gamma"],
            "display_luma_cd_m2": display_luma,
            "provenance": "recomputed_from_verify_method_b_anchor_profile.hlg_display_eotf",
            "approx_78_cd_m2_class_note": (
                "BT.2446-1 text cites ~78 cd/m² for 75% HLG at Lw=291; "
                f"gamma={profile['hlg_display']['gamma']} formula gives {display_luma} cd/m² — not forced equal."
            ),
        },
        "sdr_diffuse_white_cd_m2": {
            "value": SDR_DIFFUSE_WHITE_CD_M2,
            "provenance": "published_sdr_reference_display",
            "note": "Rec.709-class SDR reference diffuse white; matches anchor profile sdr_display.peak_cd_m2.",
        },
        "sdr_diffuse_white_signal": {
            "value": sdr_diffuse_white_signal(),
            "provenance": "project_owned_full_range_before_limited_pack",
        },
        "method_b_sdr_signal_at_hlg_reference_white": {
            "profile_policy": METHOD_B_ANCHOR_PROFILE_POLICY,
            "hlg_rgb": hlg_reference_white_rgb(),
            "sdr_signal": sdr_signal,
            "provenance": "recomputed_from_verify_method_b_anchor_profile.pipeline_read_only",
            "not_normative_itu_method_b": True,
        },
    }