"""S-Log3 input transform tests: published curve, gamut matrix and parity."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "tools"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    ProtocolError,
    neutral_grade_state_v1,
    validate_grade_state,
)
from yx_cwb_s2.input_transforms import (  # noqa: E402
    S_GAMUT3_CINE_TO_BT709,
    S_GAMUT_TO_BT709,
    slog2_to_rec709_display,
    slog2_to_scene_linear,
    scene_linear_to_bt709,
    slog3_18_percent_code,
    slog3_to_rec709_display,
    slog3_to_scene_linear,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402
from slog2_normalize import (  # noqa: E402
    scene_linear_to_slog2,
    slog2_to_scene_linear as reference_decode_slog2,
)
from slog3_normalize import slog3_to_scene_linear as reference_decode  # noqa: E402

REFERENCE = ROOT / "tests/reference/working-domain-vectors.json"


def _invert(matrix):
    a, b, c = matrix[0]
    d, e, f = matrix[1]
    g, h, i = matrix[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [
        [(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
        [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
        [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det],
    ]


def _matmul(left, right):
    return [
        [sum(left[row][k] * right[k][col] for k in range(3)) for col in range(3)]
        for row in range(3)
    ]


class SLog3CurveTests(unittest.TestCase):
    def test_18_percent_gray_roundtrip(self):
        code = slog3_18_percent_code()
        self.assertAlmostEqual(code, 0.41055718475073314, places=9)
        self.assertAlmostEqual(slog3_to_scene_linear(code), 0.18, places=6)

    def test_decode_matches_existing_reference_tool(self):
        for code in (0.0, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0):
            self.assertAlmostEqual(
                slog3_to_scene_linear(code), reference_decode(code), places=12
            )

    def test_bt709_oetf_endpoints(self):
        self.assertAlmostEqual(scene_linear_to_bt709(0.0), 0.0)
        self.assertAlmostEqual(scene_linear_to_bt709(0.0179), 4.5 * 0.0179, places=12)
        self.assertAlmostEqual(
            scene_linear_to_bt709(0.018), 1.099 * 0.018**0.45 - 0.099, places=12
        )
        self.assertAlmostEqual(scene_linear_to_bt709(1.0), 1.0, places=9)

    def test_black_code_maps_to_display_black(self):
        self.assertEqual(slog3_to_rec709_display([0.0, 0.0, 0.0]), [0.0, 0.0, 0.0])

    def test_neutral_gray_stays_neutral(self):
        code = slog3_18_percent_code()
        display = slog3_to_rec709_display([code, code, code])
        self.assertAlmostEqual(display[0], display[1], places=9)
        self.assertAlmostEqual(display[1], display[2], places=9)
        self.assertAlmostEqual(display[0], scene_linear_to_bt709(0.18), places=6)

    def test_white_maps_to_white(self):
        for row in S_GAMUT3_CINE_TO_BT709:
            self.assertAlmostEqual(sum(row), 1.0, places=9)

    def test_matrix_matches_reference_composition(self):
        vectors = json.loads(REFERENCE.read_text(encoding="utf-8"))["spaces"]
        to_2020_709 = vectors["BT.709-D65"]["to_working_matrix"]
        to_2020_cine = vectors["S-Gamut3.Cine-D65"]["to_working_matrix"]
        composed = _matmul(_invert(to_2020_709), to_2020_cine)
        for row in range(3):
            for col in range(3):
                self.assertAlmostEqual(
                    S_GAMUT3_CINE_TO_BT709[row][col], composed[row][col], places=9
                )


class SLog3StateTests(unittest.TestCase):
    def _state(self, profile: str = "slog3_sgamut3_cine") -> dict:
        state = neutral_grade_state_v1()
        state["input"]["profile"] = profile
        return validate_grade_state(state)

    def test_profiles_accepted(self):
        for profile in (
            "unconfirmed",
            "rec709_sdr",
            "slog2_sgamut",
            "slog3_sgamut3_cine",
            "hlg_bt2100",
            "s_cinetone_look",
        ):
            with self.subTest(profile=profile):
                self.assertEqual(self._state(profile)["input"]["profile"], profile)
        with self.assertRaises(ProtocolError):
            self._state("hlg_guess")

    def test_neutral_slog3_grade_produces_display_gray(self):
        state = self._state()
        code = slog3_18_percent_code()
        out = apply_grade_state([[code, code, code]], state)
        expected = scene_linear_to_bt709(0.18)
        for channel in range(3):
            self.assertAlmostEqual(out[0][channel], expected, places=6)

    def test_s_cinetone_look_is_bypass(self):
        state = self._state("s_cinetone_look")
        out = apply_grade_state([[0.2, 0.4, 0.6]], state)
        for channel, value in enumerate((0.2, 0.4, 0.6)):
            self.assertAlmostEqual(out[0][channel], value, places=9)

    def test_numpy_parity_for_slog3(self):
        rng = np.random.default_rng(12)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = neutral_grade_state_v1()
        state["input"]["profile"] = "slog3_sgamut3_cine"
        state["primary"]["exposure_ev"] = 0.3
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-9
        )


class SLog2CurveTests(unittest.TestCase):
    def test_decode_matches_existing_reference_tool(self):
        for code in (0.0, 0.05, 0.1, 0.2, 0.32, 0.5, 0.8, 0.95, 1.0):
            self.assertAlmostEqual(
                slog2_to_scene_linear(code), reference_decode_slog2(code), places=12
            )

    def test_18_percent_roundtrip(self):
        code = scene_linear_to_slog2(0.18)
        self.assertAlmostEqual(slog2_to_scene_linear(code), 0.18, places=9)

    def test_neutral_gray_stays_neutral(self):
        code = scene_linear_to_slog2(0.18)
        display = slog2_to_rec709_display([code, code, code])
        self.assertAlmostEqual(display[0], display[1], places=9)
        self.assertAlmostEqual(display[1], display[2], places=9)
        self.assertAlmostEqual(display[0], scene_linear_to_bt709(0.18), places=6)

    def test_s_gamut_white_maps_to_white(self):
        for row in S_GAMUT_TO_BT709:
            self.assertAlmostEqual(sum(row), 1.0, places=9)

    def test_numpy_parity_for_slog2(self):
        rng = np.random.default_rng(13)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = neutral_grade_state_v1()
        state["input"]["profile"] = "slog2_sgamut"
        state["primary"]["contrast"] = 1.1
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-9
        )


if __name__ == "__main__":
    unittest.main()
