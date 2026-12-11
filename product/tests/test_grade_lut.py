"""Grade LUT bake/sample/cube-export tests; no OBS or device."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_plan import compile_grade_plan  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402
from yx_cwb_ui import grade_lut as grade_lut_module  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402
from yx_cwb_ui.grade_lut import (  # noqa: E402
    GRID_SIZES,
    bake_grade_lut,
    lut_error,
    sample_grade_lut,
    write_cube,
)


def _mild_state() -> dict:
    state = neutral_grade_state()
    state["primary"]["exposure_ev"] = 0.6
    state["primary"]["contrast"] = 1.2
    state["primary"]["saturation"] = 1.3
    state["cdl"]["slope"] = [1.1, 1.0, 0.95]
    return state


def _strong_state() -> dict:
    state = neutral_grade_state()
    state["primary"]["exposure_ev"] = 1.0
    state["primary"]["contrast"] = 1.8
    state["primary"]["saturation"] = 1.6
    state["cdl"]["slope"] = [1.4, 0.8, 0.7]
    state["cdl"]["offset"] = [-0.05, 0.0, 0.05]
    state["cdl"]["power"] = [0.8, 1.0, 1.2]
    return state


class GradeLutTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.pixels = rng.uniform(0.0, 1.0, size=(48, 52, 3))

    def test_neutral_lut_is_identity(self):
        state = neutral_grade_state()
        lut = bake_grade_lut(state, 17)
        sampled = sample_grade_lut(lut, self.pixels)
        self.assertLessEqual(float(np.abs(sampled - self.pixels).max()), 1e-6)

    def test_legacy_schema_bake_preserves_legacy_pixel_semantics(self):
        state = _mild_state()
        pixels = np.ones((1, 1, 3), dtype=np.float64)

        direct = apply_grade_array(pixels, state)
        sampled = sample_grade_lut(bake_grade_lut(state, 17), pixels)

        np.testing.assert_allclose(sampled, direct, atol=1e-6)

    def test_bake_reuses_compiled_plan(self):
        plan = compile_grade_plan(_mild_state())
        with mock.patch.object(
            grade_lut_module,
            "compile_grade_plan",
            side_effect=AssertionError("compiled plan must not be compiled again"),
        ):
            lut = bake_grade_lut(plan, 17)
        self.assertEqual(lut.shape, (17, 17, 17, 3))

    def test_error_decreases_with_grid(self):
        state = _mild_state()
        errors = [lut_error(state, self.pixels, size) for size in GRID_SIZES]
        self.assertGreaterEqual(errors[0], errors[1] - 1e-9)
        self.assertGreaterEqual(errors[1], errors[2] - 1e-9)

    def test_measured_error_bounds(self):
        mild = _mild_state()
        strong = _strong_state()
        self.assertLessEqual(lut_error(mild, self.pixels, 33), 0.025)
        self.assertLessEqual(lut_error(mild, self.pixels, 65), 0.015)
        self.assertLessEqual(lut_error(strong, self.pixels, 65), 0.06)

    def test_bake_shape_and_dtype(self):
        lut = bake_grade_lut(_mild_state(), 33)
        self.assertEqual(lut.shape, (33, 33, 33, 3))
        self.assertEqual(lut.dtype, np.float32)
        self.assertGreaterEqual(float(lut.min()), 0.0)
        self.assertLessEqual(float(lut.max()), 1.0)

    def test_rejects_bad_grid_and_shapes(self):
        with self.assertRaises(ValueError):
            bake_grade_lut(_mild_state(), 32)
        with self.assertRaises(ValueError):
            sample_grade_lut(np.zeros((4, 4, 3)), self.pixels)
        with self.assertRaises(ValueError):
            sample_grade_lut(np.zeros((2, 2, 2, 3)), np.zeros((4, 4)))
        with self.assertRaises(ValueError):
            write_cube(np.zeros((4, 4, 3)), "x.cube")

    def test_cube_export_layout(self):
        lut = bake_grade_lut(_mild_state(), 17)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "grade.cube"
            write_cube(lut, path, title="test")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[0], 'TITLE "test"')
            self.assertEqual(lines[1], "LUT_3D_SIZE 17")
            self.assertEqual(lines[2], "DOMAIN_MIN 0.0 0.0 0.0")
            self.assertEqual(lines[3], "DOMAIN_MAX 1.0 1.0 1.0")
            body = lines[4:]
            self.assertEqual(len(body), 17**3)
            first = [float(value) for value in body[0].split()]
            last = [float(value) for value in body[-1].split()]
            self.assertAlmostEqual(first[0], float(lut[0, 0, 0, 0]), places=5)
            self.assertAlmostEqual(last[2], float(lut[-1, -1, -1, 2]), places=5)


if __name__ == "__main__":
    unittest.main()
