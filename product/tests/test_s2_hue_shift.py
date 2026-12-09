"""v3 secondary hue shift: schema, upgrade, maths and NumPy parity."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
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
    neutral_grade_state_v2,
    neutral_grade_state_v3,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _layer(**adjust) -> dict:
    values = {"exposure_ev": 0.0, "saturation": 1.0, "hue_shift": 0.0}
    values.update(adjust)
    return {
        "enabled": True,
        "name": "层 1",
        "qualifier": {
            "hue_center": 0.0,
            "hue_width": 180.0,
            "sat_range": [0.0, 1.0],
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
        "adjust": values,
    }


def _state(**adjust) -> dict:
    state = neutral_grade_state_v3()
    state["secondaries"] = [_layer(**adjust)]
    return validate_grade_state(state)


class HueShiftSchemaTests(unittest.TestCase):
    def test_missing_hue_shift_is_rejected_in_v3(self):
        state = neutral_grade_state_v3()
        layer = _layer()
        del layer["adjust"]["hue_shift"]
        state["secondaries"] = [layer]
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_out_of_range_is_rejected(self):
        state = neutral_grade_state_v3()
        layer = _layer(hue_shift=200.0)
        state["secondaries"] = [layer]
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_upgrade_v2_fills_hue_shift(self):
        v2 = neutral_grade_state_v2()
        layer = _layer()
        layer["adjust"].pop("hue_shift")
        v2["secondaries"] = [layer]
        v2 = validate_grade_state(v2)
        upgraded = upgrade_grade_state(v2)
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(upgraded["secondaries"][0]["adjust"]["hue_shift"], 0.0)

    def test_bridge_defaults_to_v16(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        self.assertEqual(bridge.grade_snapshot()["state"]["schema"], SCHEMA_V16)


class HueShiftApplyTests(unittest.TestCase):
    def test_red_rotates_to_green(self):
        state = _state(hue_shift=120.0)
        out = apply_grade_state([[0.5, 0.0, 0.0]], state)
        self.assertAlmostEqual(out[0][0], 0.0, places=9)
        self.assertAlmostEqual(out[0][1], 0.5, places=9)
        self.assertAlmostEqual(out[0][2], 0.0, places=9)

    def test_zero_shift_is_identity(self):
        state = _state(hue_shift=0.0)
        out = apply_grade_state([[0.2, 0.4, 0.6]], state)
        for channel, value in enumerate((0.2, 0.4, 0.6)):
            self.assertAlmostEqual(out[0][channel], value, places=9)

    def test_numpy_parity(self):
        rng = np.random.default_rng(51)
        pixels = rng.uniform(0.0, 1.0, size=(6, 7, 3))
        state = _state(exposure_ev=0.3, saturation=1.2, hue_shift=90.0)
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-9
        )


class HueShiftUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_hue_shift"])

    def test_panel_control_updates_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.enabled.setChecked(True)
        panel.hue_shift.setValue(90.0)
        layer = window.bridge.grade_snapshot()["state"]["secondaries"][0]
        self.assertAlmostEqual(layer["adjust"]["hue_shift"], 90.0, places=2)


if __name__ == "__main__":
    unittest.main()
