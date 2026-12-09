"""v5 creative tools: Levels, split tone and monochrome."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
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
    neutral_grade_state_v4,
    neutral_grade_state_v5,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v5())


class CreativeSchemaTests(unittest.TestCase):
    def test_upgrade_v4_fills_defaults(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v4())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(upgraded["levels"]["r"], {"in": 0.0, "gamma": 1.0, "out": 1.0})
        self.assertFalse(upgraded["split_tone"]["enabled"])
        self.assertFalse(upgraded["monochrome"]["enabled"])


class CreativeApplyTests(unittest.TestCase):
    def test_levels_map_input_and_output(self):
        state = _state()
        state["levels"]["r"] = {"in": 0.2, "gamma": 1.0, "out": 1.0}
        state = validate_grade_state(state)
        low = apply_grade_state([[0.2, 0.5, 0.5]], state)
        mid = apply_grade_state([[0.6, 0.5, 0.5]], state)
        self.assertAlmostEqual(low[0][0], 0.0, places=9)
        self.assertAlmostEqual(mid[0][0], 0.5, places=6)

    def test_split_tone_tints_shadows(self):
        state = _state()
        state["split_tone"].update(
            {
                "enabled": True,
                "shadow_hue": 240.0,
                "shadow_strength": 1.0,
                "highlight_strength": 0.0,
                "balance": 0.5,
            }
        )
        state = validate_grade_state(state)
        out = apply_grade_state([[0.1, 0.1, 0.1]], state)
        self.assertGreater(out[0][2], 0.1)
        self.assertLess(out[0][0], 0.1)

    def test_monochrome_removes_chroma(self):
        state = _state()
        state["monochrome"].update({"enabled": True, "amount": 1.0})
        state = validate_grade_state(state)
        out = apply_grade_state([[0.8, 0.3, 0.1]], state)
        self.assertAlmostEqual(out[0][0], out[0][1], places=9)
        self.assertAlmostEqual(out[0][1], out[0][2], places=9)

    def test_numpy_parity(self):
        rng = np.random.default_rng(71)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = _state()
        state["levels"]["g"] = {"in": 0.1, "gamma": 1.2, "out": 0.95}
        state["split_tone"].update(
            {
                "enabled": True,
                "shadow_hue": 210.0,
                "shadow_strength": 0.4,
                "highlight_hue": 45.0,
                "highlight_strength": 0.3,
                "balance": 0.5,
            }
        )
        state["monochrome"].update({"enabled": True, "amount": 0.2})
        state = validate_grade_state(state)
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class CreativeUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_creative"])

    def test_panel_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.levels_boxes["r"]["in"].setValue(0.2)
        panel.mono_enabled.setChecked(True)
        state = window.bridge.grade_snapshot()["state"]
        self.assertAlmostEqual(state["levels"]["r"]["in"], 0.2, places=3)
        self.assertTrue(state["monochrome"]["enabled"])


if __name__ == "__main__":
    unittest.main()
