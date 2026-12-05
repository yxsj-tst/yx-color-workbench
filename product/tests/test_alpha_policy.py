"""Unit tests for alpha-policy/v0.1 (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from alpha_policy import (  # noqa: E402
    POLICY_ID,
    apply_color_stage_passthrough_alpha,
    premultiply_rgb,
    unpremultiply_rgb,
    validate_alpha,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_alpha_policy",
        ROOT / "tools" / "verify_alpha_policy.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class AlphaPolicyTests(unittest.TestCase):
    def test_passthrough_unchanged(self):
        result = apply_color_stage_passthrough_alpha([0.2, 0.4, 0.6], 0.35)
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["alpha_out"], 0.35)
        self.assertEqual(result["rgb_out"], [0.2, 0.4, 0.6])
        self.assertFalse(result["alpha_clipped_flag"])

    def test_clip_alpha_gt_one(self):
        result = validate_alpha(1.2)
        self.assertEqual(result["alpha"], 1.0)
        self.assertTrue(result["clipped_flag"])

    def test_rejects_negative(self):
        with self.assertRaises(ValueError) as ctx:
            validate_alpha(-0.001)
        self.assertEqual(str(ctx.exception), "invalid_alpha")

    def test_rejects_nan(self):
        with self.assertRaises(ValueError) as ctx:
            validate_alpha(float("nan"))
        self.assertEqual(str(ctx.exception), "invalid_alpha")

    def test_rejects_inf(self):
        with self.assertRaises(ValueError) as ctx:
            validate_alpha(float("inf"))
        self.assertEqual(str(ctx.exception), "invalid_alpha")

    def test_premultiply_mid_gray(self):
        result = premultiply_rgb([0.5, 0.5, 0.5], 0.5)
        self.assertEqual(result["rgb_premul"], [0.25, 0.25, 0.25])

    def test_unpremultiply_zero_alpha(self):
        result = unpremultiply_rgb([0.1, 0.2, 0.3], 0.0)
        self.assertTrue(result["zero_alpha"])
        self.assertEqual(result["rgb"], [0.0, 0.0, 0.0])

    def test_round_trip(self):
        premul = premultiply_rgb([0.4, 0.6, 0.8], 0.75)
        back = unpremultiply_rgb(premul["rgb_premul"], premul["alpha"])
        for a, b in zip(back["rgb"], [0.4, 0.6, 0.8]):
            self.assertLessEqual(abs(a - b), 1e-12)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/alpha-policy-v0.1.json").read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        for vector in data["vectors"]:
            verifier.verify_vector(vector, tolerance)
        verifier.verify_invalid_cases(data.get("invalid_vectors", []))


if __name__ == "__main__":
    unittest.main()