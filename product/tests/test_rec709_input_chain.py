"""Unit tests for Rec.709 SDR input chain orchestrator (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from rec709_input_chain import (  # noqa: E402
    POLICY_ID,
    load_to_working_matrix,
    run_rec709_input_chain_v01,
)
from range_expand import expand_range_v01  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_rec709_input_chain",
        ROOT / "tools" / "verify_rec709_input_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Rec709InputChainTests(unittest.TestCase):
    def test_narrow_white_end_to_end(self):
        result = run_rec709_input_chain_v01([235, 235, 235], 8, "narrow")
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["normalized_rgb"], [1.0, 1.0, 1.0])
        self.assertAlmostEqual(result["scene_linear_rgb"][0], 1.0, places=12)
        self.assertFalse(result["clipped_flag"])

    def test_propagates_range_and_clip_flags(self):
        result = run_rec709_input_chain_v01([16, 128, 255], 8, "narrow")
        self.assertTrue(result["above_nominal_white"][2])
        self.assertTrue(result["clipped_flag"])
        self.assertGreater(result["normalized_rgb"][2], 1.0)

    def test_unknown_primary_space_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            load_to_working_matrix("MISSING-SPACE")
        self.assertEqual(str(ctx.exception), "unknown_primary_space")

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/rec709-input-chain-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_chain_vector(vector, tolerance))
        verifier.verify_invalid_vectors(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)

    def test_invalid_codes_match_range_expand(self):
        with self.assertRaises(ValueError):
            expand_range_v01([256, 128, 128], 8, "full")


if __name__ == "__main__":
    unittest.main()