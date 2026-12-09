"""Pure grade-plan compilation tests; no Qt, OBS, GPU, or device."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_plan import compile_grade_plan  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V16,
    neutral_grade_state,
    neutral_grade_state_v16,
)


def _secondary(
    *,
    exposure_ev: float = 0.0,
    window_enabled: bool = True,
    enabled: bool = True,
) -> dict:
    return {
        "enabled": enabled,
        "name": "窗口",
        "qualifier": {
            "hue_center": 0.0,
            "hue_width": 180.0,
            "sat_range": [0.0, 1.0],
            "luma_range": [0.0, 1.0],
            "softness": 0.2,
        },
        "window": {
            "enabled": window_enabled,
            "left": 0.25,
            "right": 0.75,
            "top": 0.25,
            "bottom": 0.75,
            "feather": 0.2,
        },
        "adjust": {
            "exposure_ev": exposure_ev,
            "saturation": 1.0,
            "hue_shift": 0.0,
        },
    }


def _graph_with_node(grade: dict, *, mix: float = 1.0) -> dict:
    return {
        "enabled": True,
        "nodes": [
            {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
            {
                "id": 2,
                "type": 1,
                "name": "调色节点",
                "enabled": True,
                "mix": mix,
                "grade": grade,
            },
            {"id": 3, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
        ],
        "edges": [
            {"from": 1, "to": 2, "fromPort": 0, "toPort": 0},
            {"from": 2, "to": 3, "fromPort": 0, "toPort": 0},
        ],
    }


class GradePlanTests(unittest.TestCase):
    def test_compiles_legacy_neutral_state_to_current_identity_plan(self):
        plan = compile_grade_plan(neutral_grade_state(revision=7))

        self.assertEqual(plan.state["schema"], SCHEMA_V16)
        self.assertEqual(plan.state["revision"], 7)
        self.assertTrue(plan.is_neutral)
        self.assertFalse(plan.has_spatial_effects)
        self.assertTrue(plan.can_bake_3d_lut)

    def test_non_neutral_global_grade_remains_lut_bakeable(self):
        state = neutral_grade_state_v16()
        state["primary"]["exposure_ev"] = 0.5

        plan = compile_grade_plan(state)

        self.assertFalse(plan.is_neutral)
        self.assertFalse(plan.has_spatial_effects)
        self.assertTrue(plan.can_bake_3d_lut)

    def test_active_spatial_secondary_prevents_lut_bake(self):
        state = neutral_grade_state_v16()
        state["secondaries"] = [_secondary(exposure_ev=0.5)]

        plan = compile_grade_plan(state)

        self.assertFalse(plan.is_neutral)
        self.assertTrue(plan.has_spatial_effects)
        self.assertFalse(plan.can_bake_3d_lut)

    def test_neutral_window_does_not_prevent_lut_bake(self):
        state = neutral_grade_state_v16()
        state["secondaries"] = [_secondary()]

        plan = compile_grade_plan(state)

        self.assertTrue(plan.is_neutral)
        self.assertFalse(plan.has_spatial_effects)
        self.assertTrue(plan.can_bake_3d_lut)

    def test_disabled_or_inert_secondaries_remain_pixel_neutral(self):
        for layer in (
            _secondary(exposure_ev=0.5, enabled=False),
            _secondary(exposure_ev=0.0, enabled=True),
        ):
            with self.subTest(layer=layer):
                state = neutral_grade_state_v16()
                state["secondaries"] = [layer]

                self.assertTrue(compile_grade_plan(state).is_neutral)

    def test_active_graph_node_spatial_secondary_prevents_lut_bake(self):
        state = neutral_grade_state_v16()
        state["graph"] = _graph_with_node(
            {"secondary": _secondary(exposure_ev=0.5)}
        )

        plan = compile_grade_plan(state)

        self.assertTrue(plan.has_spatial_effects)
        self.assertFalse(plan.can_bake_3d_lut)

    def test_identity_graph_is_neutral(self):
        state = neutral_grade_state_v16()
        state["graph"] = _graph_with_node({})

        plan = compile_grade_plan(state)

        self.assertTrue(plan.is_neutral)
        self.assertFalse(plan.has_spatial_effects)

    def test_zero_mix_spatial_node_is_inert(self):
        state = neutral_grade_state_v16()
        state["graph"] = _graph_with_node(
            {"secondary": _secondary(exposure_ev=0.5)},
            mix=0.0,
        )

        plan = compile_grade_plan(state)

        self.assertTrue(plan.is_neutral)
        self.assertFalse(plan.has_spatial_effects)
        self.assertTrue(plan.can_bake_3d_lut)

    def test_plan_state_isolated_from_input_and_callers(self):
        raw = neutral_grade_state_v16()
        plan = compile_grade_plan(raw)
        raw["primary"]["exposure_ev"] = 1.0
        exposed = plan.state
        exposed["primary"]["exposure_ev"] = 2.0

        self.assertEqual(plan.state["primary"]["exposure_ev"], 0.0)


if __name__ == "__main__":
    unittest.main()
