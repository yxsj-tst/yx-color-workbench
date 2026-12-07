"""Input range (v4): limited expansion before the profile transform."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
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
    neutral_grade_state_v3,
    neutral_grade_state_v4,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_s2.input_transforms import LIMITED_BLACK_10BIT, LIMITED_WHITE_10BIT  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402

SPAN = LIMITED_WHITE_10BIT - LIMITED_BLACK_10BIT


def _slog3_state(range_value: str) -> dict:
    state = neutral_grade_state_v4()
    state["input"]["profile"] = "slog3_sgamut3_cine"
    state["input"]["range"] = range_value
    return validate_grade_state(state)


class InputRangeSchemaTests(unittest.TestCase):
    def test_v4_requires_range(self):
        state = neutral_grade_state_v4()
        del state["input"]["range"]
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_v4_rejects_unknown_range(self):
        state = neutral_grade_state_v4()
        state["input"]["range"] = "video"
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_upgrade_v3_fills_full(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v3())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertEqual(upgraded["input"]["range"], "full")


class InputRangeApplyTests(unittest.TestCase):
    def test_limited_endpoints_expand_to_full(self):
        state = neutral_grade_state_v4()
        state["input"]["range"] = "limited"
        state = validate_grade_state(state)
        low = apply_grade_state([[LIMITED_BLACK_10BIT] * 3], state)
        high = apply_grade_state([[LIMITED_WHITE_10BIT] * 3], state)
        for channel in range(3):
            self.assertAlmostEqual(low[0][channel], 0.0, places=9)
            self.assertAlmostEqual(high[0][channel], 1.0, places=9)

    def test_slog3_limited_matches_full(self):
        from yx_cwb_s2.input_transforms import slog3_18_percent_code

        full_code = slog3_18_percent_code()
        limited_code = LIMITED_BLACK_10BIT + full_code * SPAN
        full_state = _slog3_state("full")
        limited_state = _slog3_state("limited")
        full = apply_grade_state([[full_code] * 3], full_state)
        limited = apply_grade_state([[limited_code] * 3], limited_state)
        for channel in range(3):
            self.assertAlmostEqual(full[0][channel], limited[0][channel], places=9)

    def test_numpy_parity_for_limited(self):
        rng = np.random.default_rng(61)
        codes = LIMITED_BLACK_10BIT + rng.uniform(0.0, 1.0, size=(6, 5, 3)) * SPAN
        state = _slog3_state("limited")
        reference = apply_grade_state(codes.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(codes, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(codes.shape), rtol=0.0, atol=1e-9
        )


class InputRangeUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_input_range"])

    def test_combo_updates_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        combo = window.grade_panel.input_range
        combo.setCurrentIndex(combo.findData("limited"))
        self.assertEqual(
            window.bridge.grade_snapshot()["state"]["input"]["range"], "limited"
        )
        self.assertEqual(
            window.bridge.grade_snapshot()["state"]["schema"], SCHEMA_V16
        )


if __name__ == "__main__":
    unittest.main()
