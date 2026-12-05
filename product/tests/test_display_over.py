"""Unit tests for display-over/v0.1 (synthetic CPU, no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from display_over import POLICY_ID, composite_over_v01  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_display_over",
        ROOT / "tools" / "verify_display_over.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class DisplayOverTests(unittest.TestCase):
    def test_opaque_src_replaces_dst(self):
        result = composite_over_v01(
            [0.8, 0.2, 0.1], 1.0, [0.1, 0.5, 0.9], 1.0
        )
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["out_rgb"], [0.8, 0.2, 0.1])
        self.assertEqual(result["out_alpha"], 1.0)
        self.assertFalse(result["appearance_gate"])

    def test_half_red_over_green(self):
        result = composite_over_v01(
            [1.0, 0.0, 0.0], 0.5, [0.0, 1.0, 0.0], 1.0
        )
        self.assertAlmostEqual(result["out_rgb"][0], 0.5)
        self.assertAlmostEqual(result["out_rgb"][1], 0.5)
        self.assertAlmostEqual(result["out_rgb"][2], 0.0)

    def test_premul_matches_straight_half(self):
        straight = composite_over_v01(
            [1.0, 0.0, 0.0], 0.5, [0.0, 1.0, 0.0], 1.0, src_mode="straight"
        )
        premul = composite_over_v01(
            [0.5, 0.0, 0.0], 0.5, [0.0, 1.0, 0.0], 1.0, src_mode="premultiplied"
        )
        for a, b in zip(straight["out_rgb"], premul["out_rgb"]):
            self.assertAlmostEqual(a, b, places=12)
        self.assertAlmostEqual(straight["out_alpha"], premul["out_alpha"], places=12)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/display-over-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_vector(vector, tolerance))
        verifier.verify_invalid(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()
