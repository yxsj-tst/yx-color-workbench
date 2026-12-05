"""Unit tests for S-Log2 input chain orchestrator (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from slog2_input_chain import (  # noqa: E402
    POLICY_ID,
    load_to_working_matrix,
    run_slog2_input_chain_v01,
)
from slog2_normalize import normalize_slog2_v01  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_slog2_input_chain",
        ROOT / "tools" / "verify_slog2_input_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Slog2InputChainTests(unittest.TestCase):
    def test_published_grey18_neutral_working(self):
        data = json.loads(
            (ROOT / "tests/reference/slog2-normalize-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        grey = next(v for v in data["vectors"] if v["id"] == "published_grey18_cv347")
        result = run_slog2_input_chain_v01(grey["slog2_rgb"])
        self.assertEqual(result["policy"], POLICY_ID)
        expected = grey["scene_linear_rgb"][0]
        self.assertAlmostEqual(result["scene_linear_rgb"][0], expected, places=12)
        self.assertAlmostEqual(result["working_rgb"][0], expected, places=12)
        self.assertFalse(result["clipped_flag"])

    def test_clip_gt1_propagates_flag(self):
        data = json.loads(
            (ROOT / "tests/reference/slog2-normalize-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        clip = next(v for v in data["vectors"] if v["id"] == "clip_superwhite_code")
        result = run_slog2_input_chain_v01(clip["slog2_rgb"])
        self.assertTrue(result["clipped_flag"])

    def test_sgamut3_cine_space(self):
        data = json.loads(
            (ROOT / "tests/reference/slog2-normalize-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        grey = next(v for v in data["vectors"] if v["id"] == "published_grey18_cv347")
        result = run_slog2_input_chain_v01(
            grey["slog2_rgb"], primary_space="S-Gamut3.Cine-D65"
        )
        self.assertEqual(result["primary_space"], "S-Gamut3.Cine-D65")
        expected = grey["scene_linear_rgb"][1]
        self.assertAlmostEqual(result["working_rgb"][1], expected, places=12)

    def test_unknown_primary_space_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            load_to_working_matrix("MISSING-SPACE")
        self.assertEqual(str(ctx.exception), "unknown_primary_space")

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/slog2-input-chain-v0.1.json").read_text(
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

    def test_invalid_negative_matches_slog2(self):
        with self.assertRaises(ValueError) as ctx:
            normalize_slog2_v01([-0.01, 0.3, 0.3])
        self.assertEqual(str(ctx.exception), "invalid_slog2_signal")


if __name__ == "__main__":
    unittest.main()
