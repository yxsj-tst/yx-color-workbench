"""Color wheel and scope tests. Offscreen Qt; no OBS or device."""

from __future__ import annotations

import math
import os
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

os.environ["YX_CWB_UI_OFFSCREEN"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from yx_cwb_ui.app import create_app  # noqa: E402
from yx_cwb_ui.color_wheel import WheelPanel, _hue_rgb  # noqa: E402
from yx_cwb_ui.scopes import (  # noqa: E402
    vectorscope_image,
    vectorscope_rgb,
    waveform_image,
    waveform_rgb,
)


class WheelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_color_scopes"])

    def test_hue_direction_is_mean_zero(self):
        for x, y in ((1.0, 0.0), (-0.5, 0.5), (0.0, -0.8)):
            red, green, blue = _hue_rgb(x, y)
            self.assertAlmostEqual(red + green + blue, 0.0, places=9)
            self.assertGreater(max(abs(red), abs(green), abs(blue)), 0.2)

    def test_neutral_panel_values(self):
        panel = WheelPanel()
        for key in ("offset", "power", "slope"):
            values = panel.values_for(key)
            neutral = 0.0 if key == "offset" else 1.0
            for value in values:
                self.assertAlmostEqual(value, neutral, places=9)

    def test_luma_slider_moves_all_channels(self):
        panel = WheelPanel()
        panel.lumas["offset"].setValue(50)
        red, green, blue = panel.values_for("offset")
        for value in (red, green, blue):
            self.assertAlmostEqual(value, 0.1, places=6)

    def test_set_value_stays_inside_disc(self):
        panel = WheelPanel()
        panel.set_value("slope", [1.4, 0.8, 1.0])
        x, y = panel.wheels["slope"].position()
        self.assertLessEqual(math.hypot(x, y), 1.0 + 1e-9)
        self.assertEqual(len(panel.values_for("slope")), 3)


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_scopes"])

    def test_waveform_shape_and_range(self):
        rng = np.random.default_rng(2)
        pixels = rng.uniform(0.0, 1.0, size=(40, 60, 3))
        grid = waveform_rgb(pixels, width=64, height=32)
        self.assertEqual(grid.shape, (32, 64))
        self.assertLessEqual(float(grid.max()), 1.0)
        self.assertGreaterEqual(float(grid.min()), 0.0)
        self.assertFalse(waveform_image(pixels).isNull())

    def test_vectorscope_shape_and_range(self):
        rng = np.random.default_rng(3)
        pixels = rng.uniform(0.0, 1.0, size=(24, 24, 3))
        grid = vectorscope_rgb(pixels, size=48)
        self.assertEqual(grid.shape, (48, 48))
        self.assertLessEqual(float(grid.max()), 1.0)
        self.assertFalse(vectorscope_image(pixels).isNull())

    def test_gray_frame_sits_near_center(self):
        pixels = np.full((16, 16, 3), 0.5)
        grid = vectorscope_rgb(pixels, size=64)
        row, column = np.unravel_index(int(np.argmax(grid)), grid.shape)
        self.assertAlmostEqual(column / 63.0, 0.5, delta=0.05)
        self.assertAlmostEqual(row / 63.0, 0.5, delta=0.05)


if __name__ == "__main__":
    unittest.main()
