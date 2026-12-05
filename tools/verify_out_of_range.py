#!/usr/bin/env python3
"""Execute out-of-range/v0.1 registry probes against live stage APIs."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from alpha_policy import (
    apply_color_stage_passthrough_alpha,
    validate_alpha,
)
from bt709_oetf import decode_bt709_rgb, decode_bt709_v01, encode_bt709_v01
from color_superwhite import validate_hlg_rgb
from delivery_premultiply import prepare_delivery_rgba_v01
from display_over import composite_over_v01
from out_of_range import POLICY_ID, describe_out_of_range_registry, load_out_of_range_registry
from range_expand import expand_range_v01
from scinetone_look import apply_scinetone_look_v01
from sdr_output_quant_limited import pack_limited_rgb
from slog2_normalize import normalize_slog2_v01
from slog3_normalize import normalize_slog3_v01


def _coerce_rgb(values: list[Any]) -> list[float]:
    out: list[float] = []
    for value in values:
        if value == "nan":
            out.append(float("nan"))
        else:
            out.append(float(value))
    return out


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "tests" / "reference" / "out-of-range-v0.1.json"


def _max_abs_vec(actual: list[float], expected: list[float]) -> float:
    return max(abs(a - e) for a, e in zip(actual, expected))


def _expect_reject(callable_obj, probe: dict[str, Any]) -> None:
    try:
        callable_obj()
    except ValueError as exc:
        if str(exc) != probe["expect"]["error_code"]:
            raise AssertionError(
                f"{probe['id']}: expected error {probe['expect']['error_code']} got {exc}"
            )
    else:
        raise AssertionError(f"{probe['id']}: expected reject outcome")


def run_probe(probe: dict[str, Any], tolerance: float) -> float:
    kind = probe["probe_kind"]
    expect = probe["expect"]
    worst = 0.0

    if kind == "range_expand_v01":
        result = expand_range_v01(probe["rgb_codes"], probe["bit_depth"], probe["range"])
        if result.get("clipped_flag"):
            raise AssertionError(f"{probe['id']}: unexpected clipped_flag on expand")
        worst = max(
            worst,
            _max_abs_vec(result["normalized_rgb"], expect["normalized_rgb"]),
        )
        if result["above_nominal_white"] != expect["above_nominal_white"]:
            raise AssertionError(f"{probe['id']}: above_nominal_white mismatch")
        if result["below_nominal_black"] != expect["below_nominal_black"]:
            raise AssertionError(f"{probe['id']}: below_nominal_black mismatch")
        return worst

    if kind == "range_expand_reject":

        def _call() -> None:
            expand_range_v01(probe["rgb_codes"], probe["bit_depth"], probe["range"])

        _expect_reject(_call, probe)
        return worst

    if kind == "bt709_encode_v01":
        result = encode_bt709_v01(probe["scene_linear_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        worst = max(
            worst,
            _max_abs_vec(result["scene_linear_rgb_used"], expect["scene_linear_rgb_used"]),
        )
        return worst

    if kind == "bt709_decode_v01":
        result = decode_bt709_v01(probe["bt709_signal_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        worst = max(
            worst,
            _max_abs_vec(result["bt709_signal_rgb_used"], expect["bt709_signal_rgb_used"]),
        )
        return worst

    if kind == "bt709_decode_linear_unclamped":
        result = decode_bt709_v01(probe["bt709_signal_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        direct = decode_bt709_rgb(result["bt709_signal_rgb_used"])
        worst = max(worst, _max_abs_vec(result["scene_linear_rgb"], direct))
        if min(result["scene_linear_rgb"]) < expect.get("scene_linear_min", -math.inf):
            raise AssertionError(f"{probe['id']}: unexpected linear clamp")
        return worst

    if kind == "bt709_reject":

        def _call() -> None:
            decode_bt709_v01(probe["bt709_signal_rgb"])

        _expect_reject(_call, probe)
        return worst

    if kind == "slog2_normalize_v01":
        result = normalize_slog2_v01(probe["slog2_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        if "slog2_rgb_used" in expect:
            worst = max(worst, _max_abs_vec(result["slog2_rgb_used"], expect["slog2_rgb_used"]))
        if "scene_linear_rgb" in expect:
            worst = max(
                worst,
                _max_abs_vec(result["scene_linear_rgb"], expect["scene_linear_rgb"]),
            )
        return worst

    if kind == "slog2_reject":

        def _call() -> None:
            normalize_slog2_v01(probe["slog2_rgb"])

        _expect_reject(_call, probe)
        return worst

    if kind == "slog3_normalize_v01":
        result = normalize_slog3_v01(probe["slog3_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        if "slog3_rgb_used" in expect:
            worst = max(worst, _max_abs_vec(result["slog3_rgb_used"], expect["slog3_rgb_used"]))
        if "scene_linear_rgb" in expect:
            worst = max(
                worst,
                _max_abs_vec(result["scene_linear_rgb"], expect["scene_linear_rgb"]),
            )
        return worst

    if kind == "slog3_reject":

        def _call() -> None:
            normalize_slog3_v01(probe["slog3_rgb"])

        _expect_reject(_call, probe)
        return worst

    if kind == "alpha_validate":
        result = validate_alpha(float(probe["alpha_in"]))
        if result["alpha"] != expect["alpha_out"]:
            raise AssertionError(f"{probe['id']}: alpha_out mismatch")
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        return worst

    if kind == "alpha_passthrough":
        result = apply_color_stage_passthrough_alpha(probe["rgb_out"], float(probe["alpha_in"]))
        if result["alpha_out"] != expect["alpha_out"]:
            raise AssertionError(f"{probe['id']}: alpha_out mismatch")
        if result["alpha_clipped_flag"] != expect["alpha_clipped_flag"]:
            raise AssertionError(f"{probe['id']}: alpha_clipped_flag mismatch")
        return worst

    if kind == "alpha_reject":

        def _call() -> None:
            validate_alpha(float(probe["alpha_in"]))

        _expect_reject(_call, probe)
        return worst

    if kind == "sdr_pack_limited":
        signal = [
            float("nan") if value == "nan" else float(value)
            for value in probe["sdr_signal"]
        ]
        codes, clipped = pack_limited_rgb(signal)
        if clipped != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        if codes != expect["limited_rgb_codes"]:
            raise AssertionError(f"{probe['id']}: codes {codes} != {expect['limited_rgb_codes']}")
        return worst

    if kind == "color_superwhite_reject":

        def _call() -> None:
            validate_hlg_rgb(probe["hlg_rgb"])

        _expect_reject(_call, probe)
        return worst

    if kind == "scinetone_v01":
        result = apply_scinetone_look_v01(probe["look_rgb"])
        if result["clipped_flag"] != expect["clipped_flag"]:
            raise AssertionError(f"{probe['id']}: clipped_flag mismatch")
        worst = max(worst, _max_abs_vec(result["look_rgb"], expect["look_rgb"]))
        return worst

    if kind == "scinetone_reject":

        def _call() -> None:
            apply_scinetone_look_v01(probe["look_rgb"])

        _expect_reject(_call, probe)
        return worst

    if kind == "delivery_prepare_v01":
        result = prepare_delivery_rgba_v01(
            probe["rgb"],
            float(probe["alpha"]),
            mode=probe["mode"],
        )
        if result["alpha_clipped_flag"] != expect["alpha_clipped_flag"]:
            raise AssertionError(f"{probe['id']}: alpha_clipped_flag mismatch")
        if result["limited_pack_carries_alpha"] != expect["limited_pack_carries_alpha"]:
            raise AssertionError(f"{probe['id']}: limited_pack_carries_alpha mismatch")
        if result["alpha"] != expect["alpha"]:
            raise AssertionError(f"{probe['id']}: alpha mismatch")
        worst = max(worst, _max_abs_vec(result["rgb"], expect["rgb"]))
        return worst

    if kind == "delivery_prepare_reject":

        def _call() -> None:
            prepare_delivery_rgba_v01(
                probe["rgb"],
                float(probe["alpha"]),
                mode=probe["mode"],
            )

        _expect_reject(_call, probe)
        return worst

    if kind == "display_over_v01":
        result = composite_over_v01(
            _coerce_rgb(probe["src_rgb"]),
            float(probe["src_alpha"]),
            _coerce_rgb(probe["dst_rgb"]),
            float(probe["dst_alpha"]),
            src_mode=probe.get("src_mode", "straight"),
        )
        if result["src_alpha_clipped_flag"] != expect["src_alpha_clipped_flag"]:
            raise AssertionError(f"{probe['id']}: src_alpha_clipped_flag mismatch")
        if result["dst_alpha_clipped_flag"] != expect["dst_alpha_clipped_flag"]:
            raise AssertionError(f"{probe['id']}: dst_alpha_clipped_flag mismatch")
        if result["src_alpha"] != expect["src_alpha"]:
            raise AssertionError(f"{probe['id']}: src_alpha mismatch")
        if result["out_alpha"] != expect["out_alpha"]:
            raise AssertionError(f"{probe['id']}: out_alpha mismatch")
        worst = max(worst, _max_abs_vec(result["out_rgb"], expect["out_rgb"]))
        return worst

    if kind == "display_over_reject":

        def _call() -> None:
            composite_over_v01(
                _coerce_rgb(probe["src_rgb"]),
                float(probe["src_alpha"]),
                _coerce_rgb(probe["dst_rgb"]),
                float(probe["dst_alpha"]),
                src_mode=probe.get("src_mode", "straight"),
            )

        _expect_reject(_call, probe)
        return worst

    raise AssertionError(f"{probe['id']}: unknown probe_kind {kind}")


def main() -> int:
    registry = load_out_of_range_registry(REGISTRY_PATH)
    if registry.get("policy") != POLICY_ID:
        raise AssertionError("registry_policy_mismatch")
    honesty = registry.get("honesty", {})
    if honesty.get("p2_gate") is not False:
        raise AssertionError("honesty.p2_gate must be false")
    if honesty.get("hardware_chain") is not False:
        raise AssertionError("honesty.hardware_chain must be false")

    desc = describe_out_of_range_registry(registry)
    if desc["stage_count"] != len(registry["stages"]):
        raise AssertionError("describe_stage_count_mismatch")

    tolerance = float(registry["tolerance_max_abs"])
    probe_total = 0
    stage_total = 0
    reject_total = 0
    clip_probe_total = 0
    worst_error = 0.0

    for stage in registry["stages"]:
        stage_total += 1
        for probe in stage["probes"]:
            probe_total += 1
            if probe["expect"].get("outcome") == "reject":
                reject_total += 1
            if probe["expect"].get("clipped_flag"):
                clip_probe_total += 1
            worst_error = max(worst_error, run_probe(probe, tolerance))
            if worst_error > tolerance:
                raise AssertionError(
                    f"{probe['id']}: error {worst_error} exceeds tolerance {tolerance}"
                )

    passed = probe_total
    print(
        f"out_of_range_probes: stages={stage_total}, count={probe_total}, "
        f"passed={passed}, failed=0"
    )
    print(f"reject_probes={reject_total}, clip_expect_probes={clip_probe_total}")
    print(f"max_abs_error={worst_error}")
    print(
        "stage_status=synthetic_cpu_out_of_range_registry_not_p2_gate_not_hardware"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())