"""Regression tests from the independent v16 review."""

from __future__ import annotations

import colorsys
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
from yx_cwb_ui.grade_lut import bake_grade_lut  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _state() -> dict:
    return validate_grade_state(neutral_grade_state_v16())


def _empty_graph() -> dict:
    return {
        "enabled": True,
        "nodes": [
            {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
            {"id": 3, "type": 1, "name": "空节点", "enabled": True, "mix": 1.0, "grade": {}},
            {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
        ],
        "edges": [
            {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
            {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
        ],
    }


class V16RegressionTests(unittest.TestCase):
    def test_v16_hue_curve_executes(self):
        state = _state()
        state["hue_curve"]["enabled"] = True
        state["hue_curve"]["shifts"][0] = 30.0
        state = validate_grade_state(state)
        pure = apply_grade_state([[0.8, 0.2, 0.2]], state)
        fast = apply_grade_array(np.array([[[0.8, 0.2, 0.2]]]), state)
        self.assertAlmostEqual(pure[0][1], 0.5, places=5)
        np.testing.assert_allclose(fast[0, 0], pure[0], atol=1e-6)

    def test_v15_upgrade_keeps_non_neutral_fields(self):
        state = neutral_grade_state_v15()
        state["levels"]["r"]["in"] = 0.2
        state["hue_sectors"]["enabled"] = True
        state["hue_sectors"]["hue_shift"][0] = 12.0
        state["style_lut"].update(
            {
                "enabled": True,
                "intensity": 0.2,
                "name": "style",
                "sha256": "a" * 64,
                "size": 17,
            }
        )
        state["split_tone"].update({"enabled": True, "shadow_strength": 0.4})
        state["monochrome"].update({"enabled": True, "amount": 0.3})
        state["secondaries"] = [
            {
                "enabled": True,
                "name": "层",
                "qualifier": {
                    "hue_center": 0.0,
                    "hue_width": 180.0,
                    "sat_range": [0.0, 1.0],
                    "luma_range": [0.0, 1.0],
                    "softness": 0.2,
                },
                "window": {
                    "enabled": False,
                    "left": 0.0,
                    "right": 1.0,
                    "top": 0.0,
                    "bottom": 1.0,
                    "feather": 0.1,
                },
                "adjust": {"exposure_ev": 0.2, "saturation": 1.0, "hue_shift": 0.0},
            }
        ]
        state["hdr_zones"]["enabled"] = True
        state["hdr_zones"]["exposure"][0] = 1.0
        state["hue_curve"]["enabled"] = True
        state["hue_curve"]["shifts"][0] = 20.0
        state["chroma_luma"]["enabled"] = True
        state["chroma_luma"]["cb"][0] = 0.1
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {"id": 3, "type": 1, "name": "n", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 0.5}},
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        upgraded = upgrade_grade_state(state)
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertAlmostEqual(upgraded["levels"]["r"]["in"], 0.2, places=6)
        self.assertTrue(upgraded["hue_sectors"]["enabled"])
        self.assertAlmostEqual(upgraded["hue_sectors"]["hue_shift"][0], 12.0, places=6)
        self.assertTrue(upgraded["style_lut"]["enabled"])
        self.assertAlmostEqual(upgraded["style_lut"]["intensity"], 0.2, places=6)
        self.assertTrue(upgraded["split_tone"]["enabled"])
        self.assertTrue(upgraded["monochrome"]["enabled"])
        self.assertEqual(len(upgraded["secondaries"]), 1)
        self.assertTrue(upgraded["hdr_zones"]["enabled"])
        self.assertAlmostEqual(upgraded["hdr_zones"]["exposure"][0], 1.0, places=6)
        self.assertTrue(upgraded["hue_curve"]["enabled"])
        self.assertAlmostEqual(upgraded["hue_curve"]["shifts"][0], 20.0, places=6)
        self.assertTrue(upgraded["chroma_luma"]["enabled"])
        self.assertAlmostEqual(upgraded["chroma_luma"]["cb"][0], 0.1, places=6)
        self.assertTrue(upgraded["graph"]["enabled"])
        self.assertEqual(len(upgraded["graph"]["nodes"]), 3)

    def test_empty_graph_does_not_repeat_base_primary(self):
        base = _state()
        base["primary"]["exposure_ev"] = 1.0
        base = validate_grade_state(base)
        with_graph = _state()
        with_graph["primary"]["exposure_ev"] = 1.0
        with_graph["graph"] = _empty_graph()
        with_graph = validate_grade_state(with_graph)
        without = apply_grade_state([[0.2, 0.2, 0.2]], base)
        enabled = apply_grade_state([[0.2, 0.2, 0.2]], with_graph)
        for channel in range(3):
            self.assertAlmostEqual(without[0][channel], enabled[0][channel], places=6)

    def test_hdr_dark_parity(self):
        state = _state()
        state["hdr_zones"].update(
            {
                "enabled": True,
                "exposure": [2.0, 1.0, 0.0, -0.5, -1.0, 0.0],
                "saturation": [1.2, 1.0, 0.8, 1.0, 1.1, 1.0],
                "protect": False,
            }
        )
        state = validate_grade_state(state)
        for level in (1e-4, 1e-5, 1e-6):
            pixels = np.full((1, 2, 3), level)
            pure = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
            fast = apply_grade_array(pixels, state)
            np.testing.assert_allclose(
                fast, np.asarray(pure).reshape(pixels.shape), atol=1e-12
            )

    def test_base_primary_and_node_are_additive(self):
        state = _state()
        state["primary"]["exposure_ev"] = 1.0
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {"id": 3, "type": 1, "name": "节点", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 1.0}},
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        state = validate_grade_state(state)
        out = apply_grade_state([[0.2, 0.2, 0.2]], state)
        self.assertAlmostEqual(out[0][0], 0.8, places=6)

    def test_hue_sector_wrap_parity(self):
        state = _state()
        state["hue_sectors"]["enabled"] = True
        state["hue_sectors"]["hue_shift"][17] = 60.0
        state = validate_grade_state(state)
        red, green, blue = colorsys.hsv_to_rgb(350.0 / 360.0, 1.0, 1.0)
        pixels = np.array([[[red, green, blue]]])
        pure = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(fast, np.asarray(pure).reshape(pixels.shape), atol=1e-6)

    def test_bake_allows_disabled_graph_or_neutral_window(self):
        state = _state()
        state["secondaries"] = [
            {
                "enabled": True,
                "name": "中性窗口",
                "qualifier": {
                    "hue_center": 0.0,
                    "hue_width": 180.0,
                    "sat_range": [0.0, 1.0],
                    "luma_range": [0.0, 1.0],
                    "softness": 0.2,
                },
                "window": {
                    "enabled": True,
                    "left": 0.25,
                    "right": 0.75,
                    "top": 0.25,
                    "bottom": 0.75,
                    "feather": 0.2,
                },
                "adjust": {"exposure_ev": 0.0, "saturation": 1.0, "hue_shift": 0.0},
            }
        ]
        state = validate_grade_state(state)
        bake_grade_lut(state, 17)

    def test_bake_allows_disabled_graph_node_window(self):
        state = _state()
        state["graph"] = {
            "enabled": False,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {
                    "id": 3,
                    "type": 1,
                    "name": "窗口节点",
                    "enabled": True,
                    "mix": 1.0,
                    "grade": {
                        "secondary": {
                            "enabled": True,
                            "name": "节点二级",
                            "qualifier": {
                                "hue_center": 0.0,
                                "hue_width": 180.0,
                                "sat_range": [0.0, 1.0],
                                "luma_range": [0.0, 1.0],
                                "softness": 0.2,
                            },
                            "window": {
                                "enabled": True,
                                "left": 0.25,
                                "right": 0.75,
                                "top": 0.25,
                                "bottom": 0.75,
                                "feather": 0.2,
                            },
                            "adjust": {"exposure_ev": 0.5, "saturation": 1.0, "hue_shift": 0.0},
                        }
                    },
                },
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        state = validate_grade_state(state)
        bake_grade_lut(state, 17)

    def test_bake_rejects_active_node_window(self):
        state = _state()
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {
                    "id": 3,
                    "type": 1,
                    "name": "窗口节点",
                    "enabled": True,
                    "mix": 1.0,
                    "grade": {
                        "secondary": {
                            "enabled": True,
                            "name": "节点二级",
                            "qualifier": {
                                "hue_center": 0.0,
                                "hue_width": 180.0,
                                "sat_range": [0.0, 1.0],
                                "luma_range": [0.0, 1.0],
                                "softness": 0.2,
                            },
                            "window": {
                                "enabled": True,
                                "left": 0.25,
                                "right": 0.75,
                                "top": 0.25,
                                "bottom": 0.75,
                                "feather": 0.2,
                            },
                            "adjust": {"exposure_ev": 0.5, "saturation": 1.0, "hue_shift": 0.0},
                        }
                    },
                },
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        state = validate_grade_state(state)
        with self.assertRaises(ValueError):
            bake_grade_lut(state, 17)

    def test_bake_rejects_spatial_window(self):
        state = _state()
        state["secondaries"] = [
            {
                "enabled": True,
                "name": "窗口",
                "qualifier": {
                    "hue_center": 0.0,
                    "hue_width": 180.0,
                    "sat_range": [0.0, 1.0],
                    "luma_range": [0.0, 1.0],
                    "softness": 0.2,
                },
                "window": {
                    "enabled": True,
                    "left": 0.25,
                    "right": 0.75,
                    "top": 0.25,
                    "bottom": 0.75,
                    "feather": 0.2,
                },
                "adjust": {"exposure_ev": 0.5, "saturation": 1.0, "hue_shift": 0.0},
            }
        ]
        state = validate_grade_state(state)
        with self.assertRaises(ValueError):
            bake_grade_lut(state, 17)


class V16UiRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_v16_regressions"])

    def test_refresh_does_not_mutate_node_secondary(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.add_graph_grade_node("A")
        window.refresh()
        before = window.bridge.grade_snapshot()
        node = next(n for n in before["state"]["graph"]["nodes"] if n["type"] == 1)
        self.assertEqual(node["grade"], {})
        window.refresh()
        after = window.bridge.grade_snapshot()
        self.assertEqual(before["content_hash"], after["content_hash"])
        node = next(n for n in after["state"]["graph"]["nodes"] if n["type"] == 1)
        self.assertNotIn("secondary", node["grade"])

    def test_undo_hue_curve_does_not_extra_commit(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.hue_curve_enabled.setChecked(True)
        revision = window.bridge.grade_snapshot()["state"]["revision"]
        window._on_undo()
        state = window.bridge.grade_snapshot()
        self.assertEqual(state["state"]["revision"], revision + 1)
        self.assertFalse(state["state"]["hue_curve"]["enabled"])
        self.assertTrue(state["can_redo"])
        window._on_redo()
        state = window.bridge.grade_snapshot()
        self.assertEqual(state["state"]["revision"], revision + 2)
        self.assertTrue(state["state"]["hue_curve"]["enabled"])

    def test_node_controls_load_state_after_refresh(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        state = neutral_grade_state_v16()
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {
                    "id": 3,
                    "type": 1,
                    "name": "节点",
                    "enabled": True,
                    "mix": 0.7,
                    "grade": {"exposure_ev": 0.7, "contrast": 1.3, "saturation": 0.5},
                },
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        window.bridge.load_grade_state(validate_grade_state(state))
        window.refresh()
        panel = window.grade_panel
        self.assertAlmostEqual(panel.graph_exposure.value(), 0.7, places=2)
        self.assertAlmostEqual(panel.graph_contrast.value(), 1.3, places=2)
        self.assertAlmostEqual(panel.graph_saturation.value(), 0.5, places=2)
        self.assertAlmostEqual(panel.graph_mix.value(), 0.7, places=2)

    def test_node_secondary_spin_resets_without_layer(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.add_graph_grade_node("A")
        window.refresh()
        panel = window.grade_panel
        panel.graph_secondary_exposure.setValue(0.5)
        self.assertEqual(window.bridge.grade_snapshot()["state"]["graph"]["nodes"][2]["grade"], {})
        self.assertAlmostEqual(panel.graph_secondary_exposure.value(), 0.0, places=3)
        panel.graph_secondary_enabled.setChecked(True)
        state = window.bridge.grade_snapshot()["state"]
        node = next(n for n in state["graph"]["nodes"] if n["type"] == 1)
        self.assertAlmostEqual(node["grade"]["secondary"]["adjust"]["exposure_ev"], 0.0, places=3)
        self.assertAlmostEqual(panel.graph_secondary_exposure.value(), 0.0, places=3)

    def test_node_mask_preview_follows_layer_edits(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.add_graph_grade_node("窗口")
        window.refresh()
        state = window.bridge.grade_snapshot()["state"]
        node = next(n for n in state["graph"]["nodes"] if n["type"] == 1)
        layer = {
            "enabled": True,
            "name": "节点二级",
            "qualifier": {
                "hue_center": 0.0,
                "hue_width": 180.0,
                "sat_range": [0.0, 1.0],
                "luma_range": [0.0, 1.0],
                "softness": 0.2,
            },
            "window": {
                "enabled": True,
                "left": 0.1,
                "right": 0.5,
                "top": 0.1,
                "bottom": 0.5,
                "feather": 0.2,
            },
            "adjust": {"exposure_ev": 0.2, "saturation": 1.0, "hue_shift": 0.0},
        }
        window._apply_node_secondary_layer(node["id"], layer)
        self.assertEqual(window.grade_preview._node_mask_layer, layer)

    def test_parallel_conversion_keeps_chain_order(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        state = neutral_grade_state_v16()
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
                {"id": 4, "type": 1, "name": "后", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 2.0}},
                {"id": 3, "type": 1, "name": "先", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 1.0}},
            ],
            "edges": [
                {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
                {"from": 3, "to": 4, "fromPort": 0, "toPort": 0},
                {"from": 4, "to": 2, "fromPort": 0, "toPort": 0},
            ],
        }
        bridge.load_grade_state(state)
        bridge.make_parallel_graph()
        graph = bridge.grade_snapshot()["state"]["graph"]
        mix = next(node for node in graph["nodes"] if node["type"] == 2)
        incoming = next(
            edge for edge in graph["edges"] if edge["to"] == mix["id"] and edge["toPort"] == 0
        )
        self.assertEqual(incoming["from"], 4)


if __name__ == "__main__":
    unittest.main()
