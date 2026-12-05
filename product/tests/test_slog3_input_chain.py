"""Unit tests for S-Log3 input chain orchestrator (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from slog3_input_chain import (  # noqa: E402
    POLICY_ID,
    load_to_working_matrix,
    run_slog3_input_chain_v01,
)
from slog3_normalize import normalize_slog3_v01  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_slog3_input_chain",
        ROOT / "tools" / "verify_slog3_input_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Slog3InputChainTests(unittest.TestCase):
    def test_published_grey18_neutral_working(self):
        code = 0.41055718475073316
        result = run_slog3_input_chain_v01([code, code, code])
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertAlmostEqual(result["scene_linear_rgb"][0], 0.18, places=12)
        self.assertAlmostEqual(result["working_rgb"][0], 0.18, places=12)
        self.assertFalse(result["clipped_flag"])

    def test_clip_gt1_propagates_flag(self):
        result = run_slog3_input_chain_v01([1.05, 0.41, 0.41])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["slog3_rgb_used"][0], 1.0)

    def test_sgamut3_cine_space(self):
        code = 0.41055718475073316
        result = run_slog3_input_chain_v01(
            [code, code, code], primary_space="S-Gamut3.Cine-D65"
        )
        self.assertEqual(result["primary_space"], "S-Gamut3.Cine-D65")
        self.assertAlmostEqual(result["working_rgb"][1], 0.18, places=12)

    def test_unknown_primary_space_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            load_to_working_matrix("MISSING-SPACE")
        self.assertEqual(str(ctx.exception), "unknown_primary_space")

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/slog3-input-chain-v0.1.json").read_text(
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

    def test_invalid_negative_matches_slog3(self):
        with self.assertRaises(ValueError) as ctx:
            normalize_slog3_v01([-0.01, 0.41, 0.41])
        self.assertEqual(str(ctx.exception), "invalid_slog3_signal")


if __name__ == "__main__":
    unittest.main()
