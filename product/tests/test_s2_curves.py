"""Monotone cubic curves: control points, no overshoot, numpy parity."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.curve import curve_tangents, curve_value  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state_v2  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402

CURVE = [[0.0, 0.0], [0.2, 0.5], [0.5, 0.55], [0.8, 0.2], [1.0, 1.0]]


class MonotoneCurveTests(unittest.TestCase):
    def test_control_points_are_exact(self):
        for x, y in CURVE:
            self.assertAlmostEqual(curve_value(CURVE, x), y, places=12)

    def test_identity_curve_is_identity(self):
        for value in (0.0, 0.1, 0.33, 0.5, 0.87, 1.0):
            self.assertAlmostEqual(curve_value([[0.0, 0.0], [1.0, 1.0]], value), value, places=12)

    def test_no_overshoot_between_points(self):
        for index in range(len(CURVE) - 1):
            x0, y0 = CURVE[index]
            x1, y1 = CURVE[index + 1]
            low, high = min(y0, y1), max(y0, y1)
            for step in range(1, 200):
                x = x0 + (x1 - x0) * step / 200.0
                value = curve_value(CURVE, x)
                self.assertGreaterEqual(value, low - 1e-12)
                self.assertLessEqual(value, high + 1e-12)

    def test_flat_segment_stays_flat(self):
        points = [[0.0, 0.0], [0.4, 0.5], [0.6, 0.5], [1.0, 1.0]]
        for step in range(0, 21):
            x = 0.4 + 0.2 * step / 20.0
            self.assertAlmostEqual(curve_value(points, x), 0.5, places=12)

    def test_tangents_are_finite(self):
        for tangent in curve_tangents(CURVE):
            self.assertTrue(np.isfinite(tangent))

    def test_numpy_matches_pure_curve(self):
        rng = np.random.default_rng(41)
        pixels = rng.uniform(0.0, 1.0, size=(7, 6, 3))
        state = neutral_grade_state_v2()
        state["curve"]["master"] = [list(point) for point in CURVE]
        state["curve"]["g"] = [[0.0, 0.0], [0.5, 0.7], [1.0, 1.0]]
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-12
        )


if __name__ == "__main__":
    unittest.main()
