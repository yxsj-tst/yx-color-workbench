"""Unit tests for S-Log2 → scene-linear normalization reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from slog2_normalize import (  # noqa: E402
    CUT_NORMALIZED_CODE,
    decode_slog2_rgb,
    normalize_slog2_v01,
    scene_linear_to_slog2,
    validate_slog2_rgb,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_slog2_normalize",
        ROOT / "tools" / "verify_slog2_normalize.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Slog2NormalizeTests(unittest.TestCase):
    def test_published_18_percent_grey_encode(self):
        code = scene_linear_to_slog2(0.18)
        self.assertAlmostEqual(decode_slog2_rgb([code])[0], 0.18, places=12)
        self.assertAlmostEqual(scene_linear_to_slog2(0.18), code, places=12)

    def test_sony_table_cv347_near_18_percent(self):
        code = 347 / 1023
        reflection = decode_slog2_rgb([code])[0]
        self.assertAlmostEqual(reflection, 0.1795275549071088, places=12)

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            validate_slog2_rgb([-0.01, 0.4, 0.4])

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            validate_slog2_rgb([float("nan"), 0.4, 0.4])

    def test_clip_sets_flag(self):
        result = normalize_slog2_v01([1.1, 0.4, 0.4])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["slog2_rgb_used"][0], 1.0)

    def test_knee_matches_sony_constants(self):
        linear = decode_slog2_rgb([CUT_NORMALIZED_CODE])[0]
        self.assertAlmostEqual(linear, 0.0, places=9)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/slog2-normalize-v0.1.json").read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        for vector in data["vectors"]:
            if vector.get("stage") == "working_chain":
                verifier.verify_working_chain(vector, tolerance)
            else:
                verifier.verify_decode_vector(vector, tolerance)
        verifier.verify_invalid_vectors(data.get("invalid_slog2_vectors", []))


if __name__ == "__main__":
    unittest.main()