"""Unit tests for delivery-premultiply/v0.1 (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from delivery_premultiply import (  # noqa: E402
    POLICY_ID,
    prepare_delivery_rgba_v01,
    restore_straight_rgba_v01,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_delivery_premultiply",
        ROOT / "tools" / "verify_delivery_premultiply.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class DeliveryPremultiplyTests(unittest.TestCase):
    def test_straight_passthrough(self):
        result = prepare_delivery_rgba_v01([0.5, 0.25, 0.125], 0.75, mode="straight")
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["rgb"], [0.5, 0.25, 0.125])
        self.assertAlmostEqual(result["alpha"], 0.75)
        self.assertFalse(result["limited_pack_carries_alpha"])
        self.assertFalse(result["display_over"])

    def test_premultiply_half(self):
        result = prepare_delivery_rgba_v01([0.8, 0.4, 0.2], 0.5, mode="premultiplied")
        self.assertEqual(result["rgb"], [0.4, 0.2, 0.1])
        back = restore_straight_rgba_v01(result["rgb"], result["alpha"])
        self.assertAlmostEqual(back["rgb"][0], 0.8)

    def test_bad_mode_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            prepare_delivery_rgba_v01([0.1, 0.2, 0.3], 1.0, mode="associated")
        self.assertEqual(str(ctx.exception), "invalid_delivery_alpha_mode")

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/delivery-premultiply-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_vector(vector, tolerance))
        verifier.verify_invalid_vectors(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()
