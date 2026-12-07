"""v15 Chroma-Luma 4x4 grid."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V15,
    SCHEMA_V16,
    neutral_grade_state_v14,
    neutral_grade_state_v15,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v15())


class ChromaLumaSchemaTests(unittest.TestCase):
    def test_upgrade_v14_adds_grid(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v14())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(len(upgraded["chroma_luma"]["cb"]), 16)
        self.assertFalse(upgraded["chroma_luma"]["enabled"])


class ChromaLumaApplyTests(unittest.TestCase):
    def test_neutral_is_identity(self):
        out = apply_grade_state([[0.5, 0.4, 0.3]], _state())
        self.assertAlmostEqual(out[0][0], 0.5, places=6)

    def test_cb_offset_moves_blue(self):
        state = _state()
        state["chroma_luma"]["enabled"] = True
        state["chroma_luma"]["cb"] = [0.1] * 16
        state = validate_grade_state(state)
        out = apply_grade_state([[0.5, 0.4, 0.3]], state)
        self.assertAlmostEqual(out[0][2], 0.3 + 1.8556 * 0.1, places=4)
        self.assertAlmostEqual(out[0][0], 0.5, places=4)

    def test_numpy_parity(self):
        state = _state()
        state["chroma_luma"].update(
            {
                "enabled": True,
                "cb": [((i % 4) - 1.5) * 0.02 for i in range(16)],
                "cr": [((i // 4) - 1.5) * 0.02 for i in range(16)],
                "luma": [0.01 * (i % 3) for i in range(16)],
            }
        )
        state = validate_grade_state(state)
        rng = np.random.default_rng(161)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class ChromaLumaUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_chroma_luma"])

    def test_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.chroma_luma_enabled.setChecked(True)
        panel.chroma_spins[0].setValue(0.05)
        state = window.bridge.grade_snapshot()["state"]
        self.assertTrue(state["chroma_luma"]["enabled"])
        self.assertAlmostEqual(state["chroma_luma"]["cb"][0], 0.05, places=3)


if __name__ == "__main__":
    unittest.main()
