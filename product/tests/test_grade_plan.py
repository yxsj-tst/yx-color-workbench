"""Pure grade-plan compilation tests; no Qt, OBS, GPU, or device."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2 import grade_state as grade_state_module  # noqa: E402
from yx_cwb_s2.grade_plan import (  # noqa: E402
    LUT_CUBE,
    LUT_CUBE_DOMAIN,
    LUT_PLACEHOLDER,
    LUT_UNAVAILABLE,
    STAGE_CHROMA_LUMA,
    STAGE_COLOR_WARPER,
    STAGE_CURVES,
    STAGE_GRAPH,
    STAGE_HDR_ZONES,
    STAGE_HUE_CURVE,
    STAGE_HUE_SECTORS,
    STAGE_SECONDARIES,
    STAGE_STYLE_LUT,
    compile_grade_plan,
)
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V16,
    neutral_grade_state,
    neutral_grade_state_v16,
)
from yx_cwb_ui import grade_render  # noqa: E402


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
    def test_all_v0_to_v16_states_compile_and_render_identically(self):
        factories = ["neutral_grade_state"] + [
            f"neutral_grade_state_v{version}" for version in range(1, 17)
        ]
        pixels = np.array([[[0.1, 0.2, 0.3], [0.8, 0.7, 0.6]]], dtype=np.float64)
        for factory_name in factories:
            with self.subTest(factory=factory_name):
                state = getattr(grade_state_module, factory_name)()
                plan = compile_grade_plan(state)
                self.assertEqual(plan.source_schema, state["schema"])
                np.testing.assert_allclose(
                    grade_render.apply_grade_array(pixels, plan),
                    grade_render.apply_grade_array(pixels, state),
                    rtol=0.0,
                    atol=0.0,
                )

    def test_stage_matrix_centralizes_schema_compatibility(self):
        cases = (
            ("neutral_grade_state", set(), LUT_PLACEHOLDER, LUT_UNAVAILABLE),
            ("neutral_grade_state_v1", {STAGE_CURVES}, LUT_CUBE, LUT_UNAVAILABLE),
            (
                "neutral_grade_state_v7",
                {STAGE_CURVES, STAGE_SECONDARIES, STAGE_HUE_SECTORS, STAGE_STYLE_LUT},
                LUT_CUBE,
                LUT_CUBE,
            ),
            (
                "neutral_grade_state_v8",
                {STAGE_CURVES, STAGE_SECONDARIES, STAGE_HUE_SECTORS, STAGE_STYLE_LUT},
                LUT_CUBE_DOMAIN,
                LUT_CUBE_DOMAIN,
            ),
            (
                "neutral_grade_state_v16",
                {
                    STAGE_CURVES,
                    STAGE_SECONDARIES,
                    STAGE_HUE_SECTORS,
                    STAGE_HUE_CURVE,
                    STAGE_CHROMA_LUMA,
                    STAGE_COLOR_WARPER,
                    STAGE_HDR_ZONES,
                    STAGE_STYLE_LUT,
                },
                LUT_CUBE_DOMAIN,
                LUT_CUBE_DOMAIN,
            ),
        )
        for factory_name, required, personal_mode, style_mode in cases:
            with self.subTest(factory=factory_name):
                state = getattr(grade_state_module, factory_name)()
                plan = compile_grade_plan(state)
                self.assertTrue(required.issubset(set(plan.stages)))
                self.assertEqual(plan.personal_lut_mode, personal_mode)
                self.assertEqual(plan.style_lut_mode, style_mode)

    def test_graph_stage_is_present_only_when_supported_and_enabled(self):
        state = neutral_grade_state_v16()
        self.assertNotIn(STAGE_GRAPH, compile_grade_plan(state).stages)
        state["graph"] = _graph_with_node({})
        self.assertIn(STAGE_GRAPH, compile_grade_plan(state).stages)

    def test_stages_are_an_immutable_ordered_tuple(self):
        plan = compile_grade_plan(neutral_grade_state_v16())
        self.assertIsInstance(plan.stages, tuple)
        self.assertLess(plan.stages.index(STAGE_CURVES), plan.stages.index(STAGE_HDR_ZONES))
        with self.assertRaises(TypeError):
            plan.stages[0] = "changed"

    def test_cpu_renderer_accepts_compiled_plan_without_recompiling(self):
        state = neutral_grade_state_v16()
        state["primary"]["exposure_ev"] = 0.5
        plan = compile_grade_plan(state)
        pixels = np.array([[[0.1, 0.2, 0.3], [0.8, 0.7, 0.6]]], dtype=np.float64)
        expected = grade_render.apply_grade_array(pixels, state)

        with mock.patch.object(
            grade_render,
            "compile_grade_plan",
            side_effect=AssertionError("compiled plan must not be compiled again"),
        ):
            actual = grade_render.apply_grade_array(pixels, plan)

        np.testing.assert_allclose(actual, expected, rtol=0.0, atol=0.0)

    def test_v0_placeholder_lut_remains_lossless_and_renderable(self):
        state = neutral_grade_state()
        state["lut"]["enabled"] = True
        state["lut"]["intensity"] = 0.75
        plan = compile_grade_plan(state)

        self.assertEqual(plan.personal_lut_mode, LUT_PLACEHOLDER)
        self.assertEqual(plan.state["schema"], state["schema"])
        self.assertTrue(plan.state["lut"]["enabled"])
        self.assertFalse(plan.is_neutral)
        pixels = np.array([[[0.1, 0.5, 0.9]]], dtype=np.float64)
        np.testing.assert_allclose(
            grade_render.apply_grade_array(pixels, plan),
            grade_render.apply_grade_array(pixels, state),
            rtol=0.0,
            atol=0.0,
        )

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
