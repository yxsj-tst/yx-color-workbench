"""Compile versioned grade state into one canonical, render-independent plan."""

from __future__ import annotations

import copy
import math

from .grade_state import upgrade_grade_state, validate_grade_state


class GradePlan:
    """Canonical grade state plus capabilities shared by UI and exporters."""

    __slots__ = ("_state", "_render_state", "_is_neutral", "_has_spatial_effects")

    def __init__(
        self,
        state: dict,
        *,
        render_state: dict,
        is_neutral: bool,
        has_spatial_effects: bool,
    ):
        self._state = copy.deepcopy(state)
        self._render_state = copy.deepcopy(render_state)
        self._is_neutral = bool(is_neutral)
        self._has_spatial_effects = bool(has_spatial_effects)

    @property
    def state(self) -> dict:
        """Return an isolated copy so callers cannot mutate the compiled plan."""
        return copy.deepcopy(self._state)

    @property
    def render_state(self) -> dict:
        """Return the validated source-schema state that preserves pixel semantics."""
        return copy.deepcopy(self._render_state)

    @property
    def is_neutral(self) -> bool:
        return self._is_neutral

    @property
    def has_spatial_effects(self) -> bool:
        return self._has_spatial_effects

    @property
    def can_bake_3d_lut(self) -> bool:
        return not self._has_spatial_effects


def _adjustment_active(layer: dict) -> bool:
    adjust = layer.get("adjust", {})
    return (
        abs(float(adjust.get("exposure_ev", 0.0))) > 1e-9
        or abs(float(adjust.get("saturation", 1.0)) - 1.0) > 1e-9
        or abs(float(adjust.get("hue_shift", 0.0))) > 1e-9
    )


def _layer_spatial(layer: dict) -> bool:
    return (
        bool(layer.get("enabled"))
        and bool(layer.get("window", {}).get("enabled"))
        and _adjustment_active(layer)
    )


def _effective_graph_nodes(graph: dict) -> list[dict]:
    if not graph.get("enabled"):
        return []
    nodes = graph.get("nodes", [])
    mix_nodes = [node for node in nodes if node["type"] == 2]
    if not mix_nodes:
        return [
            node
            for node in nodes
            if node["type"] == 1 and node["enabled"] and node["mix"] > 1e-9
        ]

    mix = mix_nodes[0]
    blend = mix["mix"] if mix["enabled"] else 0.0
    input_id = next(node["id"] for node in nodes if node["type"] == 0)
    by_id = {node["id"]: node for node in nodes}
    incoming = {edge["to"]: edge for edge in graph["edges"]}
    effective: list[dict] = []
    for port, lane_weight in ((0, 1.0 - blend), (1, blend)):
        if lane_weight <= 1e-9:
            continue
        edge = next(
            item
            for item in graph["edges"]
            if item["to"] == mix["id"] and item["toPort"] == port
        )
        current = edge["from"]
        while current != input_id:
            node = by_id[current]
            if node["type"] == 1 and node["enabled"] and node["mix"] > 1e-9:
                effective.append(node)
            current = incoming[current]["from"]
    return effective


def _has_spatial_effects(state: dict) -> bool:
    if any(_layer_spatial(layer) for layer in state.get("secondaries", [])):
        return True
    for node in _effective_graph_nodes(state.get("graph", {})):
        layer = node.get("grade", {}).get("secondary")
        if layer and _layer_spatial(layer):
            return True
    return False


def _curve_neutral(curve: dict) -> bool:
    return all(
        len(curve[key]) == 2
        and curve[key][0] == [0.0, 0.0]
        and curve[key][1] == [1.0, 1.0]
        for key in ("master", "r", "g", "b")
    )


def _cdl_neutral(cdl: dict) -> bool:
    return (
        all(math.isclose(value, 1.0) for value in cdl["slope"])
        and all(math.isclose(value, 0.0) for value in cdl["offset"])
        and all(math.isclose(value, 1.0) for value in cdl["power"])
        and math.isclose(cdl["saturation"], 1.0)
    )


