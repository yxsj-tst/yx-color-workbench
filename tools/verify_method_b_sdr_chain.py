#!/usr/bin/env python3
"""Verify HLG → Method B anchor → limited RGB executable CPU chain vectors."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from method_b_sdr_chain import POLICY_ID, run_method_b_sdr_chain_v01


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "method-b-sdr-chain-v0.1.json"
METHOD_B_ANCHOR_PATH = ROOT / "tests" / "reference" / "method-b-anchor-profile-v0.1.json"


def _load_method_b_pipeline():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_anchor_profile",
        ROOT / "tools" / "verify_method_b_anchor_profile.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.pipeline


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_chain_vector(vector: dict, tolerance: float) -> float:
    include_ycbcr = "parallel_output" in vector
    result = run_method_b_sdr_chain_v01(
        vector["hlg_rgb"],
        include_parallel_ycbcr=include_ycbcr,
    )
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    worst = error_vector(result["sdr_signal"], vector["sdr_signal"])
    if worst > tolerance:
        raise AssertionError(
            f"{vector['id']}: sdr_signal max_abs={worst:.17g} limit={tolerance:.17g}"
        )
    if result["limited_rgb_codes"] != vector["limited_rgb_codes"]:
        raise AssertionError(
            f"{vector['id']}: limited_rgb_codes mismatch "
            f"{result['limited_rgb_codes']} != {vector['limited_rgb_codes']}"
        )
    if result["clipped_flag"] != vector["clipped_flag"]:
        raise AssertionError(
            f"{vector['id']}: clipped_flag mismatch "
            f"{result['clipped_flag']} != {vector['clipped_flag']}"
        )
    if include_ycbcr:
        expected_parallel = vector["parallel_output"]["sdr-output-ycbcr-limited/v0.1"]
        actual_parallel = result["parallel_output"]["sdr-output-ycbcr-limited/v0.1"]
        if actual_parallel["limited_ycbcr_codes"] != expected_parallel["limited_ycbcr_codes"]:
            raise AssertionError(f"{vector['id']}: limited_ycbcr_codes mismatch")
        if actual_parallel["clipped_flag"] != expected_parallel["clipped_flag"]:
            raise AssertionError(f"{vector['id']}: ycbcr clipped_flag mismatch")
        if result["parallel_output"].get("role") != "parallel_output_not_serial_after_rgb_quant":
            raise AssertionError(f"{vector['id']}: parallel_output role missing or wrong")
    return worst


def verify_invalid_vectors(items: list[dict]) -> None:
    pipeline = _load_method_b_pipeline()
    anchor = json.loads(METHOD_B_ANCHOR_PATH.read_text(encoding="utf-8"))
    for item in items:
        try:
            pipeline(item["hlg_rgb"], anchor)
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected reject at Method B pipeline entry")


def verify_honesty(profile: dict) -> None:
    honesty = profile.get("honesty", {})
    if honesty.get("p2_gate") is not False:
        raise AssertionError("honesty.p2_gate must be false")
    if honesty.get("hardware_chain") is not False:
        raise AssertionError("honesty.hardware_chain must be false")
    if honesty.get("obs_encode") is not False:
        raise AssertionError("honesty.obs_encode must be false")
    if honesty.get("platform_delivery") is not False:
        raise AssertionError("honesty.platform_delivery must be false")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    verify_honesty(profile)
    expected_status = (
        "synthetic_cpu_method_b_sdr_chain_not_obs_encode_not_platform_not_p2_gate"
    )
    if profile.get("status") != expected_status:
        raise AssertionError("profile status mismatch")

    tolerance = float(profile["tolerance_max_abs"])
    worst_error = 0.0
    for vector in profile["vectors"]:
        worst_error = max(worst_error, verify_chain_vector(vector, tolerance))

    invalid = profile.get("invalid_hlg_vectors", [])
    verify_invalid_vectors(invalid)

    parallel_count = sum(1 for vector in profile["vectors"] if "parallel_output" in vector)
    total = len(profile["vectors"])
    print(
        f"method_b_sdr_chain_vectors: count={total}, passed={total}, failed=0"
    )
    print(f"invalid_hlg_rejections={len(invalid)}")
    print(f"parallel_ycbcr_vectors={parallel_count}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_method_b_sdr_chain_not_obs_encode_not_platform_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())