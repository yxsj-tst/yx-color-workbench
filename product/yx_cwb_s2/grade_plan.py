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


def _has_spatial_effects(state: dict) -> bool:
    if any(_layer_spatial(layer) for layer in state.get("secondaries", [])):
        return True
    graph = state.get("graph", {})
    if not graph.get("enabled"):
        return False
    for node in graph.get("nodes", []):
        if not node.get("enabled"):
            continue
        layer = node.get("grade", {}).get("secondary")
        if layer and _layer_spatial(layer):
            return True
    return False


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
        and all(math.isclose(value, 1.0) for value in cdl["slope"])
        and all(math.isclose(value, 0.0) for value in cdl["offset"])
        and all(math.isclose(value, 1.0) for value in cdl["power"])
        and math.isclose(cdl["saturation"], 1.0)
        and math.isclose(output["black"], 0.0)
        and math.isclose(output["white"], 1.0)
        and math.isclose(output["softclip"], 0.0)
    ):
        return False
    curve = state["curve"]
    for key in ("master", "r", "g", "b"):
        points = curve[key]
        if len(points) != 2 or points[0] != [0.0, 0.0] or points[1] != [1.0, 1.0]:
            return False
    if any(layer["enabled"] and _adjustment_active(layer) for layer in state["secondaries"]):
        return False
    if state["lut"]["enabled"] or state["style_lut"]["enabled"]:
        return False
    if any(
        not (
            math.isclose(item["in"], 0.0)
            and math.isclose(item["gamma"], 1.0)
            and math.isclose(item["out"], 1.0)
        )
        for item in state["levels"].values()
    ):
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
    return not state["graph"]["enabled"]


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
