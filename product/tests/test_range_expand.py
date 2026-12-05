"""Unit tests for RGB range-expand reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from range_expand import (  # noqa: E402
    expand_range_v01,
    expand_single_code,
    max_code_for_bit_depth,
    normalize_range_name,
    validate_rgb_code,
    validate_rgb_codes,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_range_expand",
        ROOT / "tools" / "verify_range_expand.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RangeExpandTests(unittest.TestCase):
    def test_full_8_white_is_one(self):
        norm, below, above = expand_single_code(255, 8, "full")
        self.assertEqual(norm, 1.0)
        self.assertFalse(below)
        self.assertFalse(above)

    def test_narrow_8_superwhite_not_clamped(self):
        norm, _, above = expand_single_code(255, 8, "narrow")
        self.assertGreater(norm, 1.0)
        self.assertTrue(above)
        self.assertAlmostEqual(norm, 1.091324200913242, places=12)

    def test_narrow_10_superwhite_anchor(self):
        norm, _, above = expand_single_code(1023, 10, "narrow")
        self.assertAlmostEqual(norm, 1.0947488584474885, places=12)
        self.assertTrue(above)

    def test_below_black_flag(self):
        norm, below, above = expand_single_code(8, 8, "narrow")
        self.assertTrue(below)
        self.assertFalse(above)
        self.assertLess(norm, 0.0)

    def test_rejects_bool(self):
        with self.assertRaises(ValueError) as ctx:
            validate_rgb_code(True, 255)
        self.assertEqual(str(ctx.exception), "invalid_code_value")

    def test_rejects_float_integer(self):
        with self.assertRaises(ValueError):
            validate_rgb_code(16.0, 255)

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            validate_rgb_codes([256], 8)

    def test_rejects_unsupported_bit_depth(self):
        with self.assertRaises(ValueError) as ctx:
            max_code_for_bit_depth(12)
        self.assertEqual(str(ctx.exception), "unsupported_bit_depth")

    def test_rejects_unknown_range(self):
        with self.assertRaises(ValueError) as ctx:
            normalize_range_name("limited")
        self.assertEqual(str(ctx.exception), "unknown_range")

    def test_partial_alias_canonical_narrow(self):
        result = expand_range_v01([16, 128, 235], 8, "partial")
        self.assertEqual(result["range"], "narrow")

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/range-expand-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_vector(vector, tolerance))
        verifier.verify_invalid_cases(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()