"""v13 node-level secondary layer (default center window)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    ProtocolError,
    neutral_grade_state_v13,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _layer() -> dict:
    return {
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
        "adjust": {"exposure_ev": 0.7, "saturation": 1.0, "hue_shift": 0.0},
    }


def _node(node_id: int):
    return {
        "id": node_id,
        "type": 1,
        "name": "窗口节点",
        "enabled": True,
        "mix": 1.0,
        "grade": {"secondary": _layer()},
    }


def _state() -> dict:
    state = neutral_grade_state_v13()
    state["graph"] = {
        "enabled": True,
        "nodes": [
            {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
            _node(2),
            {"id": 5, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
        ],
        "edges": [
            {"from": 1, "to": 2, "fromPort": 0, "toPort": 0},
            {"from": 2, "to": 5, "fromPort": 0, "toPort": 0},
        ],
    }
    return validate_grade_state(state)


class NodeSecondaryTests(unittest.TestCase):
    def test_window_lifts_center_only(self):
        size = 8
        pixels = [[0.5, 0.5, 0.5] for _ in range(size * size)]
        out = apply_grade_state(pixels, _state(), size=(size, size))
        center = out[4 * size + 4]
        corner = out[0]
        self.assertGreater(center[0], 0.5)
        self.assertAlmostEqual(corner[0], 0.5, places=6)

    def test_numpy_parity(self):
        pixels = np.full((8, 8, 3), 0.5)
        state = _state()
        reference = apply_grade_state(
            pixels.reshape(-1, 3).tolist(), state, size=(8, 8)
        )
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )

    def test_invalid_secondary_rejected(self):
        state = neutral_grade_state_v13()
        node = _node(2)
        node["grade"]["secondary"]["window"]["left"] = 2.0
        state["graph"] = {
            "enabled": True,
            "nodes": [
                {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
                node,
                {"id": 5, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
            ],
            "edges": [
                {"from": 1, "to": 2, "fromPort": 0, "toPort": 0},
                {"from": 2, "to": 5, "fromPort": 0, "toPort": 0},
            ],
        }
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)


class NodeSecondaryUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_node_secondary"])

    def test_toggle_creates_layer(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.add_graph_grade_node("窗口")
        window.refresh()
        panel = window.grade_panel
        panel.graph_secondary_enabled.setChecked(True)
        state = window.bridge.grade_snapshot()["state"]
        node = next(item for item in state["graph"]["nodes"] if item["type"] == 1)
        self.assertTrue(node["grade"]["secondary"]["enabled"])
        self.assertEqual(state["graph"]["enabled"], False)


class NodeSecondaryBridgeTests(unittest.TestCase):
    def test_layer_edit_updates_state(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.add_graph_grade_node("窗口")
        node = next(
            n for n in bridge.grade_snapshot()["state"]["graph"]["nodes"] if n["type"] == 1
        )
        layer = _layer()
        layer["window"]["left"] = 0.1
        layer["window"]["feather"] = 0.4
        bridge.set_graph_node_secondary_layer(node["id"], layer)
        saved = next(
            n
            for n in bridge.grade_snapshot()["state"]["graph"]["nodes"]
            if n["type"] == 1
        )["grade"]["secondary"]
        self.assertAlmostEqual(saved["window"]["left"], 0.1, places=3)
        self.assertAlmostEqual(saved["window"]["feather"], 0.4, places=3)

    def test_dialog_constructs_with_layer(self):
        from yx_cwb_ui.app import create_app
        from yx_cwb_ui.node_secondary_dialog import NodeSecondaryDialog

        app = create_app(["test_node_secondary_dialog"])
        dialog = NodeSecondaryDialog(_layer())
        self.assertIsNotNone(dialog.panel)
        dialog.close()
        self.assertIsNotNone(app)



if __name__ == "__main__":
    unittest.main()