def _levels_neutral(levels: dict) -> bool:
    return all(
        math.isclose(item["in"], 0.0)
        and math.isclose(item["gamma"], 1.0)
        and math.isclose(item["out"], 1.0)
        for item in levels.values()
    )


def _node_neutral(node: dict) -> bool:
    grade = node["grade"]
    primary_defaults = {
        "exposure_ev": 0.0,
        "contrast": 1.0,
        "saturation": 1.0,
        "wb_temp_offset": 0.0,
    }
    if any(
        key in grade and not math.isclose(grade[key], neutral)
        for key, neutral in primary_defaults.items()
    ):
        return False
    if "curve" in grade and not _curve_neutral(grade["curve"]):
        return False
    if "cdl" in grade and not _cdl_neutral(grade["cdl"]):
        return False
    if "levels" in grade and not _levels_neutral(grade["levels"]):
        return False
    split = grade.get("split_tone")
    if split and split["enabled"] and (
        not math.isclose(split["shadow_strength"], 0.0)
        or not math.isclose(split["highlight_strength"], 0.0)
    ):
        return False
    mono = grade.get("monochrome")
    if mono and mono["enabled"] and not math.isclose(mono["amount"], 0.0):
        return False
    sectors = grade.get("hue_sectors")
    if sectors and sectors["enabled"] and any(
        not math.isclose(value, 0.0)
        for key in ("hue_shift", "saturation", "luma")
        for value in sectors[key]
    ):
        return False
    secondary = grade.get("secondary")
    if secondary and secondary["enabled"] and _adjustment_active(secondary):
        return False
    lut = grade.get("lut")
    if lut and lut["enabled"] and lut["intensity"] > 1e-9:
        return False
    return True


def _is_neutral(state: dict) -> bool:
    primary = state["primary"]
    cdl = state["cdl"]
    output = state["output"]
    inp = state["input"]
    if not (
        inp["profile"] == "rec709_sdr"
        and inp.get("range", "full") == "full"
        and math.isclose(inp["black"], 0.0)
        and math.isclose(inp["white"], 1.0)
        and math.isclose(inp["gamma"], 1.0)
        and math.isclose(inp["gain"], 1.0)
        and math.isclose(primary["exposure_ev"], 0.0)
        and math.isclose(primary["wb_temp_offset"], 0.0)
        and math.isclose(primary["contrast"], 1.0)
        and math.isclose(primary["saturation"], 1.0)
        and _cdl_neutral(cdl)
        and math.isclose(output["black"], 0.0)
        and math.isclose(output["white"], 1.0)
        and math.isclose(output["softclip"], 0.0)
    ):
        return False
    if not _curve_neutral(state["curve"]):
        return False
    if any(layer["enabled"] and _adjustment_active(layer) for layer in state["secondaries"]):
        return False
    if state["lut"]["enabled"] or state["style_lut"]["enabled"]:
        return False
    if not _levels_neutral(state["levels"]):
        return False
    for key in (
        "split_tone",
        "monochrome",
        "hue_sectors",
        "hdr_zones",
        "hue_curve",
        "chroma_luma",
        "color_warper",
    ):
        if state[key]["enabled"]:
            return False
    return all(_node_neutral(node) for node in _effective_graph_nodes(state["graph"]))


def compile_grade_plan(raw_state: dict) -> GradePlan:
    """Validate and upgrade a state, then derive its render capabilities."""
    render_state = validate_grade_state(raw_state)
    state = upgrade_grade_state(render_state)
    return GradePlan(
        state,
        render_state=render_state,
        is_neutral=_is_neutral(state),
        has_spatial_effects=_has_spatial_effects(state),
    )


__all__ = ["GradePlan", "compile_grade_plan"]
