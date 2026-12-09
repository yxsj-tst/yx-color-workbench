"""grade_state v2 secondaries: qualifier, window and local adjustments."""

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
    MAX_SECONDARIES,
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
    neutral_grade_state_v1,
    neutral_grade_state_v2,
    neutral_grade_state_v3,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import ProtocolError as UiProtocolError  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _layer(**overrides) -> dict:
    layer = {
        "enabled": True,
        "name": "layer 1",
        "qualifier": {
            "hue_center": 0.0,
            "hue_width": 60.0,
            "sat_range": [0.5, 1.0],
            "luma_range": [0.0, 1.0],
            "softness": 0.0,
        },
        "window": {
            "enabled": False,
            "left": 0.0,
            "right": 1.0,
            "top": 0.0,
            "bottom": 1.0,
            "feather": 0.0,
        },
        "adjust": {"exposure_ev": 1.0, "saturation": 1.0, "hue_shift": 0.0},
    }
    for key, value in overrides.items():
        layer[key] = value
    return layer


def _state(layer: dict | None = None) -> dict:
    state = neutral_grade_state_v3()
    state["secondaries"] = [] if layer is None else [layer]
    return validate_grade_state(state)


class SecondaryValidationTests(unittest.TestCase):
    def test_neutral_v2_hash_stable(self):
        self.assertEqual(
            content_hash(neutral_grade_state_v2(revision=1)),
            content_hash(neutral_grade_state_v2(revision=7)),
        )

    def test_upgrade_v1_to_v3_adds_empty_secondaries(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v1())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(upgraded["secondaries"], [])

    def test_rejects_bad_layers(self):
        cases = [
            lambda layer: layer["qualifier"].__setitem__("hue_center", 400.0),
            lambda layer: layer["qualifier"].__setitem__("sat_range", [0.8, 0.2]),
            lambda layer: layer["window"].update({"left": 0.8, "right": 0.2}),
            lambda layer: layer["window"].__setitem__("feather", 1.5),
            lambda layer: layer["adjust"].__setitem__("exposure_ev", 5.0),
            lambda layer: layer["adjust"].__setitem__("saturation", -1.0),
            lambda layer: layer.__setitem__("extra", 1),
        ]
        for mutate in cases:
            with self.subTest():
                layer = _layer()
                mutate(layer)
                state = neutral_grade_state_v2()
                state["secondaries"] = [layer]
                with self.assertRaises(ProtocolError):
                    validate_grade_state(state)

    def test_rejects_too_many_layers(self):
        state = neutral_grade_state_v2()
        state["secondaries"] = [_layer() for _ in range(MAX_SECONDARIES + 1)]
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)


class SecondaryApplyTests(unittest.TestCase):
    def test_qualifier_selects_matching_colour_only(self):
        state = _state(_layer())
        out = apply_grade_state(
            [[0.5, 0.0, 0.0], [0.0, 0.0, 0.5], [0.5, 0.5, 0.5]], state, size=(1, 3)
        )
        self.assertGreater(out[0][0], 0.9)
        self.assertAlmostEqual(out[1][2], 0.5, places=6)
        for channel in range(3):
            self.assertAlmostEqual(out[2][channel], 0.5, places=6)

    def test_window_limits_the_layer(self):
        layer = _layer(
            qualifier={
                "hue_center": 0.0,
                "hue_width": 180.0,
                "sat_range": [0.0, 1.0],
                "luma_range": [0.0, 1.0],
                "softness": 0.0,
            },
            window={
                "enabled": True,
                "left": 0.0,
                "right": 0.5,
                "top": 0.0,
                "bottom": 1.0,
                "feather": 0.0,
            },
            adjust={"exposure_ev": 0.5, "saturation": 1.0, "hue_shift": 0.0},
        )
        state = _state(layer)
        pixels = [[0.5, 0.5, 0.5]] * 4
        out = apply_grade_state(pixels, state, size=(2, 2))
        self.assertGreater(out[0][0], 0.6)
        self.assertGreater(out[2][0], 0.6)
        self.assertAlmostEqual(out[1][0], 0.5, places=6)
        self.assertAlmostEqual(out[3][0], 0.5, places=6)

    def test_window_without_size_is_rejected(self):
        layer = _layer(
            window={
                "enabled": True,
                "left": 0.0,
                "right": 0.5,
                "top": 0.0,
                "bottom": 1.0,
                "feather": 0.0,
            }
        )
        with self.assertRaises(ProtocolError):
            apply_grade_state([[0.5, 0.5, 0.5]], _state(layer))

    def test_numpy_parity(self):
        rng = np.random.default_rng(21)
        pixels = rng.uniform(0.0, 1.0, size=(8, 10, 3))
        layer = _layer(
            qualifier={
                "hue_center": 30.0,
                "hue_width": 25.0,
                "sat_range": [0.2, 0.9],
                "luma_range": [0.05, 0.95],
                "softness": 0.3,
            },
            window={
                "enabled": True,
                "left": 0.2,
                "right": 0.8,
                "top": 0.1,
                "bottom": 0.9,
                "feather": 0.15,
            },
            adjust={"exposure_ev": 0.7, "saturation": 1.4, "hue_shift": 0.0},
        )
        state = _state(layer)
        reference = apply_grade_state(
            pixels.reshape(-1, 3).tolist(), state, size=(8, 10)
        )
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-9
        )

    def test_bridge_set_secondaries_validates(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.set_secondaries([_layer(), _layer()])
        self.assertEqual(len(bridge.grade_snapshot()["state"]["secondaries"]), 2)
        with self.assertRaises(UiProtocolError):
            bridge.set_secondaries([_layer() for _ in range(MAX_SECONDARIES + 1)])
        with self.assertRaises(UiProtocolError):
            bridge.set_secondaries("nope")

    def test_bridge_update_secondary_and_reset(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        layer = _layer()
        bridge.update_secondary(layer)
        self.assertEqual(bridge.grade_snapshot()["state"]["secondaries"], [layer])
        bridge.reset_grade()
        self.assertEqual(bridge.grade_snapshot()["state"]["secondaries"], [])


if __name__ == "__main__":
    unittest.main()
