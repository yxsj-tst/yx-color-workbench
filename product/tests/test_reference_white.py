"""Unit tests for reference-white/v0.1 anchors (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from reference_white import (  # noqa: E402
    HLG_SIGNAL_REFERENCE_WHITE,
    POLICY_ID,
    describe_anchors,
    hlg_reference_white_rgb,
    load_method_b_anchor_profile,
    method_b_reference_white_sdr_signal,
    sdr_diffuse_white_signal,
    scale_scene_relative_to_reference_white,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_reference_white",
        ROOT / "tools" / "verify_reference_white.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ReferenceWhiteTests(unittest.TestCase):
    def test_hlg_reference_white_is_075(self):
        rgb = hlg_reference_white_rgb()
        self.assertEqual(rgb, [0.75, 0.75, 0.75])
        self.assertEqual(HLG_SIGNAL_REFERENCE_WHITE, 0.75)

    def test_sdr_diffuse_white_signal_is_one(self):
        self.assertEqual(sdr_diffuse_white_signal(), 1.0)

    def test_scale_rejects_non_finite(self):
        with self.assertRaises(ValueError) as ctx:
            scale_scene_relative_to_reference_white([0.1, math.nan, 0.1], 1.0)
        self.assertEqual(str(ctx.exception), "invalid_linear_rgb")

    def test_scale_rejects_non_positive_reference(self):
        with self.assertRaises(ValueError) as ctx:
            scale_scene_relative_to_reference_white([0.5, 0.5, 0.5], -1.0)
        self.assertEqual(str(ctx.exception), "invalid_reference_linear")

    def test_method_b_sdr_signal_matches_anchor_vector(self):
        profile = load_method_b_anchor_profile()
        signal = method_b_reference_white_sdr_signal(profile)
        anchor = next(
            v
            for v in profile["vectors"]
            if v["id"] == "reference_white_75"
        )
        for actual, expected in zip(signal, anchor["sdr_signal"]):
            self.assertAlmostEqual(actual, expected, places=10)

    def test_describe_anchors_recomputes_display_luma(self):
        profile = load_method_b_anchor_profile()
        anchors = describe_anchors(profile)
        self.assertEqual(anchors["policy"], POLICY_ID)
        luma = anchors["hlg_display_eotf_at_reference_white"]["display_luma_cd_m2"]
        self.assertAlmostEqual(luma, 74.09229312124313, places=8)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/reference-white-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        profile = load_method_b_anchor_profile(ROOT / data["method_b_profile"]["json"])
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_vector(vector, profile, tolerance))
        verifier.verify_invalid_cases(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()