"""v6 hue sectors: 18 sectors of 20 degrees with hue/sat/luma offsets."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    HUE_SECTORS,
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
    neutral_grade_state_v5,
    neutral_grade_state_v6,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v6())


class HueSectorSchemaTests(unittest.TestCase):
    def test_upgrade_v5_fills_sector_defaults(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v5())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(len(upgraded["hue_sectors"]["hue_shift"]), HUE_SECTORS)
        self.assertFalse(upgraded["hue_sectors"]["enabled"])

    def test_rejects_bad_arrays(self):
        state = neutral_grade_state_v6()
        state["hue_sectors"]["hue_shift"] = [0.0] * 17
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)
        state = neutral_grade_state_v6()
        state["hue_sectors"]["saturation"][3] = 2.0
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)


class HueSectorApplyTests(unittest.TestCase):
    def test_red_sector_hue_shift(self):
        state = _state()
        state["hue_sectors"]["enabled"] = True
        state["hue_sectors"]["hue_shift"][0] = 30.0
        state = validate_grade_state(state)
        out = apply_grade_state([[1.0, 0.0, 0.0]], state)
        self.assertAlmostEqual(out[0][0], 1.0, places=6)
        self.assertAlmostEqual(out[0][1], 0.5, places=6)
        self.assertAlmostEqual(out[0][2], 0.0, places=6)

    def test_sector_saturation_removes_color(self):
        state = _state()
        state["hue_sectors"]["enabled"] = True
        state["hue_sectors"]["saturation"][0] = -1.0
        state = validate_grade_state(state)
        out = apply_grade_state([[1.0, 0.0, 0.0]], state)
        self.assertAlmostEqual(out[0][0], out[0][1], places=6)
        self.assertAlmostEqual(out[0][1], out[0][2], places=6)

    def test_numpy_parity(self):
        rng = np.random.default_rng(81)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = _state()
        state["hue_sectors"]["enabled"] = True
        state["hue_sectors"]["hue_shift"] = [float((index % 7) - 3) for index in range(HUE_SECTORS)]
        state["hue_sectors"]["saturation"] = [0.2 if index % 2 else -0.2 for index in range(HUE_SECTORS)]
        state["hue_sectors"]["luma"] = [0.1 if index % 3 == 0 else 0.0 for index in range(HUE_SECTORS)]
        state = validate_grade_state(state)
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class HueSectorUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_hue_sectors"])

    def test_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.hue_sectors_enabled.setChecked(True)
        panel.hue_shift.setValue(12.0)
        state = window.bridge.grade_snapshot()["state"]
        self.assertTrue(state["hue_sectors"]["enabled"])
        self.assertAlmostEqual(state["hue_sectors"]["hue_shift"][0], 12.0, places=2)


if __name__ == "__main__":
    unittest.main()
