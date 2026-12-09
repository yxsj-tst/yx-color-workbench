"""grade_state v1: curves, LUT reference and the v0 upgrade path."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA,
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    ProtocolError,
    content_hash,
    neutral_grade_state,
    neutral_grade_state_v1,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_lut import bake_grade_lut, lut_error  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _identity_lut(size: int = 17) -> dict:
    data = []
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                scale = size - 1
                data.append([red / scale, green / scale, blue / scale])
    return {"size": size, "data": data}


def _swap_red_blue_lut(size: int = 17) -> dict:
    data = []
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                scale = size - 1
                data.append([blue / scale, green / scale, red / scale])
    return {"size": size, "data": data}


class GradeStateV1Tests(unittest.TestCase):
    def test_neutral_v1_hash_stable_and_distinct_from_v0(self):
        state = neutral_grade_state_v1(revision=2)
        out = validate_grade_state(state)
        self.assertEqual(out["schema"], SCHEMA_V1)
        self.assertEqual(content_hash(state), content_hash(neutral_grade_state_v1(revision=9)))
        self.assertNotEqual(content_hash(state), content_hash(neutral_grade_state()))

    def test_hash_changes_with_curve_and_lut_reference(self):
        base = content_hash(neutral_grade_state_v1())
        curved = neutral_grade_state_v1()
        curved["curve"]["master"] = [[0.0, 0.0], [0.5, 0.4], [1.0, 1.0]]
        self.assertNotEqual(content_hash(curved), base)
        lutted = neutral_grade_state_v1()
        lutted["lut"].update(
            {"enabled": True, "intensity": 1.0, "name": "look.cube", "sha256": "a" * 64, "size": 33}
        )
        self.assertNotEqual(content_hash(lutted), base)

    def test_upgrade_v0_to_current_is_identity(self):
        v0 = neutral_grade_state(revision=5)
        v0["primary"]["exposure_ev"] = 0.5
        upgraded = upgrade_grade_state(v0)
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(upgraded["secondaries"], [])
        self.assertEqual(upgraded["revision"], 5)
        self.assertEqual(upgraded["primary"]["exposure_ev"], 0.5)
        self.assertEqual(upgraded["curve"]["master"], [[0.0, 0.0], [1.0, 1.0]])
        self.assertEqual(
            upgraded["lut"],
            {
                "enabled": False,
                "intensity": 0.0,
                "name": "",
                "sha256": "",
                "size": 0,
                "domain_min": [0.0, 0.0, 0.0],
                "domain_max": [1.0, 1.0, 1.0],
            },
        )

    def test_upgrade_rejects_enabled_v0_placeholder_lut(self):
        v0 = neutral_grade_state()
        v0["lut"] = {"enabled": True, "intensity": 0.5}
        with self.assertRaises(ProtocolError):
            upgrade_grade_state(v0)

    def test_rejects_bad_curves(self):
        cases = [
            lambda s: s["curve"].__setitem__("master", [[0.0, 0.0], [0.8, 0.2]]),
            lambda s: s["curve"].__setitem__("master", [[0.2, 0.0], [1.0, 1.0]]),
            lambda s: s["curve"].__setitem__("master", [[0.0, 0.0], [0.5, 0.2], [0.5, 0.8], [1.0, 1.0]]),
            lambda s: s["curve"].__setitem__("master", [[0.0, 0.0], [1.0, 1.2]]),
            lambda s: s["curve"].__setitem__("master", [[0.0, 0.0]]),
            lambda s: s["curve"].__setitem__("r", [[0.0, 0.0], [1.0, 1.0], [1.5, 0.5]]),
        ]
        for mutate in cases:
            with self.subTest():
                state = neutral_grade_state_v1()
                mutate(state)
                with self.assertRaises(ProtocolError):
                    validate_grade_state(state)

    def test_rejects_bad_lut_reference(self):
        cases = [
            {"enabled": True, "intensity": 1.0, "name": "", "sha256": "a" * 64, "size": 33},
            {"enabled": True, "intensity": 1.0, "name": "x.cube", "sha256": "short", "size": 33},
            {"enabled": True, "intensity": 1.0, "name": "x.cube", "sha256": "a" * 64, "size": 0},
            {"enabled": False, "intensity": 0.0, "name": "x.cube", "sha256": "", "size": 1},
            {"enabled": False, "intensity": 1.5, "name": "", "sha256": "", "size": 0},
        ]
        for lut in cases:
            with self.subTest(lut=lut):
                state = neutral_grade_state_v1()
                state["lut"] = lut
                with self.assertRaises(ProtocolError):
                    validate_grade_state(state)

    def test_master_curve_shapes_gray(self):
        state = neutral_grade_state_v1()
        state["curve"]["master"] = [[0.0, 0.0], [0.5, 0.0], [1.0, 1.0]]
        out = apply_grade_state([[0.5, 0.5, 0.5]], state)
        self.assertAlmostEqual(out[0][0], 0.0, places=9)
        self.assertAlmostEqual(out[0][1], 0.0, places=9)
        self.assertAlmostEqual(out[0][2], 0.0, places=9)

    def test_channel_curve_only_touches_one_channel(self):
        state = neutral_grade_state_v1()
        state["curve"]["r"] = [[0.0, 0.0], [0.5, 1.0], [1.0, 1.0]]
        out = apply_grade_state([[0.5, 0.5, 0.5]], state)
        self.assertAlmostEqual(out[0][0], 1.0, places=9)
        self.assertAlmostEqual(out[0][1], 0.5, places=9)
        self.assertAlmostEqual(out[0][2], 0.5, places=9)

    def test_identity_lut_is_identity(self):
        state = neutral_grade_state_v1()
        state["lut"].update(
            {"enabled": True, "intensity": 1.0, "name": "identity.cube", "sha256": "b" * 64, "size": 17}
        )
        pixels = [[0.12, 0.5, 0.83], [0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.4, 0.9, 0.2]]
        out = apply_grade_state(pixels, state, _identity_lut())
        for original, graded in zip(pixels, out):
            for channel in range(3):
                self.assertAlmostEqual(graded[channel], original[channel], places=9)

    def test_swapped_lut_swaps_red_and_blue(self):
        state = neutral_grade_state_v1()
        state["lut"].update(
            {"enabled": True, "intensity": 1.0, "name": "swap.cube", "sha256": "c" * 64, "size": 17}
        )
        out = apply_grade_state([[0.2, 0.5, 0.8]], state, _swap_red_blue_lut())
        self.assertAlmostEqual(out[0][0], 0.8, places=6)
        self.assertAlmostEqual(out[0][1], 0.5, places=6)
        self.assertAlmostEqual(out[0][2], 0.2, places=6)

    def test_enabled_lut_without_data_rejected(self):
        state = neutral_grade_state_v1()
        state["lut"].update(
            {"enabled": True, "intensity": 1.0, "name": "x.cube", "sha256": "d" * 64, "size": 17}
        )
        with self.assertRaises(ProtocolError):
            apply_grade_state([[0.5, 0.5, 0.5]], state)

    def test_numpy_fast_path_matches_reference_for_v1(self):
        rng = np.random.default_rng(9)
        pixels = rng.uniform(0.0, 1.0, size=(6, 7, 3))
        state = neutral_grade_state_v1()
        state["primary"].update({"exposure_ev": 0.4, "contrast": 1.2, "saturation": 1.1})
        state["curve"]["master"] = [[0.0, 0.0], [0.5, 0.45], [1.0, 1.0]]
        state["curve"]["b"] = [[0.0, 0.0], [1.0, 0.9]]
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=5e-6
        )

    def test_numpy_fast_path_matches_reference_with_lut(self):
        rng = np.random.default_rng(10)
        pixels = rng.uniform(0.0, 1.0, size=(5, 6, 3))
        state = neutral_grade_state_v1()
        state["curve"]["master"] = [[0.0, 0.0], [0.6, 0.55], [1.0, 1.0]]
        state["lut"].update(
            {"enabled": True, "intensity": 0.8, "name": "id.cube", "sha256": "e" * 64, "size": 17}
        )
        lut = _identity_lut()
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state, lut)
        fast = apply_grade_array(pixels, state, lut)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=5e-6
        )

    def test_bake_v1_curved_state(self):
        state = neutral_grade_state_v1()
        state["curve"]["master"] = [[0.0, 0.0], [0.5, 0.4], [1.0, 1.0]]
        rng = np.random.default_rng(11)
        pixels = rng.uniform(0.0, 1.0, size=(40, 40, 3))
        self.assertLessEqual(lut_error(state, pixels, 65), 0.02)
        self.assertEqual(bake_grade_lut(state, 33).shape, (33, 33, 33, 3))


if __name__ == "__main__":
    unittest.main()
