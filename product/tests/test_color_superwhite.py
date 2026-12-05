"""Unit tests for color-superwhite/v0 policy (synthetic CPU only)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from color_superwhite import (  # noqa: E402
    POLICY_ID,
    is_colored_superwhite,
    pipeline_color_superwhite_v0,
    validate_hlg_rgb,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_color_superwhite",
        ROOT / "tools" / "verify_color_superwhite.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ColorSuperwhiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(
            (ROOT / "tests/reference/color-superwhite-v0.json").read_text(encoding="utf-8")
        )

    def test_policy_id(self):
        result = pipeline_color_superwhite_v0([1.1, 0.0, 0.0], self.profile)
        self.assertEqual(result["policy"], POLICY_ID)

    def test_colored_superwhite_detection(self):
        self.assertTrue(is_colored_superwhite([1.1, 0.0, 0.0]))
        self.assertFalse(is_colored_superwhite([1.1, 1.1, 1.1]))
        self.assertFalse(is_colored_superwhite([0.5, 0.75, 1.0]))

    def test_reject_invalid_hlg(self):
        with self.assertRaises(ValueError):
            validate_hlg_rgb([-0.1, 0.5, 0.5])
        with self.assertRaises(ValueError):
            validate_hlg_rgb([0.5, float("nan"), 0.5])

    def test_fixed_vectors_verifier(self):
        verifier = _load_verifier()
        tolerance = self.profile["tolerance_max_abs"]
        for vector in self.profile["vectors"]:
            verifier.verify_vector(vector, self.profile, tolerance)


if __name__ == "__main__":
    unittest.main()