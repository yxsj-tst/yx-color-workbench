"""v12 HDR six-zone exposure/saturation and output protection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    HDR_ZONES,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    neutral_grade_state_v11,
    neutral_grade_state_v12,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v12())


class HdrSchemaTests(unittest.TestCase):
    def test_upgrade_v11_fills_hdr_defaults(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v11())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(len(upgraded["hdr_zones"]["exposure"]), HDR_ZONES)
        self.assertFalse(upgraded["hdr_zones"]["enabled"])


class HdrApplyTests(unittest.TestCase):
    def test_neutral_is_identity(self):
        out = apply_grade_state([[0.4, 0.3, 0.2]], _state())
        self.assertAlmostEqual(out[0][0], 0.4, places=6)

    def test_black_zone_lifts_dark_more_than_bright(self):
        state = _state()
        state["hdr_zones"]["enabled"] = True
        state["hdr_zones"]["exposure"][0] = 2.0
        state["hdr_zones"]["protect"] = False
        state = validate_grade_state(state)
        dark = apply_grade_state([[0.05, 0.05, 0.05]], state)[0]
        bright = apply_grade_state([[0.9, 0.9, 0.9]], state)[0]
        self.assertGreater(dark[0], 0.05)
        self.assertGreater(dark[0] / 0.05, bright[0] / 0.9)

    def test_numpy_parity(self):
        state = _state()
        state["hdr_zones"].update(
            {
                "enabled": True,
                "exposure": [1.0, 0.5, 0.0, -0.5, -1.0, 0.0],
                "saturation": [1.2, 1.0, 0.8, 1.0, 1.1, 1.0],
            }
        )
        state = validate_grade_state(state)
        rng = np.random.default_rng(141)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


    def test_hdr_zone_centers_are_pinned(self):
        from yx_cwb_s2 import apply as apply_module
        from yx_cwb_ui import grade_render as render_module

        self.assertEqual(
            tuple(apply_module._HDR_CENTERS),
            (-6.0, -4.5, -3.0, -1.5, -0.5, 0.5),
        )
        self.assertEqual(
            tuple(float(value) for value in render_module._HDR_CENTERS),
            (-6.0, -4.5, -3.0, -1.5, -0.5, 0.5),
        )
        state = _state()
        state["hdr_zones"].update(
            {
                "enabled": True,
                "protect": False,
                "exposure": [2.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            }
        )
        state = validate_grade_state(state)
        out = apply_grade_state([[0.05, 0.05, 0.05]], state)
        self.assertAlmostEqual(out[0][0], 0.06129119, places=6)

class HdrUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_hdr_zones"])

    def test_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.hdr_enabled.setChecked(True)
        panel.hdr_zone_spins[0]["exposure"].setValue(1.2)
        state = window.bridge.grade_snapshot()["state"]
        self.assertTrue(state["hdr_zones"]["enabled"])
        self.assertAlmostEqual(state["hdr_zones"]["exposure"][0], 1.2, places=2)


if __name__ == "__main__":
    unittest.main()
