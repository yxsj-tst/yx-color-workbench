"""v16 ColorWarper: 3 saturation rings x 6 hue anchors."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V16,
    neutral_grade_state_v15,
    neutral_grade_state_v16,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v16())


class WarperSchemaTests(unittest.TestCase):
    def test_upgrade_v15_adds_warper(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v15())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(len(upgraded["color_warper"]["rings"]), 3)
        self.assertFalse(upgraded["color_warper"]["enabled"])


class WarperApplyTests(unittest.TestCase):
    def test_neutral_is_identity(self):
        out = apply_grade_state([[0.5, 0.4, 0.3]], _state())
        self.assertAlmostEqual(out[0][0], 0.5, places=6)

    def test_red_anchor_rotates_red(self):
        state = _state()
        state["color_warper"]["enabled"] = True
        for ring in state["color_warper"]["rings"]:
            ring["hue_shift"][0] = 30.0
        state = validate_grade_state(state)
        out = apply_grade_state([[1.0, 0.0, 0.0]], state)
        self.assertAlmostEqual(out[0][0], 1.0, places=5)
        self.assertAlmostEqual(out[0][1], 0.5, places=5)
        self.assertAlmostEqual(out[0][2], 0.0, places=5)

    def test_numpy_parity(self):
        state = _state()
        state["color_warper"]["enabled"] = True
        state["color_warper"]["amount"] = 0.7
        for ring_index, ring in enumerate(state["color_warper"]["rings"]):
            ring["hue_shift"] = [float((index % 5) - 2) * 5 for index in range(6)]
            ring["sat_scale"] = [1.0 + 0.1 * ((index + ring_index) % 3) for index in range(6)]
        state = validate_grade_state(state)
        rng = np.random.default_rng(171)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class WarperUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_warper"])

    def test_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.warper_enabled.setChecked(True)
        panel.warper_shift.setValue(20.0)
        state = window.bridge.grade_snapshot()["state"]
        self.assertTrue(state["color_warper"]["enabled"])
        self.assertAlmostEqual(
            state["color_warper"]["rings"][0]["hue_shift"][0], 20.0, places=1
        )


if __name__ == "__main__":
    unittest.main()
