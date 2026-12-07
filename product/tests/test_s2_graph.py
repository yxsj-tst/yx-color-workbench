"""v9 node graph: chain validation and primary-node execution."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    ProtocolError,
    neutral_grade_state_v8,
    neutral_grade_state_v9,
    neutral_grade_state_v10,
    neutral_grade_state_v11,
    upgrade_grade_state,
    validate_grade_state,
)
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402


def _node(node_id: int, node_type: int, name: str, **grade) -> dict:
    return {
        "id": node_id,
        "type": node_type,
        "name": name,
        "enabled": True,
        "mix": 1.0,
        "grade": grade,
    }


def _chain(*grade_nodes: dict) -> dict:
    nodes = [_node(1, 0, "输入")]
    edges = []
    previous = 1
    for index, grade in enumerate(grade_nodes, start=2):
        nodes.append(grade)
        edges.append({"from": previous, "to": grade["id"], "fromPort": 0, "toPort": 0})
        previous = grade["id"]
    nodes.append(_node(99, 5, "输出"))
    edges.append({"from": previous, "to": 99, "fromPort": 0, "toPort": 0})
    return {"enabled": True, "nodes": nodes, "edges": edges}


def _identity_points():
    return [[0.0, 0.0], [1.0, 1.0]]


class GraphToolNodeTests(unittest.TestCase):
    def _curve(self):
        return {
            "master": [[0.0, 0.0], [0.5, 0.8], [1.0, 1.0]],
            "r": _identity_points(),
            "g": _identity_points(),
            "b": _identity_points(),
        }

    def test_node_curve_matches_equivalent_base_curve(self):
        state = neutral_grade_state_v9()
        state["graph"] = _chain(_node(2, 1, "曲线", curve=self._curve()))
        state = validate_grade_state(state)
        reference = neutral_grade_state_v9()
        reference["curve"] = self._curve()
        reference = validate_grade_state(reference)
        graph = apply_grade_state([[0.4, 0.4, 0.4]], state)
        base = apply_grade_state([[0.4, 0.4, 0.4]], reference)
        for channel in range(3):
            self.assertAlmostEqual(graph[0][channel], base[0][channel], places=6)

    def test_node_cdl_matches_equivalent_base_cdl(self):
        cdl = {"slope": [1.1, 1.0, 0.9], "offset": [0.02, 0.0, -0.02], "power": [1.0, 1.0, 1.0], "saturation": 0.9}
        state = neutral_grade_state_v9()
        state["graph"] = _chain(_node(2, 1, "CDL", cdl=cdl))
        state = validate_grade_state(state)
        reference = neutral_grade_state_v9()
        reference["cdl"] = cdl
        reference = validate_grade_state(reference)
        graph = apply_grade_state([[0.4, 0.5, 0.6]], state)
        base = apply_grade_state([[0.4, 0.5, 0.6]], reference)
        for channel in range(3):
            self.assertAlmostEqual(graph[0][channel], base[0][channel], places=6)

    def test_node_numpy_parity_with_sections(self):
        state = neutral_grade_state_v9()
        state["graph"] = _chain(
            _node(2, 1, "曲线", curve=self._curve()),
            _node(
                3,
                1,
                "Levels",
                levels={
                    "r": {"in": 0.1, "gamma": 1.1, "out": 1.0},
                    "g": {"in": 0.0, "gamma": 1.0, "out": 1.0},
                    "b": {"in": 0.0, "gamma": 1.0, "out": 1.0},
                },
            ),
        )
        state = validate_grade_state(state)
        rng = np.random.default_rng(111)
        pixels = rng.uniform(0.0, 1.0, size=(4, 5, 3))
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )



class GraphSchemaTests(unittest.TestCase):
    def test_upgrade_v8_adds_graph_skeleton(self):
        upgraded = upgrade_grade_state(neutral_grade_state_v8())
        self.assertEqual(upgraded["schema"], SCHEMA_V16)
        self.assertFalse(upgraded["graph"]["enabled"])
        self.assertEqual(len(upgraded["graph"]["nodes"]), 2)

    def test_rejects_broken_topology(self):
        state = neutral_grade_state_v9()
        state["graph"] = _chain(_node(2, 1, "调色"))
        state["graph"]["edges"] = [{"from": 1, "to": 99, "fromPort": 0, "toPort": 0}]
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_rejects_parallel_node_type(self):
        state = neutral_grade_state_v9()
        state["graph"] = _chain(_node(2, 2, "并行"))
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)


class GraphApplyTests(unittest.TestCase):
    def _state(self) -> dict:
        state = neutral_grade_state_v9()
        state["graph"] = _chain(_node(2, 1, "曝光", exposure_ev=1.0))
        return validate_grade_state(state)

    def test_single_node_matches_primary(self):
        reference = neutral_grade_state_v9()
        reference["primary"]["exposure_ev"] = 1.0
        reference = validate_grade_state(reference)
        graph = apply_grade_state([[0.2, 0.2, 0.2]], self._state())
        base = apply_grade_state([[0.2, 0.2, 0.2]], reference)
        for channel in range(3):
            self.assertAlmostEqual(graph[0][channel], base[0][channel], places=6)

    def test_two_nodes_chain(self):
        state = neutral_grade_state_v9()
        state["graph"] = _chain(
            _node(2, 1, "曝光1", exposure_ev=1.0),
            _node(3, 1, "曝光2", exposure_ev=1.0),
        )
        state = validate_grade_state(state)
        reference = neutral_grade_state_v9()
        reference["primary"]["exposure_ev"] = 2.0
        reference = validate_grade_state(reference)
        graph = apply_grade_state([[0.2, 0.2, 0.2]], state)
        base = apply_grade_state([[0.2, 0.2, 0.2]], reference)
        for channel in range(3):
            self.assertAlmostEqual(graph[0][channel], base[0][channel], places=6)

    def test_node_mix_blends(self):
        state = neutral_grade_state_v9()
        node = _node(2, 1, "曝光", exposure_ev=2.0)
        node["mix"] = 0.5
        state["graph"] = _chain(node)
        state = validate_grade_state(state)
        out = apply_grade_state([[0.25, 0.25, 0.25]], state)
        self.assertAlmostEqual(out[0][0], 0.625, places=6)

    def test_numpy_parity(self):
        rng = np.random.default_rng(101)
        pixels = rng.uniform(0.0, 1.0, size=(5, 6, 3))
        state = neutral_grade_state_v9()
        state["graph"] = _chain(
            _node(2, 1, "曝光", exposure_ev=0.5),
            _node(3, 1, "饱和", saturation=0.6),
        )
        state = validate_grade_state(state)
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )


class GraphBridgeTests(unittest.TestCase):
    def test_add_and_remove_node_in_branch(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.make_parallel_graph()
        before = len([n for n in bridge.grade_snapshot()["state"]["graph"]["nodes"] if n["type"] == 1])
        bridge.add_graph_grade_node("B 追加", branch=1)
        state = bridge.grade_snapshot()["state"]
        after = [n for n in state["graph"]["nodes"] if n["type"] == 1]
        self.assertEqual(len(after), before + 1)
        added = next(node for node in after if node["name"] == "B 追加")
        bridge.remove_graph_grade_node(added["id"])
        state = bridge.grade_snapshot()["state"]
        self.assertEqual(
            len([n for n in state["graph"]["nodes"] if n["type"] == 1]), before
        )

    def test_make_parallel_graph_and_edit_mix(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.add_graph_grade_node("A")
        bridge.make_parallel_graph()
        state = bridge.grade_snapshot()["state"]
        mix = next(node for node in state["graph"]["nodes"] if node["type"] == 2)
        self.assertEqual(mix["inputCount"], 2)
        bridge.update_graph_node(mix["id"], "mix", 0.8)
        state = bridge.grade_snapshot()["state"]
        mix = next(node for node in state["graph"]["nodes"] if node["type"] == 2)
        self.assertAlmostEqual(mix["mix"], 0.8, places=3)

    def test_add_update_remove_node(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.add_graph_grade_node("节点 A")
        state = bridge.grade_snapshot()["state"]
        self.assertEqual(len(state["graph"]["nodes"]), 3)
        node = next(item for item in state["graph"]["nodes"] if item["type"] == 1)
        bridge.update_graph_node(node["id"], "exposure_ev", 0.7)
        state = bridge.grade_snapshot()["state"]
        node = next(item for item in state["graph"]["nodes"] if item["type"] == 1)
        self.assertAlmostEqual(node["grade"]["exposure_ev"], 0.7, places=3)
        bridge.remove_graph_grade_node(node["id"])
        self.assertEqual(len(bridge.grade_snapshot()["state"]["graph"]["nodes"]), 2)


def _parallel_graph() -> dict:
    nodes = [
        {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
        {"id": 2, "type": 1, "name": "A 曝光", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 1.0}},
        {"id": 3, "type": 1, "name": "B 单色", "enabled": True, "mix": 1.0, "grade": {"saturation": 0.0}},
        {"id": 4, "type": 2, "name": "并行混合", "enabled": True, "mix": 0.5, "grade": {}, "inputCount": 2},
        {"id": 5, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
    ]
    edges = [
        {"from": 1, "to": 2, "fromPort": 0, "toPort": 0},
        {"from": 2, "to": 4, "fromPort": 0, "toPort": 0},
        {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
        {"from": 3, "to": 4, "fromPort": 0, "toPort": 1},
        {"from": 4, "to": 5, "fromPort": 0, "toPort": 0},
    ]
    return {"enabled": True, "nodes": nodes, "edges": edges}


class ParallelGraphTests(unittest.TestCase):
    def test_parallel_graph_validates(self):
        state = neutral_grade_state_v10()
        state["graph"] = _parallel_graph()
        validated = validate_grade_state(state)
        self.assertEqual(len(validated["graph"]["nodes"]), 5)

    def test_parallel_graph_rejects_shared_branch(self):
        graph = _parallel_graph()
        graph["edges"][2]["from"] = 2
        state = neutral_grade_state_v10()
        state["graph"] = graph
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_parallel_mix_blends_two_lanes(self):
        state = neutral_grade_state_v10()
        state["graph"] = _parallel_graph()
        state = validate_grade_state(state)
        out = apply_grade_state([[0.8, 0.2, 0.2]], state)
        luma = 0.2126 * 0.8 + 0.7152 * 0.2 + 0.0722 * 0.2
        expected = [
            (0.8 * 2.0 + luma) / 2.0,
            (0.2 * 2.0 + luma) / 2.0,
            (0.2 * 2.0 + luma) / 2.0,
        ]
        for channel in range(3):
            self.assertAlmostEqual(out[0][channel], expected[channel], places=6)

    def test_parallel_numpy_parity(self):
        state = neutral_grade_state_v10()
        state["graph"] = _parallel_graph()
        state = validate_grade_state(state)
        rng = np.random.default_rng(121)
        pixels = rng.uniform(0.0, 1.0, size=(5, 4, 3))
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )



def _swap_lut(size: int = 17) -> dict:
    data = []
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                scale = size - 1
                data.append([blue / scale, green / scale, red / scale])
    return {"size": size, "data": data}


class NodeLutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_s2_node_lut"])

    def _state(self, slot: int = 0) -> dict:
        state = neutral_grade_state_v11()
        state["graph"] = _chain(
            _node(2, 1, "LUT", lut={"enabled": True, "slot": slot, "intensity": 1.0})
        )
        return validate_grade_state(state)

    def test_node_lut_uses_personal_slot(self):
        out = apply_grade_state([[0.2, 0.5, 0.8]], self._state(0), lut=_swap_lut())
        self.assertAlmostEqual(out[0][0], 0.8, places=6)
        self.assertAlmostEqual(out[0][2], 0.2, places=6)

    def test_node_lut_uses_style_slot(self):
        out = apply_grade_state(
            [[0.2, 0.5, 0.8]], self._state(1), style_lut=_swap_lut()
        )
        self.assertAlmostEqual(out[0][0], 0.8, places=6)
        self.assertAlmostEqual(out[0][2], 0.2, places=6)

    def test_node_lut_numpy_parity(self):
        state = self._state(0)
        rng = np.random.default_rng(131)
        pixels = rng.uniform(0.0, 1.0, size=(4, 5, 3))
        reference = apply_grade_state(
            pixels.reshape(-1, 3).tolist(), state, lut=_swap_lut()
        )
        fast = apply_grade_array(pixels, state, _swap_lut())
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-6
        )

    def test_rejects_bad_slot(self):
        state = neutral_grade_state_v11()
        state["graph"] = _chain(
            _node(2, 1, "LUT", lut={"enabled": True, "slot": 2, "intensity": 1.0})
        )
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_ui_node_lut_updates_bridge(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.add_graph_grade_node("LUT")
        window.refresh()
        panel = window.grade_panel
        panel.graph_lut_enabled.setChecked(True)
        panel.graph_lut_intensity.setValue(0.6)
        state = window.bridge.grade_snapshot()["state"]
        node = next(item for item in state["graph"]["nodes"] if item["type"] == 1)
        self.assertTrue(node["grade"]["lut"]["enabled"])
        self.assertAlmostEqual(node["grade"]["lut"]["intensity"], 0.6, places=2)



if __name__ == "__main__":
    unittest.main()
