"""S2 apply-chain tests. Never starts OBS."""

from __future__ import annotations

import copy
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402


def almost(a, b, eps=1e-6):
    return all(abs(x - y) <= eps for x, y in zip(a, b))


class ApplyTests(unittest.TestCase):
    def test_neutral_rec709_is_identity(self):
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

    def test_unconfirmed_bypasses_input_shaping(self):
        state = neutral_grade_state()
        state["input"]["profile"] = "unconfirmed"
        state["input"]["gamma"] = 2.2
        state["input"]["gain"] = 1.5
        samples = [[0.25, 0.5, 0.75]]
        out = apply_grade_state(samples, state)
        self.assertTrue(almost(samples[0], out[0]))

    def test_cdl_slope_offset_power(self):
        state = neutral_grade_state()
        state["cdl"]["slope"] = [2.0, 1.0, 1.0]
        state["cdl"]["offset"] = [0.1, 0.0, 0.0]
        state["cdl"]["power"] = [1.0, 1.0, 1.0]
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)[0]
        self.assertTrue(almost(out, [0.5, 0.2, 0.2]))

        state = neutral_grade_state()
        state["cdl"]["power"] = [2.0, 2.0, 2.0]
        out = apply_grade_state([[0.5, 0.5, 0.5]], state)[0]
        self.assertTrue(almost(out, [0.25, 0.25, 0.25]))

    def test_exposure_doubles(self):
        state = neutral_grade_state()
        state["primary"]["exposure_ev"] = 1.0
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)[0]
        self.assertTrue(almost(out, [0.4, 0.4, 0.4]))

    def test_lut_disabled_or_zero_intensity_noop(self):
        base = neutral_grade_state()
        base["primary"]["exposure_ev"] = 0.5
        samples = [[0.3, 0.4, 0.5]]
        reference = apply_grade_state(samples, base)
        disabled = copy.deepcopy(base)
        disabled["lut"]["enabled"] = False
        disabled["lut"]["intensity"] = 1.0
        zero = copy.deepcopy(base)
        zero["lut"]["enabled"] = True
        zero["lut"]["intensity"] = 0.0
        self.assertEqual(apply_grade_state(samples, disabled), reference)
        self.assertEqual(apply_grade_state(samples, zero), reference)

    def test_output_clamp_and_softclip_bounds(self):
        state = neutral_grade_state()
        state["primary"]["exposure_ev"] = 3.0
        state["output"]["black"] = 0.05
        state["output"]["white"] = 0.9
        state["output"]["softclip"] = 0.0
        out = apply_grade_state([[0.8, 0.8, 0.8]], state)[0]
        self.assertTrue(all(0.05 <= c <= 0.9 for c in out))

        soft = copy.deepcopy(state)
        soft["output"]["softclip"] = 0.1
        soft_out = apply_grade_state([[0.8, 0.8, 0.8]], soft)[0]
        self.assertTrue(all(c <= 1.0 + 1e-9 for c in soft_out))
        self.assertTrue(all(math.isfinite(c) for c in soft_out))


if __name__ == "__main__":
    unittest.main(verbosity=2)
