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
from yx_cwb_ui.grade_render import qimage_to_array  # noqa: E402
from yx_cwb_ui.scopes import (  # noqa: E402
    false_color_image,
    parade_image,
    parade_rgb,
    vectorscope_image,
    vectorscope_rgb,
    waveform_image,
    waveform_ire_range,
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


    def test_global_wheel_signal(self):
        panel = WheelPanel()
        received = []
        panel.global_changed.connect(lambda x, y: received.append((x, y)))
        panel.set_global(0.25, -0.4)
        panel._emit_global()
        self.assertEqual(len(received), 1)
        self.assertAlmostEqual(received[0][0], 0.25, places=6)
        self.assertAlmostEqual(received[0][1], -0.4, places=6)

    def test_waveform_ire_range(self):
        values = waveform_ire_range(
            np.array([[[1.0, 1.0, 1.0], [0.0, 0.0, 0.0]]])
        )
        self.assertAlmostEqual(values["white_ire"], 109.13, places=1)
        self.assertAlmostEqual(values["black_ire"], -7.31, places=1)
        clipped = waveform_ire_range(
            np.array([[[2.0, 2.0, 2.0], [-1.0, -1.0, -1.0]]])
        )
        self.assertAlmostEqual(clipped["white_ire"], 109.13, places=1)
        self.assertAlmostEqual(clipped["black_ire"], -7.31, places=1)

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


class ParadeAndFalseColorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_scope_parade"])

    def test_parade_layout(self):
        rng = np.random.default_rng(3)
        rgb = rng.uniform(0.0, 1.0, size=(40, 60, 3))
        grid = parade_rgb(rgb, width=80, height=64)
        self.assertEqual(grid.shape, (64, 3, 80))
        image = parade_image(rgb, width=80, height=64)
        self.assertEqual(qimage_to_array(image).shape, (64, 240, 3))

    def test_parade_red_panel_follows_red(self):
        dark = np.zeros((32, 64, 3))
        bright = np.zeros((32, 64, 3))
        bright[..., 0] = 1.0
        dark_grid = parade_rgb(dark, width=64, height=32)
        bright_grid = parade_rgb(bright, width=64, height=32)
        dark_row = int(np.argmax(dark_grid[:, 0, :].sum(axis=1)))
        bright_row = int(np.argmax(bright_grid[:, 0, :].sum(axis=1)))
        self.assertGreater(bright_row, dark_row)
        self.assertEqual(int(np.argmax(bright_grid[:, 1, :].sum(axis=1))), 0)

    def test_false_color_legend_on_full_size(self):
        image = false_color_image(np.zeros((180, 320, 3)))
        values = qimage_to_array(image)
        self.assertEqual(values.shape, (180, 320, 3))
        self.assertGreater(values[0, 0, 2], values[0, 0, 0])
        top = 180 - 22
        self.assertLess(float(values[top + 2, 1].sum()), 1.0)

    def test_false_color_bands(self):
        pixels = np.array([[[0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.18, 0.18, 0.18]]])
        out = qimage_to_array(false_color_image(pixels))
        self.assertGreater(out[0, 0, 2], out[0, 0, 0])
        np.testing.assert_allclose(out[0, 1], [1.0, 1.0, 1.0], atol=1e-6)
        self.assertGreater(out[0, 2, 1], out[0, 2, 0])


if __name__ == "__main__":
    unittest.main()
