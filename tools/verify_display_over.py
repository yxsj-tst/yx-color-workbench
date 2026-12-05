#!/usr/bin/env python3
"""Verify display-over/v0.1 Porter-Duff src-over reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from display_over import POLICY_ID, composite_over_v01, describe_display_over


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "display-over-v0.1.json"


def error_scalar(actual: float, expected: float) -> float:
    return abs(actual - expected)


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, tolerance: float) -> float:
    result = composite_over_v01(
        vector["src_rgb"],
        vector["src_alpha"],
        vector["dst_rgb"],
        vector["dst_alpha"],
        src_mode=vector["src_mode"],
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["appearance_gate"] is not False:
        raise AssertionError(f"{vector['id']}: appearance_gate must be false")
    if result["obs_texture_compositing"] is not False:
        raise AssertionError(f"{vector['id']}: obs_texture_compositing must be false")
    worst = 0.0
    err = error_vector(result["out_rgb"], vector["out_rgb"])
    worst = max(worst, err)
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: out_rgb max_abs={err}")
    err = error_scalar(result["out_alpha"], vector["out_alpha"])
    worst = max(worst, err)
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: out_alpha abs={err}")
    if result["src_alpha_clipped_flag"] != vector["src_alpha_clipped_flag"]:
        raise AssertionError(f"{vector['id']}: src_alpha_clipped_flag mismatch")
    if result["dst_alpha_clipped_flag"] != vector["dst_alpha_clipped_flag"]:
        raise AssertionError(f"{vector['id']}: dst_alpha_clipped_flag mismatch")
    err = error_vector(result["associated_src_rgb"], vector["associated_src_rgb"])
    worst = max(worst, err)
    if err > tolerance:
        raise AssertionError(f"{vector['id']}: associated_src_rgb max_abs={err}")
    return worst


def verify_invalid(items: list[dict]) -> None:
    for item in items:
        try:
            composite_over_v01(
                item["src_rgb"],
                item["src_alpha"],
                item["dst_rgb"],
                item["dst_alpha"],
                src_mode=item.get("src_mode", "straight"),
            )
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected rejection")


def verify_honesty(profile: dict) -> None:
    honesty = profile.get("honesty", {})
    for key in (
        "p2_gate",
        "isolation_pass",
        "hardware_chain",
        "appearance_gate",
        "obs_texture_compositing",
    ):
        if honesty.get(key) is not False:
            raise AssertionError(f"honesty.{key} must be false")
    desc = describe_display_over()
    if desc.get("p2_gate") is not False or desc.get("obs_texture_compositing") is not False:
        raise AssertionError("describe_display_over honesty flags must be false")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    verify_honesty(profile)
    if profile.get("status") != (
        "synthetic_cpu_display_over_not_obs_texture_not_appearance_gate_not_p2_gate"
    ):
        raise AssertionError("profile status mismatch")
    if profile.get("policy") != POLICY_ID:
        raise AssertionError("policy mismatch")

    tolerance = float(profile["tolerance_max_abs"])
    worst = 0.0
    for vector in profile["vectors"]:
        worst = max(worst, verify_vector(vector, tolerance))
    invalid = profile.get("invalid_vectors", [])
    verify_invalid(invalid)

    total = len(profile["vectors"])
    print(f"display_over_vectors: count={total}, passed={total}, failed=0")
    print(f"invalid_display_over_rejections={len(invalid)}")
    print(f"max_abs_error={worst:.17g}")
    print(
        "stage_status=synthetic_cpu_display_over_not_obs_texture_not_appearance_gate_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
