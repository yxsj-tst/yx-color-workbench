"""v7 dual LUT: personal LUT then style LUT in series."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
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
    neutral_grade_state_v8,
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
    neutral_grade_state_v6,
    neutral_grade_state_v7,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _identity(size: int = 17) -> dict:
    data = []
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                scale = size - 1
                data.append([red / scale, green / scale, blue / scale])
    return {"size": size, "data": data}


def _swap_red_blue(size: int = 17) -> dict:
    data = []
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                scale = size - 1
                data.append([blue / scale, green / scale, red / scale])
    return {"size": size, "data": data}


def _ref(name: str, size: int = 17) -> dict:
    return {
        "enabled": True,
        "intensity": 1.0,
        "name": name,
        "sha256": "a" * 64,
        "size": size,
    }


class DualLutSchemaTests(unittest.TestCase):
    def test_upgrade_v6_adds_disabled_style_slot(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v6())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertFalse(upgraded["style_lut"]["enabled"])
        self.assertEqual(upgraded["style_lut"]["size"], 0)


class DualLutApplyTests(unittest.TestCase):
    def _state(self) -> dict:
        state = neutral_grade_state_v7()
        state["lut"] = _ref("personal.cube")
        state["style_lut"] = _ref("style.cube")
        return validate_grade_state(state)

    def test_personal_then_style(self):
        out = apply_grade_state([[0.2, 0.5, 0.8]], self._state(), _identity(), style_lut=_swap_red_blue())
        self.assertAlmostEqual(out[0][0], 0.8, places=6)
        self.assertAlmostEqual(out[0][1], 0.5, places=6)
        self.assertAlmostEqual(out[0][2], 0.2, places=6)

    def test_disabled_style_leaves_personal_only(self):
        state = neutral_grade_state_v7()
        state["lut"] = _ref("personal.cube")
        state = validate_grade_state(state)
        out = apply_grade_state([[0.2, 0.5, 0.8]], state, _identity())
        self.assertAlmostEqual(out[0][0], 0.2, places=6)
        self.assertAlmostEqual(out[0][2], 0.8, places=6)

    def test_enabled_style_without_data_is_rejected(self):
        with self.assertRaises(ProtocolError):
            apply_grade_state([[0.2, 0.5, 0.8]], self._state(), _identity())

    def test_numpy_parity(self):
        rng = np.random.default_rng(91)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = self._state()
        reference = apply_grade_state(
            pixels.reshape(-1, 3).tolist(), state, _identity(), style_lut=_swap_red_blue()
        )
        fast = apply_grade_array(pixels, state, _identity(), _swap_red_blue())
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class DualLutUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_dual_lut"])

    def test_style_controls_update_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.set_style_lut_reference(
            name="style.cube", sha256="a" * 64, size=17
        )
        window.refresh()
        window.grade_panel.style_lut_intensity.setValue(0.4)
        window.grade_panel.style_lut_enabled.setChecked(True)
        state = window.bridge.grade_snapshot()["state"]
        self.assertTrue(state["style_lut"]["enabled"])
        self.assertAlmostEqual(state["style_lut"]["intensity"], 0.4, places=2)


class LutDomainTests(unittest.TestCase):
    def _state(self) -> dict:
        state = neutral_grade_state_v8()
        state["lut"] = {
            "enabled": True,
            "intensity": 1.0,
            "name": "identity.cube",
            "sha256": "b" * 64,
            "size": 17,
            "domain_min": [0.2, 0.2, 0.2],
            "domain_max": [0.8, 0.8, 0.8],
        }
        return validate_grade_state(state)

    def test_domain_maps_input_before_sampling(self):
        out = apply_grade_state([[0.2, 0.5, 0.8]], self._state(), _identity())
        self.assertAlmostEqual(out[0][0], 0.0, places=6)
        self.assertAlmostEqual(out[0][1], 0.5, places=6)
        self.assertAlmostEqual(out[0][2], 1.0, places=6)

    def test_numpy_parity_with_domain(self):
        rng = np.random.default_rng(93)
        pixels = rng.uniform(0.0, 1.0, size=(5, 6, 3))
        state = self._state()
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state, _identity())
        fast = apply_grade_array(pixels, state, _identity())
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )

    def test_ui_domain_updates_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.lut_domain_min.setText("0.2,0.2,0.2")
        panel.lut_domain_max.setText("0.8,0.8,0.8")
        panel._emit_lut_domain()
        state = window.bridge.grade_snapshot()["state"]
        self.assertEqual(state["lut"]["domain_min"], [0.2, 0.2, 0.2])
        self.assertEqual(state["lut"]["domain_max"], [0.8, 0.8, 0.8])



if __name__ == "__main__":
    unittest.main()
