#!/usr/bin/env python3
"""Verify 8-bit studio/legal limited-range RGB pack after Method B sdr_signal."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from sdr_output_quant_limited import (
    CODE_BLACK,
    CODE_WHITE,
    pack_limited_rgb,
    round_trip_code_error,
    unpack_limited_rgb,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "sdr-output-quant-limited-v0.1.json"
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


def verify_vector(vector: dict, max_rt_error: int) -> None:
    signal = vector["sdr_signal"]
    codes, clipped = pack_limited_rgb(signal)
    if codes != vector["limited_rgb_codes"]:
        raise AssertionError(f"{vector['id']}: limited_rgb_codes mismatch {codes} != {vector['limited_rgb_codes']}")
    if clipped != vector["clipped_flag"]:
        raise AssertionError(f"{vector['id']}: clipped_flag mismatch {clipped} != {vector['clipped_flag']}")
    if "unpacked_signal" in vector:
        unpacked = unpack_limited_rgb(codes)
        expected = vector["unpacked_signal"]
        if max(abs(a - e) for a, e in zip(unpacked, expected)) > 1e-15:
            raise AssertionError(f"{vector['id']}: unpacked_signal mismatch")
    rt = round_trip_code_error(signal)
    expected_rt = vector.get("round_trip_max_code_error", rt)
    if rt != expected_rt:
        raise AssertionError(f"{vector['id']}: round_trip_max_code_error {rt} != {expected_rt}")
    if rt > max_rt_error:
        raise AssertionError(f"{vector['id']}: round_trip_max_code_error {rt} > {max_rt_error}")


def verify_method_b_chain(data: dict, max_rt_error: int) -> int:
    anchor = json.loads(METHOD_B_ANCHOR_PATH.read_text(encoding="utf-8"))
    pipeline = _load_method_b_pipeline()
    chained = 0
    for vector in data["vectors"]:
        if vector.get("source") != "method-b-anchor-profile-v0.1":
            continue
        anchor_id = vector["id"].removeprefix("method_b_")
        anchor_vector = next(item for item in anchor["vectors"] if item["id"] == anchor_id)
        sdr_signal = pipeline(anchor_vector["hlg_rgb"], anchor)["sdr_signal"]
        if max(abs(a - e) for a, e in zip(sdr_signal, vector["sdr_signal"])) > anchor["tolerance_max_abs"]:
            raise AssertionError(f"{vector['id']}: sdr_signal diverges from Method B anchor recompute")
        verify_vector(vector, max_rt_error)
        chained += 1
    return chained


def verify_boundary_samples(max_rt_error: int) -> None:
    for code in range(CODE_BLACK, CODE_WHITE + 1):
        signal = [(code - CODE_BLACK) / 219.0] * 3
        codes, clipped = pack_limited_rgb(signal)
        if clipped or codes != [code, code, code]:
            raise AssertionError(f"boundary_code_failed:{code}")
        if round_trip_code_error(signal) > max_rt_error:
            raise AssertionError(f"boundary_round_trip_failed:{code}")


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    max_rt_error = int(data["tolerances"]["round_trip_max_code_error"])
    for vector in data["vectors"]:
        verify_vector(vector, max_rt_error)
    chained = verify_method_b_chain(data, max_rt_error)
    verify_boundary_samples(max_rt_error)

    print(
        f"sdr_output_quant_limited_vectors: count={len(data['vectors'])}, "
        f"passed={len(data['vectors'])}, failed=0"
    )
    print(f"method_b_chained_vectors={chained}")
    print(f"boundary_codes_checked={CODE_WHITE - CODE_BLACK + 1}")
    print(f"round_trip_max_code_error_limit={max_rt_error}")
    print("stage_status=synthetic_cpu_reference_not_p2_gate_not_platform_encode_not_ypcbcr")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())