"""S2 apply-chain tests. Never starts OBS."""

from __future__ import annotations

import copy
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import _pow_safe, apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402
from yx_cwb_s2.protocol import ProtocolError  # noqa: E402


def almost(a, b, eps=1e-6):
    return all(abs(x - y) <= eps for x, y in zip(a, b))


class ApplyTests(unittest.TestCase):
    def test_neutral_rec709_is_identity_in_unit_cube(self):
        state = neutral_grade_state()
        samples = [
            [0.0, 0.0, 0.0],
            [0.25, 0.5, 0.75],
            [1.0, 1.0, 1.0],
            [0.18, 0.18, 0.18],
        ]
        out = apply_grade_state(samples, state)
        for src, dst in zip(samples, out):
            self.assertTrue(almost(src, dst), (src, dst))

    def test_rejects_non_finite_pixels(self):
        state = neutral_grade_state()
        with self.assertRaises(ProtocolError):
            apply_grade_state([[float("nan"), 0.0, 0.0]], state)
        with self.assertRaises(ProtocolError):
            apply_grade_state([[float("inf"), 0.0, 0.0]], state)
        with self.assertRaises(ProtocolError):
            apply_grade_state([[True, 0.0, 0.0]], state)

    def test_unconfirmed_bypasses_input_shaping(self):
        state = neutral_grade_state()
        state["input"]["profile"] = "unconfirmed"
        state["input"]["gamma"] = 2.2
        state["input"]["gain"] = 1.5
        samples = [[0.25, 0.5, 0.75]]
        out = apply_grade_state(samples, state)
        self.assertTrue(almost(samples[0], out[0]))

    def test_input_gamma_gain_black_white(self):
        state = neutral_grade_state()
        state["input"]["gamma"] = 2.0
        out = apply_grade_state([[0.25, 0.25, 0.25]], state)[0]
        self.assertTrue(almost(out, [0.5, 0.5, 0.5]))

        state = neutral_grade_state()
        state["input"]["gain"] = 2.0
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)[0]
        self.assertTrue(almost(out, [0.4, 0.4, 0.4]))

        state = neutral_grade_state()
        state["input"]["black"] = 0.0
        state["input"]["white"] = 0.5
        out = apply_grade_state([[0.25, 0.25, 0.25]], state)[0]
        self.assertTrue(almost(out, [0.5, 0.5, 0.5]))

    def test_cdl_slope_offset_power_and_sat(self):
        state = neutral_grade_state()
        state["cdl"]["slope"] = [2.0, 1.0, 1.0]
        state["cdl"]["offset"] = [0.1, 0.0, 0.0]
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)[0]
        self.assertTrue(almost(out, [0.5, 0.2, 0.2]))

        state = neutral_grade_state()
        state["cdl"]["power"] = [2.0, 2.0, 2.0]
        out = apply_grade_state([[0.5, 0.5, 0.5]], state)[0]
        self.assertTrue(almost(out, [0.25, 0.25, 0.25]))

        state = neutral_grade_state()
        state["cdl"]["saturation"] = 0.0
        out = apply_grade_state([[1.0, 0.0, 0.0]], state)[0]
        y = 0.2126
        self.assertTrue(almost(out, [y, y, y]))

    def test_cdl_negative_pow_keeps_sign(self):
        self.assertAlmostEqual(_pow_safe(-0.3, 2.0), -0.09)
        state = neutral_grade_state()
        state["cdl"]["offset"] = [-0.5, 0.0, 0.0]
        state["cdl"]["power"] = [2.0, 1.0, 1.0]
        # Intermediate is negative; SDR output clamp floors to black=0.
        out = apply_grade_state([[0.2, 0.0, 0.0]], state)[0]
        self.assertTrue(almost(out, [0.0, 0.0, 0.0]))

    def test_primary_exposure_contrast_wb_sat(self):
        state = neutral_grade_state()
        state["primary"]["exposure_ev"] = 1.0
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)[0]
        self.assertTrue(almost(out, [0.4, 0.4, 0.4]))

        state = neutral_grade_state()
        state["primary"]["contrast"] = 2.0
        out = apply_grade_state([[0.25, 0.25, 0.25]], state)[0]
        self.assertTrue(almost(out, [0.0, 0.0, 0.0]))  # 0.5 + 2*(0.25-0.5)=0 → clamp

        state = neutral_grade_state()
        state["primary"]["wb_temp_offset"] = 0.5
        out = apply_grade_state([[0.4, 0.4, 0.4]], state)[0]
        self.assertTrue(almost(out, [0.6, 0.4, 0.2]))

        state = neutral_grade_state()
        state["primary"]["saturation"] = 0.0
        out = apply_grade_state([[1.0, 0.0, 0.0]], state)[0]
        y = 0.2126
        self.assertTrue(almost(out, [y, y, y]))

    def test_lut_enabled_blends_and_noop_paths(self):
        base = neutral_grade_state()
        samples = [[0.25, 0.25, 0.25]]
        identity = apply_grade_state(samples, base)[0]

        full = copy.deepcopy(base)
        full["lut"]["enabled"] = True
        full["lut"]["intensity"] = 1.0
        looked = apply_grade_state(samples, full)[0]
        expected = [0.5 + 0.92 * (0.25 - 0.5)] * 3
        self.assertTrue(almost(looked, expected))
        self.assertFalse(almost(looked, identity))

        half = copy.deepcopy(base)
        half["lut"]["enabled"] = True
        half["lut"]["intensity"] = 0.5
        mid = apply_grade_state(samples, half)[0]
        expected_mid = [0.5 * identity[i] + 0.5 * looked[i] for i in range(3)]
        self.assertTrue(almost(mid, expected_mid))

        disabled = copy.deepcopy(full)
        disabled["lut"]["enabled"] = False
        zero = copy.deepcopy(full)
        zero["lut"]["intensity"] = 0.0
        self.assertEqual(apply_grade_state(samples, disabled), [identity])
        self.assertEqual(apply_grade_state(samples, zero), [identity])

    def test_pipeline_order_input_before_cdl(self):
        # gain then CDL offset differs from offset then gain.
        state = neutral_grade_state()
        state["input"]["gain"] = 2.0
        state["cdl"]["offset"] = [0.1, 0.0, 0.0]
        out = apply_grade_state([[0.2, 0.0, 0.0]], state)[0]
        # gain first: 0.4 + 0.1 = 0.5
        self.assertTrue(almost(out, [0.5, 0.0, 0.0]))

    def test_output_clamp_and_softclip_stay_in_range(self):
        state = neutral_grade_state()
        state["primary"]["exposure_ev"] = 3.0
        state["output"]["black"] = 0.05
        state["output"]["white"] = 0.9
        state["output"]["softclip"] = 0.0
        out = apply_grade_state([[0.8, 0.8, 0.8]], state)[0]
        self.assertTrue(all(0.05 <= c <= 0.9 for c in out))

        soft = copy.deepcopy(state)
        soft["output"]["softclip"] = 0.1
        soft["primary"]["exposure_ev"] = 8.0
        soft_out = apply_grade_state([[1.0, 0.0, 0.0]], soft)[0]
        self.assertTrue(all(0.05 <= c <= 0.9 for c in soft_out))
        self.assertTrue(all(0.0 <= c <= 1.0 for c in soft_out))
        self.assertLessEqual(soft_out[0], 0.9 + 1e-12)

        # Low side: pull below black then softclip/clamp.
        low = neutral_grade_state()
        low["cdl"]["offset"] = [-1.0, -1.0, -1.0]
        low["output"]["black"] = 0.1
        low["output"]["white"] = 1.0
        low["output"]["softclip"] = 0.05
        low_out = apply_grade_state([[0.0, 0.0, 0.0]], low)[0]
        self.assertTrue(all(c >= 0.1 - 1e-12 for c in low_out))
        self.assertTrue(all(c >= 0.0 for c in low_out))

    def test_softclip_knee_differs_from_hard_clamp(self):
        hard = neutral_grade_state()
        soft = neutral_grade_state()
        soft["output"]["softclip"] = 0.2
        # 0.85 is inside the high knee (1.0-0.2, 1.0); soft must change it.
        sample = [[0.85, 0.85, 0.85]]
        hard_out = apply_grade_state(sample, hard)[0]
        soft_out = apply_grade_state(sample, soft)[0]
        self.assertTrue(almost(hard_out, [0.85, 0.85, 0.85]))
        self.assertLess(soft_out[0], hard_out[0] - 1e-6)
        self.assertGreater(soft_out[0], 0.8)
        self.assertLessEqual(soft_out[0], 1.0)

    def test_extreme_legal_state_does_not_overflow(self):
        # Without _finite_work this legal combo OverflowError'd / NaN'd on CPython.
        state = neutral_grade_state()
        state["input"]["black"] = 0.0
        state["input"]["white"] = 1e-9
        state["input"]["gamma"] = 0.1
        state["cdl"]["power"] = [8.0, 1.0, 1.0]
        out = apply_grade_state([[1.0, 1.0, 1.0]], state)[0]
        self.assertTrue(all(math.isfinite(c) for c in out))
        self.assertTrue(almost(out, [1.0, 1.0, 1.0]))

        # Without OverflowError catch in _pow_safe, white=1e-300 overflows.
        tiny = neutral_grade_state()
        tiny["input"]["black"] = 0.0
        tiny["input"]["white"] = 1e-300
        tiny["input"]["gamma"] = 0.1
        tiny_out = apply_grade_state([[1.0, 1.0, 1.0]], tiny)[0]
        self.assertTrue(all(math.isfinite(c) for c in tiny_out))
        self.assertTrue(almost(tiny_out, [1.0, 1.0, 1.0]))

    def test_softclip_low_knee_differs_from_hard_clamp(self):
        hard = neutral_grade_state()
        soft = neutral_grade_state()
        soft["output"]["black"] = 0.0
        soft["output"]["softclip"] = 0.2
        sample = [[0.15, 0.15, 0.15]]
        hard_out = apply_grade_state(sample, hard)[0]
        soft_out = apply_grade_state(sample, soft)[0]
        self.assertTrue(almost(hard_out, [0.15, 0.15, 0.15]))
        self.assertGreater(soft_out[0], hard_out[0] + 1e-6)
        self.assertLess(soft_out[0], 0.2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
