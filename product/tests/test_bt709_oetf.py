"""Unit tests for BT.709 OETF reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from bt709_oetf import (  # noqa: E402
    LINEAR_BREAK,
    V_CUT,
    bt709_signal_to_scene_linear,
    decode_bt709_v01,
    encode_bt709_v01,
    scene_linear_to_bt709_signal,
    validate_bt709_rgb,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_bt709_oetf",
        ROOT / "tools" / "verify_bt709_oetf.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Bt709OetfTests(unittest.TestCase):
    def test_18_percent_grey_round_trip(self):
        signal = scene_linear_to_bt709_signal(0.18)
        linear = bt709_signal_to_scene_linear(signal)
        self.assertAlmostEqual(linear, 0.18, places=12)
        self.assertAlmostEqual(scene_linear_to_bt709_signal(0.18), signal, places=12)

    def test_breakpoint_encode_uses_power_branch(self):
        signal = scene_linear_to_bt709_signal(LINEAR_BREAK)
        self.assertAlmostEqual(signal, 0.08124794403514046, places=12)
        left = scene_linear_to_bt709_signal(LINEAR_BREAK - 1e-8)
        self.assertLess(left, V_CUT)

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            validate_bt709_rgb([-0.01, 0.4, 0.4])

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            validate_bt709_rgb([float("nan"), 0.4, 0.4])

    def test_clip_decode_sets_flag(self):
        result = decode_bt709_v01([1.1, 0.4, 0.4])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["bt709_signal_rgb_used"][0], 1.0)

    def test_clip_encode_sets_flag(self):
        result = encode_bt709_v01([1.2, 0.18, 0.18])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["scene_linear_rgb_used"][0], 1.0)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/bt709-oetf-v0.1.json").read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        for vector in data["vectors"]:
            stage = vector.get("stage", "decode")
            if stage == "working_chain":
                verifier.verify_working_chain(vector, tolerance)
            elif stage == "encode":
                verifier.verify_encode_vector(vector, tolerance)
            else:
                verifier.verify_decode_vector(vector, tolerance)
        verifier.verify_invalid_vectors(data.get("invalid_bt709_vectors", []))


if __name__ == "__main__":
    unittest.main()