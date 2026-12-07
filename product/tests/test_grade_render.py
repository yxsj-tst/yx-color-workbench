"""Grade render fast-path equivalence tests. Offscreen Qt; never starts OBS."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

os.environ["YX_CWB_UI_OFFSCREEN"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    neutral_grade_state,
    neutral_grade_state_v1,
    neutral_grade_state_v2,
    neutral_grade_state_v3,
    neutral_grade_state_v4,
    neutral_grade_state_v5,
    neutral_grade_state_v6,
    neutral_grade_state_v7,
    neutral_grade_state_v8,
    neutral_grade_state_v9,
    neutral_grade_state_v10,
    neutral_grade_state_v11,
    neutral_grade_state_v12,
    neutral_grade_state_v13,
    neutral_grade_state_v14,
    neutral_grade_state_v15,
    neutral_grade_state_v16,
)
from yx_cwb_ui.grade_render import (  # noqa: E402
    apply_grade_array,
    array_to_qimage,
    luma_histogram,
    neutral_check,
    preview_scale,
    qimage_to_array,
    reference_apply,
    render_qimage,
)


def _random_state(rng: np.random.Generator) -> dict:
    state = neutral_grade_state()
    state["input"].update(
        {
            "black": float(rng.uniform(0.0, 0.2)),
            "white": float(rng.uniform(0.8, 1.0)),
            "gamma": float(rng.uniform(0.5, 2.0)),
            "gain": float(rng.uniform(0.5, 2.0)),
        }
    )
    state["primary"].update(
        {
            "exposure_ev": float(rng.uniform(-2.0, 2.0)),
            "wb_temp_offset": float(rng.uniform(-0.3, 0.3)),
            "contrast": float(rng.uniform(0.5, 2.0)),
            "saturation": float(rng.uniform(0.0, 2.0)),
        }
    )
    state["cdl"].update(
        {
            "slope": [float(rng.uniform(0.5, 1.5)) for _ in range(3)],
            "offset": [float(rng.uniform(-0.1, 0.1)) for _ in range(3)],
            "power": [float(rng.uniform(0.5, 2.0)) for _ in range(3)],
            "saturation": float(rng.uniform(0.0, 2.0)),
        }
    )
    state["lut"].update(
        {
            "enabled": bool(rng.integers(0, 2)),
            "intensity": float(rng.uniform(0.0, 1.0)),
        }
    )
    state["output"].update(
        {
            "black": float(rng.uniform(0.0, 0.1)),
            "white": float(rng.uniform(0.9, 1.0)),
            "softclip": float(rng.uniform(0.0, 0.2)),
        }
    )
    return state


class GradeRenderTests(unittest.TestCase):
    def test_all_supported_neutral_schemas_are_identity(self):
        factories = (
            neutral_grade_state,
            neutral_grade_state_v1,
            neutral_grade_state_v2,
            neutral_grade_state_v3,
            neutral_grade_state_v4,
            neutral_grade_state_v5,
            neutral_grade_state_v6,
            neutral_grade_state_v7,
            neutral_grade_state_v8,
            neutral_grade_state_v9,
            neutral_grade_state_v10,
            neutral_grade_state_v11,
            neutral_grade_state_v12,
            neutral_grade_state_v13,
            neutral_grade_state_v14,
            neutral_grade_state_v15,
            neutral_grade_state_v16,
        )
        for factory in factories:
            with self.subTest(schema=factory.__name__):
                self.assertTrue(neutral_check(factory()))

    def test_fast_path_matches_reference_on_random_states(self):
        rng = np.random.default_rng(20261205)
        pixels = rng.uniform(-0.2, 1.2, size=(37, 41, 3))
        for _ in range(12):
            state = _random_state(rng)
            expected = reference_apply(pixels, state)
            actual = apply_grade_array(pixels, state)
            np.testing.assert_allclose(actual, expected, rtol=0.0, atol=1e-9)

    def test_luma_histogram(self):
        rng = np.random.default_rng(5)
        pixels = rng.uniform(0.0, 1.0, size=(24, 32, 3))
        counts = luma_histogram(pixels, bins=64)
        self.assertEqual(counts.shape, (64,))
        self.assertAlmostEqual(float(counts.max()), 1.0)
        self.assertTrue((counts >= 0).all())
        flat = np.full((8, 8, 3), 0.5)
        flat_counts = luma_histogram(flat, bins=16)
        self.assertEqual(int(np.argmax(flat_counts)), 8)

    def test_ndarray_neutral_state_is_identity(self):
        rng = np.random.default_rng(7)
        pixels = rng.uniform(0.0, 1.0, size=(9, 11, 3))
        state = neutral_grade_state()
        self.assertTrue(neutral_check(state))
        np.testing.assert_allclose(apply_grade_array(pixels, state), pixels, atol=1e-9)

    def test_qimage_round_trip(self):
        rng = np.random.default_rng(11)
        data = rng.integers(0, 256, size=(13, 17, 3), dtype=np.uint8)
        image = array_to_qimage(data.astype(np.float64) / 255.0)
        restored = qimage_to_array(image)
        np.testing.assert_allclose(restored, data / 255.0, atol=1e-9)

    def test_render_modes(self):
        rng = np.random.default_rng(3)
        data = rng.integers(0, 256, size=(8, 8, 3), dtype=np.uint8).astype(np.float64) / 255.0
        image = array_to_qimage(data)
        state = neutral_grade_state()
        state["primary"]["exposure_ev"] = 1.0
        raw = render_qimage(image, state, mode="raw")
        graded = render_qimage(image, state, mode="graded")
        np.testing.assert_allclose(qimage_to_array(raw), data, atol=1e-9)
        self.assertGreater(qimage_to_array(graded).mean(), data.mean())
        with self.assertRaises(ValueError):
            render_qimage(image, state, mode="other")

    def test_preview_scale_keeps_aspect(self):
        image = QImage(1600, 900, QImage.Format.Format_RGB888)
        image.fill(0)
        scaled = preview_scale(image, max_edge=800)
        self.assertLessEqual(max(scaled.width(), scaled.height()), 800)
        self.assertAlmostEqual(scaled.width() / scaled.height(), 1600 / 900, places=2)
        self.assertEqual(preview_scale(image, 2000).size(), image.size())

    def test_rejects_invalid_inputs(self):
        state = neutral_grade_state()
        with self.assertRaises(ValueError):
            apply_grade_array(np.zeros((4, 4), dtype=np.float64), state)
        with self.assertRaises(ValueError):
            apply_grade_array(np.full((4, 4, 3), np.nan), state)
        broken = dict(state)
        broken["primary"] = dict(state["primary"])
        broken["primary"]["contrast"] = 0.0
        with self.assertRaises(Exception):
            apply_grade_array(np.zeros((4, 4, 3)), broken)

    def test_null_qimage_rejected(self):
        with self.assertRaises(ValueError):
            qimage_to_array(QImage())


if __name__ == "__main__":
    unittest.main()
