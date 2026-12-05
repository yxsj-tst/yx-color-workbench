"""Unit tests for Method B hard/soft delta comparison (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from method_b_hard_soft_delta import (  # noqa: E402
    POLICY_ID,
    run_method_b_hard_soft_delta_v01,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_hard_soft_delta",
        ROOT / "tools" / "verify_method_b_hard_soft_delta.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class MethodBHardSoftDeltaTests(unittest.TestCase):
    def test_neutral_near_zero_delta(self):
        result = run_method_b_hard_soft_delta_v01([0.5, 0.5, 0.5])
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertLess(result["hard_soft_delta_linear_max_abs"], 1e-12)
        self.assertFalse(result["appearance_gate"])

    def test_soft_differing_green(self):
        result = run_method_b_hard_soft_delta_v01(
            [0.25, 0.45, 0.25], include_limited_rgb=True
        )
        self.assertGreater(result["hard_soft_delta_linear_max_abs"], 1e-6)
        self.assertIn("parallel_limited_rgb", result)
        self.assertEqual(
            result["parallel_limited_rgb"]["role"],
            "comparison_pack_not_serial_delivery",
        )

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (
                ROOT / "tests/reference/method-b-hard-soft-delta-v0.1.json"
            ).read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        luma_tol = float(data["tone_luma_match_tolerance"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(
                worst, verifier.verify_chain_vector(vector, tolerance, luma_tol)
            )
        verifier.verify_invalid_vectors(data.get("invalid_hlg_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()
