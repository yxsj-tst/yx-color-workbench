#!/usr/bin/env python3
"""Verify S-Cinetone camera-rendered look identity reference vectors."""

from __future__ import annotations

import json
from pathlib import Path

from scinetone_look import (
    POLICY_ID,
    WORKING_DOMAIN_STATUS,
    apply_scinetone_look_v01,
    validate_scinetone_rgb,
)


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "scinetone-look-v0.1.json"


def error_vector(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def verify_vector(vector: dict, tolerance: float) -> float:
    result = apply_scinetone_look_v01(vector["look_rgb_in"])
    if result["policy"] != POLICY_ID:
        raise AssertionError(f"{vector['id']}: policy mismatch")
    if result["clipped_flag"] != vector["clipped_flag"]:
        raise AssertionError(f"{vector['id']}: clipped_flag mismatch")
    if result["scene_linear_decode"] is not False:
        raise AssertionError(f"{vector['id']}: scene_linear_decode must be false")
    if result["working_domain"] != WORKING_DOMAIN_STATUS:
        raise AssertionError(f"{vector['id']}: working_domain mismatch")
    expected_in = vector.get("look_rgb_in", vector.get("look_rgb"))
    if result["look_rgb_in"] != expected_in:
        raise AssertionError(f"{vector['id']}: look_rgb_in mismatch")
    err = error_vector(result["look_rgb"], vector["look_rgb"])
    if err > tolerance:
        raise AssertionError(
            f"{vector['id']}: look_rgb max_abs={err:.17g} limit={tolerance:.17g}"
        )
    return err


def verify_invalid_vectors(items: list[dict]) -> None:
    for item in items:
        try:
            validate_scinetone_rgb(item["rgb"])
        except ValueError as exc:
            if str(exc) != item["expected_error"]:
                raise AssertionError(
                    f"{item['id']}: expected {item['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{item['id']}: expected invalid_scinetone_signal")


def main() -> int:
    profile = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    tolerance = float(profile["tolerance_max_abs"])
    transfer = profile.get("transfer", {})
    if transfer.get("transfer") != "CAMERA_RENDERED_LOOK":
        raise AssertionError("transfer.transfer must be CAMERA_RENDERED_LOOK")
    if transfer.get("scene_linear_decode") is not False:
        raise AssertionError("transfer.scene_linear_decode must be false")
    if profile.get("working_domain_chain") != WORKING_DOMAIN_STATUS:
        raise AssertionError("working_domain_chain mismatch")

    worst_error = 0.0
    clip_count = 0
    for vector in profile["vectors"]:
        worst_error = max(worst_error, verify_vector(vector, tolerance))
        if vector["clipped_flag"]:
            clip_count += 1

    verify_invalid_vectors(profile.get("invalid_scinetone_vectors", []))

    total = len(profile["vectors"])
    invalid_count = len(profile.get("invalid_scinetone_vectors", []))
    print(f"scinetone_look_vectors: count={total}, passed={total}, failed=0")
    print(f"clip_vectors={clip_count}")
    print(f"invalid_scinetone_rejections={invalid_count}")
    print(f"max_abs_error={worst_error:.17g}")
    print(
        "stage_status=synthetic_cpu_reference_scinetone_look_identity_no_published_inverse_not_camera_hdmi_not_p2_gate"
    )
    print(f"policy={POLICY_ID}")
    print(f"working_domain={WORKING_DOMAIN_STATUS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())