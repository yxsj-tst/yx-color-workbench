"""Unit tests for S-Cinetone look identity reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from scinetone_look import (  # noqa: E402
    POLICY_ID,
    WORKING_DOMAIN_STATUS,
    apply_scinetone_look_v01,
    validate_scinetone_rgb,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_scinetone_look",
        ROOT / "tools" / "verify_scinetone_look.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ScinetoneLookTests(unittest.TestCase):
    def test_identity_mid_gray(self):
        result = apply_scinetone_look_v01([0.18, 0.18, 0.18])
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["look_rgb"], [0.18, 0.18, 0.18])
        self.assertFalse(result["clipped_flag"])
        self.assertFalse(result["scene_linear_decode"])
        self.assertEqual(result["working_domain"], WORKING_DOMAIN_STATUS)

    def test_rejects_negative(self):
        with self.assertRaises(ValueError) as ctx:
            validate_scinetone_rgb([-0.01, 0.4, 0.4])
        self.assertEqual(str(ctx.exception), "invalid_scinetone_signal")

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            validate_scinetone_rgb([float("nan"), 0.4, 0.4])

    def test_rejects_inf(self):
        with self.assertRaises(ValueError):
            validate_scinetone_rgb([float("inf"), 0.4, 0.4])

    def test_clip_sets_flag(self):
        result = apply_scinetone_look_v01([1.15, 0.18, 0.18])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["look_rgb"], [1.0, 0.18, 0.18])

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/scinetone-look-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        for vector in data["vectors"]:
            verifier.verify_vector(vector, tolerance)
        verifier.verify_invalid_vectors(data.get("invalid_scinetone_vectors", []))


if __name__ == "__main__":
    unittest.main()