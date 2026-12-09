"""Versioned grade_state: v0 (legacy) and v1 (curves + LUT reference).

v1 adds a master/RGB curve stage and a real .cube LUT reference.  The actual LUT
data is supplied by the caller, so the state stays small and hashable.  v0 is
kept verbatim for historical evidence and backup/restore compatibility; new
edits use v1 via ``neutral_grade_state_v1``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re

from .protocol import ProtocolError, as_bool, as_number, exact_fields, require, rgb_triple

SCHEMA = "yx-color-workbench.grade-state.v0"
SCHEMA_V1 = "yx-color-workbench.grade-state.v1"
SCHEMA_V2 = "yx-color-workbench.grade-state.v2"
SCHEMA_V3 = "yx-color-workbench.grade-state.v3"
SCHEMA_V4 = "yx-color-workbench.grade-state.v4"
SCHEMA_V5 = "yx-color-workbench.grade-state.v5"
SCHEMA_V6 = "yx-color-workbench.grade-state.v6"
SCHEMA_V7 = "yx-color-workbench.grade-state.v7"
SCHEMA_V8 = "yx-color-workbench.grade-state.v8"
SCHEMA_V9 = "yx-color-workbench.grade-state.v9"
SCHEMA_V10 = "yx-color-workbench.grade-state.v10"
SCHEMA_V11 = "yx-color-workbench.grade-state.v11"
SCHEMA_V12 = "yx-color-workbench.grade-state.v12"
SCHEMA_V13 = "yx-color-workbench.grade-state.v13"
SCHEMA_V14 = "yx-color-workbench.grade-state.v14"
SCHEMA_V15 = "yx-color-workbench.grade-state.v15"
SCHEMA_V16 = "yx-color-workbench.grade-state.v16"
WARPER_RINGS = 3
WARPER_ANCHORS = 6
CHROMA_LUMA_GRID = 4
HUE_CURVE_STOPS = 5
HDR_ZONES = 6
HUE_SECTORS = 18
MAX_SECONDARIES = 4
INPUT_PROFILES = frozenset(
    {
        "unconfirmed",
        "rec709_sdr",
        "slog2_sgamut",
        "slog3_sgamut3_cine",
        "hlg_bt2100",
        "s_cinetone_look",
    }
)
LUT_SIZES = frozenset({17, 33, 65})  # bake targets
LUT_SIZE_MIN = 2
LUT_SIZE_MAX = 129
MAX_CURVE_POINTS = 17

_ROOT_V0 = {"schema", "revision", "input", "primary", "cdl", "lut", "output"}
_ROOT_V1 = {"schema", "revision", "input", "primary", "curve", "cdl", "lut", "output"}
_ROOT_V2 = _ROOT_V1 | {"secondaries"}
_ROOT_V3 = _ROOT_V2
_ROOT_V4 = _ROOT_V3
_ROOT_V5 = _ROOT_V4 | {"levels", "split_tone", "monochrome"}
_ROOT_V6 = _ROOT_V5 | {"hue_sectors"}
_ROOT_V7 = _ROOT_V6 | {"style_lut"}
_ROOT_V8 = _ROOT_V7
_ROOT_V9 = _ROOT_V8 | {"graph"}
_ROOT_V10 = _ROOT_V9
_ROOT_V11 = _ROOT_V10
_ROOT_V12 = _ROOT_V11 | {"hdr_zones"}
_ROOT_V13 = _ROOT_V12
_ROOT_V14 = _ROOT_V13 | {"hue_curve"}
_ROOT_V15 = _ROOT_V14 | {"chroma_luma"}
_ROOT_V16 = _ROOT_V15 | {"color_warper"}
_RANGE_VALUES = frozenset({"full", "limited"})
_SECONDARY = {"enabled", "name", "qualifier", "window", "adjust"}
_QUALIFIER = {"hue_center", "hue_width", "sat_range", "luma_range", "softness"}
_WINDOW = {"enabled", "left", "right", "top", "bottom", "feather"}
_ADJUST = {"exposure_ev", "saturation"}
_ADJUST_V3 = _ADJUST | {"hue_shift"}
_INPUT = {"profile", "black", "white", "gamma", "gain"}
_PRIMARY = {"exposure_ev", "wb_temp_offset", "contrast", "saturation"}
_CURVE = {"master", "r", "g", "b"}
_CDL = {"slope", "offset", "power", "saturation"}
_LUT_V0 = {"enabled", "intensity"}
_LUT_V1 = {"enabled", "intensity", "name", "sha256", "size"}
_LUT_V2 = _LUT_V1 | {"domain_min", "domain_max"}
_OUTPUT = {"black", "white", "softclip"}
HEX64 = re.compile(r"[0-9a-f]{64}")
IDENTITY_CURVE = ((0.0, 0.0), (1.0, 1.0))


def _identity_points() -> list[list[float]]:
    return [[0.0, 0.0], [1.0, 1.0]]


def neutral_grade_state(*, revision: int = 0) -> dict:
    """Legacy v0 neutral state; kept for historical evidence and old backups."""
    require(type(revision) is int and 0 <= revision < 2**63, "revision out of range")
    return {
        "schema": SCHEMA,
        "revision": revision,
        "input": {
            "profile": "rec709_sdr",
            "black": 0.0,
            "white": 1.0,
            "gamma": 1.0,
            "gain": 1.0,
        },
        "primary": {
            "exposure_ev": 0.0,
            "wb_temp_offset": 0.0,
            "contrast": 1.0,
            "saturation": 1.0,
        },
        "cdl": {
            "slope": [1.0, 1.0, 1.0],
            "offset": [0.0, 0.0, 0.0],
            "power": [1.0, 1.0, 1.0],
            "saturation": 1.0,
        },
        "lut": {"enabled": False, "intensity": 0.0},
        "output": {"black": 0.0, "white": 1.0, "softclip": 0.0},
    }


def neutral_hue_sectors() -> dict:
    return {
        "enabled": False,
        "hue_shift": [0.0] * HUE_SECTORS,
        "saturation": [0.0] * HUE_SECTORS,
        "luma": [0.0] * HUE_SECTORS,
    }


def neutral_grade_state_v16(*, revision: int = 0) -> dict:
    """Current neutral state: v15 plus the ColorWarper."""
    state = neutral_grade_state_v15(revision=revision)
    state["schema"] = SCHEMA_V16
    state["color_warper"] = neutral_color_warper()
    return state


def neutral_grade_state_v15(*, revision: int = 0) -> dict:
    """Current neutral state: v14 plus the Chroma-Luma 4x4 grid."""
    state = neutral_grade_state_v14(revision=revision)
    state["schema"] = SCHEMA_V15
    state["chroma_luma"] = neutral_chroma_luma()
    return state


def neutral_grade_state_v14(*, revision: int = 0) -> dict:
    """Current neutral state: v13 plus a hue rotation curve."""
    state = neutral_grade_state_v13(revision=revision)
    state["schema"] = SCHEMA_V14
    state["hue_curve"] = neutral_hue_curve()
    return state


def neutral_grade_state_v13(*, revision: int = 0) -> dict:
    """Current neutral state: v12 plus node-level secondary layers."""
    state = neutral_grade_state_v12(revision=revision)
    state["schema"] = SCHEMA_V13
    return state


def neutral_grade_state_v12(*, revision: int = 0) -> dict:
    """Current neutral state: v11 plus HDR zone controls."""
    state = neutral_grade_state_v11(revision=revision)
    state["schema"] = SCHEMA_V12
    state["hdr_zones"] = neutral_hdr_zones()
    return state


def neutral_grade_state_v11(*, revision: int = 0) -> dict:
    """Current neutral state: v10 plus node-level LUT references."""
    state = neutral_grade_state_v10(revision=revision)
    state["schema"] = SCHEMA_V11
    return state


def neutral_grade_state_v10(*, revision: int = 0) -> dict:
    """Current neutral state: v9 plus the parallel-mix graph option."""
    state = neutral_grade_state_v9(revision=revision)
    state["schema"] = SCHEMA_V10
    return state


def neutral_grade_state_v9(*, revision: int = 0) -> dict:
    """Current neutral state: v8 plus a node-graph skeleton."""
    state = neutral_grade_state_v8(revision=revision)
    state["schema"] = SCHEMA_V9
    state["graph"] = neutral_graph()
    return state


def neutral_grade_state_v8(*, revision: int = 0) -> dict:
    """Current neutral state: v7 plus LUT input domains."""
    state = neutral_grade_state_v7(revision=revision)
    state["schema"] = SCHEMA_V8
    for key in ("lut", "style_lut"):
        state[key]["domain_min"] = [0.0, 0.0, 0.0]
        state[key]["domain_max"] = [1.0, 1.0, 1.0]
    return state


def neutral_grade_state_v7(*, revision: int = 0) -> dict:
    """Current neutral state: v6 plus a second style LUT slot."""
    state = neutral_grade_state_v6(revision=revision)
    state["schema"] = SCHEMA_V7
    state["style_lut"] = {
        "enabled": False,
        "intensity": 0.0,
        "name": "",
        "sha256": "",
        "size": 0,
    }
    return state


def neutral_grade_state_v6(*, revision: int = 0) -> dict:
    """Current neutral state: v5 plus 18 hue sectors."""
    state = neutral_grade_state_v5(revision=revision)
    state["schema"] = SCHEMA_V6
    state["hue_sectors"] = neutral_hue_sectors()
    return state


def neutral_grade_state_v5(*, revision: int = 0) -> dict:
    """Current neutral state: v4 plus Levels, split tone and monochrome."""
    state = neutral_grade_state_v4(revision=revision)
    state["schema"] = SCHEMA_V5
    state["levels"] = {
        channel: {"in": 0.0, "gamma": 1.0, "out": 1.0}
        for channel in ("r", "g", "b")
    }
    state["split_tone"] = {
        "enabled": False,
        "shadow_hue": 210.0,
        "shadow_strength": 0.0,
        "highlight_hue": 45.0,
        "highlight_strength": 0.0,
        "balance": 0.5,
    }
    state["monochrome"] = {"enabled": False, "amount": 1.0}
    return state


def neutral_grade_state_v4(*, revision: int = 0) -> dict:
    """Current neutral state: v3 secondaries plus an explicit input range."""
    state = neutral_grade_state_v3(revision=revision)
    state["schema"] = SCHEMA_V4
    state["input"]["range"] = "full"
    return state


def neutral_grade_state_v3(*, revision: int = 0) -> dict:
    """Current neutral state: v2 secondaries plus per-layer hue shift."""
    state = neutral_grade_state_v2(revision=revision)
    state["schema"] = SCHEMA_V3
    return state


def neutral_grade_state_v2(*, revision: int = 0) -> dict:
    """Current neutral state: v1 grading plus an empty secondary list."""
    state = neutral_grade_state_v1(revision=revision)
    state["schema"] = SCHEMA_V2
    state["secondaries"] = []
    return state


def neutral_grade_state_v1(*, revision: int = 0) -> dict:
    """New v1 neutral state: identity curves and no LUT reference."""
    state = neutral_grade_state(revision=revision)
    state["schema"] = SCHEMA_V1
    state["curve"] = {
        "master": _identity_points(),
        "r": _identity_points(),
        "g": _identity_points(),
        "b": _identity_points(),
    }
    state["lut"] = {
        "enabled": False,
        "intensity": 0.0,
        "name": "",
        "sha256": "",
        "size": 0,
    }
    return state


def _curve_points(value, label: str) -> list[list[float]]:
    require(type(value) is list, f"{label} must be a list")
    require(2 <= len(value) <= MAX_CURVE_POINTS, f"{label} point count out of range")
    points: list[list[float]] = []
    for index, point in enumerate(value):
        require(type(point) is list and len(point) == 2, f"{label}[{index}] must be [x,y]")
        x = as_number(point[0], label=f"{label}[{index}].x")
        y = as_number(point[1], label=f"{label}[{index}].y")
        require(0.0 <= x <= 1.0 and 0.0 <= y <= 1.0, f"{label}[{index}] out of range")
        if points:
            require(x > points[-1][0], f"{label} x must increase")
        points.append([x, y])
    require(points[0][0] == 0.0, f"{label} must start at x=0")
    require(points[-1][0] == 1.0, f"{label} must end at x=1")
    return points


def _validate_range_pair(value, label: str) -> list[float]:
    require(type(value) is list and len(value) == 2, f"{label} must be [min,max]")
    low = as_number(value[0], label=f"{label}.min")
    high = as_number(value[1], label=f"{label}.max")
    require(0.0 <= low <= high <= 1.0, f"{label} out of range")
    return [low, high]


def _validate_secondary(raw, index: int, with_hue_shift: bool = False) -> dict:
    label = f"secondaries[{index}]"
    exact_fields(raw, _SECONDARY, label)
    enabled = as_bool(raw["enabled"], label=f"{label}.enabled")
    name = raw["name"]
    require(type(name) is str and len(name) <= 32, f"{label}.name must be a short string")
    qualifier = raw["qualifier"]
    exact_fields(qualifier, _QUALIFIER, f"{label}.qualifier")
    hue_center = as_number(qualifier["hue_center"], label=f"{label}.hue_center")
    hue_width = as_number(qualifier["hue_width"], label=f"{label}.hue_width")
    softness = as_number(qualifier["softness"], label=f"{label}.softness")
    require(0.0 <= hue_center <= 360.0, f"{label}.hue_center out of range")
    require(0.0 <= hue_width <= 180.0, f"{label}.hue_width out of range")
    require(0.0 <= softness <= 1.0, f"{label}.softness out of range")
    sat_range = _validate_range_pair(qualifier["sat_range"], f"{label}.sat_range")
    luma_range = _validate_range_pair(qualifier["luma_range"], f"{label}.luma_range")
    window = raw["window"]
    exact_fields(window, _WINDOW, f"{label}.window")
    window_enabled = as_bool(window["enabled"], label=f"{label}.window.enabled")
    left = as_number(window["left"], label=f"{label}.window.left")
    right = as_number(window["right"], label=f"{label}.window.right")
    top = as_number(window["top"], label=f"{label}.window.top")
    bottom = as_number(window["bottom"], label=f"{label}.window.bottom")
    feather = as_number(window["feather"], label=f"{label}.window.feather")
    require(0.0 <= left < right <= 1.0, f"{label}.window left/right out of range")
    require(0.0 <= top < bottom <= 1.0, f"{label}.window top/bottom out of range")
    require(0.0 <= feather <= 1.0, f"{label}.window.feather out of range")
    adjust = raw["adjust"]
    exact_fields(adjust, _ADJUST_V3 if with_hue_shift else _ADJUST, f"{label}.adjust")
    exposure = as_number(adjust["exposure_ev"], label=f"{label}.adjust.exposure_ev")
    saturation = as_number(adjust["saturation"], label=f"{label}.adjust.saturation")
    require(-4.0 <= exposure <= 4.0, f"{label}.adjust.exposure_ev out of range")
    require(0.0 <= saturation <= 4.0, f"{label}.adjust.saturation out of range")
    hue_shift = 0.0
    if with_hue_shift:
        hue_shift = as_number(adjust["hue_shift"], label=f"{label}.adjust.hue_shift")
        require(-180.0 <= hue_shift <= 180.0, f"{label}.adjust.hue_shift out of range")
    return {
        "enabled": enabled,
        "name": name,
        "qualifier": {
            "hue_center": hue_center,
            "hue_width": hue_width,
            "sat_range": sat_range,
            "luma_range": luma_range,
            "softness": softness,
        },
        "window": {
            "enabled": window_enabled,
            "left": left,
            "right": right,
            "top": top,
            "bottom": bottom,
            "feather": feather,
        },
        "adjust": {
            "exposure_ev": exposure,
            "saturation": saturation,
            **({"hue_shift": hue_shift} if with_hue_shift else {}),
        },
    }


def _validate_level_channel(raw, label: str) -> dict:
    exact_fields(raw, {"in", "gamma", "out"}, label)
    low = as_number(raw["in"], label=f"{label}.in")
    gamma = as_number(raw["gamma"], label=f"{label}.gamma")
    high = as_number(raw["out"], label=f"{label}.out")
    require(0.0 <= low < 1.0, f"{label}.in out of range")
    require(0.1 <= gamma <= 10.0, f"{label}.gamma out of range")
    require(0.0 < high <= 4.0, f"{label}.out out of range")
    return {"in": low, "gamma": gamma, "out": high}


def _validate_levels(raw) -> dict:
    exact_fields(raw, {"r", "g", "b"}, "levels")
    return {
        channel: _validate_level_channel(raw[channel], f"levels.{channel}")
        for channel in ("r", "g", "b")
    }


def _validate_split_tone(raw) -> dict:
    exact_fields(
        raw,
        {"enabled", "shadow_hue", "shadow_strength", "highlight_hue", "highlight_strength", "balance"},
        "split_tone",
    )
    enabled = as_bool(raw["enabled"], label="split_tone.enabled")
    shadow_hue = as_number(raw["shadow_hue"], label="split_tone.shadow_hue")
    shadow_strength = as_number(raw["shadow_strength"], label="split_tone.shadow_strength")
    highlight_hue = as_number(raw["highlight_hue"], label="split_tone.highlight_hue")
    highlight_strength = as_number(raw["highlight_strength"], label="split_tone.highlight_strength")
    balance = as_number(raw["balance"], label="split_tone.balance")
    require(0.0 <= shadow_hue <= 360.0, "split_tone.shadow_hue out of range")
    require(0.0 <= highlight_hue <= 360.0, "split_tone.highlight_hue out of range")
    require(0.0 <= shadow_strength <= 1.0, "split_tone.shadow_strength out of range")
    require(0.0 <= highlight_strength <= 1.0, "split_tone.highlight_strength out of range")
    require(0.0 <= balance <= 1.0, "split_tone.balance out of range")
    return {
        "enabled": enabled,
        "shadow_hue": shadow_hue,
        "shadow_strength": shadow_strength,
        "highlight_hue": highlight_hue,
        "highlight_strength": highlight_strength,
        "balance": balance,
    }


def _validate_monochrome(raw) -> dict:
    exact_fields(raw, {"enabled", "amount"}, "monochrome")
    enabled = as_bool(raw["enabled"], label="monochrome.enabled")
    amount = as_number(raw["amount"], label="monochrome.amount")
    require(0.0 <= amount <= 1.0, "monochrome.amount out of range")
    return {"enabled": enabled, "amount": amount}


def _sector_values(value, label: str, low: float, high: float) -> list[float]:
    require(type(value) is list and len(value) == HUE_SECTORS, f"{label} needs {HUE_SECTORS} values")
    values = [as_number(item, label=label) for item in value]
    require(all(low <= item <= high for item in values), f"{label} out of range")
    return values


def _validate_hue_sectors(raw) -> dict:
    exact_fields(raw, {"enabled", "hue_shift", "saturation", "luma"}, "hue_sectors")
    enabled = as_bool(raw["enabled"], label="hue_sectors.enabled")
    return {
        "enabled": enabled,
        "hue_shift": _sector_values(raw["hue_shift"], "hue_sectors.hue_shift", -60.0, 60.0),
        "saturation": _sector_values(raw["saturation"], "hue_sectors.saturation", -1.0, 1.0),
        "luma": _sector_values(raw["luma"], "hue_sectors.luma", -1.0, 1.0),
    }


def neutral_hdr_zones() -> dict:
    return {
        "enabled": False,
        "peak_nits": 1000.0,
        "protect": True,
        "exposure": [0.0] * HDR_ZONES,
        "saturation": [1.0] * HDR_ZONES,
    }


def _validate_hdr_zones(raw) -> dict:
    exact_fields(raw, {"enabled", "peak_nits", "protect", "exposure", "saturation"}, "hdr_zones")
    enabled = as_bool(raw["enabled"], label="hdr_zones.enabled")
    peak = as_number(raw["peak_nits"], label="hdr_zones.peak_nits")
    require(100.0 <= peak <= 4000.0, "hdr_zones.peak_nits out of range")
    protect = as_bool(raw["protect"], label="hdr_zones.protect")
    exposure = raw["exposure"]
    saturation = raw["saturation"]
    require(type(exposure) is list and len(exposure) == HDR_ZONES, "hdr_zones.exposure needs 6 values")
    require(type(saturation) is list and len(saturation) == HDR_ZONES, "hdr_zones.saturation needs 6 values")
    exposure_values = [as_number(item, label="hdr_zones.exposure") for item in exposure]
    saturation_values = [as_number(item, label="hdr_zones.saturation") for item in saturation]
    require(all(-4.0 <= item <= 4.0 for item in exposure_values), "hdr_zones.exposure out of range")
    require(all(0.0 <= item <= 4.0 for item in saturation_values), "hdr_zones.saturation out of range")
    return {
        "enabled": enabled,
        "peak_nits": peak,
        "protect": protect,
        "exposure": exposure_values,
        "saturation": saturation_values,
    }


def neutral_hue_curve() -> dict:
    return {"enabled": False, "shifts": [0.0] * HUE_CURVE_STOPS}


def _validate_hue_curve(raw) -> dict:
    exact_fields(raw, {"enabled", "shifts"}, "hue_curve")
    enabled = as_bool(raw["enabled"], label="hue_curve.enabled")
    shifts = raw["shifts"]
    require(
        type(shifts) is list and len(shifts) == HUE_CURVE_STOPS,
        "hue_curve.shifts needs 5 values",
    )
    values = [as_number(item, label="hue_curve.shifts") for item in shifts]
    require(all(-180.0 <= item <= 180.0 for item in values), "hue_curve.shifts out of range")
    return {"enabled": enabled, "shifts": values}


def neutral_chroma_luma() -> dict:
    points = CHROMA_LUMA_GRID * CHROMA_LUMA_GRID
    return {
        "enabled": False,
        "cb": [0.0] * points,
        "cr": [0.0] * points,
        "luma": [0.0] * points,
    }


def _validate_chroma_luma(raw) -> dict:
    exact_fields(raw, {"enabled", "cb", "cr", "luma"}, "chroma_luma")
    enabled = as_bool(raw["enabled"], label="chroma_luma.enabled")
    points = CHROMA_LUMA_GRID * CHROMA_LUMA_GRID
    result = {"enabled": enabled}
    for key in ("cb", "cr", "luma"):
        values = raw[key]
        require(type(values) is list and len(values) == points, f"chroma_luma.{key} needs 16 values")
        numbers = [as_number(item, label=f"chroma_luma.{key}") for item in values]
        require(all(-0.25 <= item <= 0.25 for item in numbers), f"chroma_luma.{key} out of range")
        result[key] = numbers
    return result


def neutral_color_warper() -> dict:
    return {
        "enabled": False,
        "amount": 1.0,
        "rings": [
            {
                "sat_level": level,
                "hue_shift": [0.0] * WARPER_ANCHORS,
                "sat_scale": [1.0] * WARPER_ANCHORS,
            }
            for level in (0.25, 0.6, 1.0)
        ],
    }


def _validate_color_warper(raw) -> dict:
    exact_fields(raw, {"enabled", "amount", "rings"}, "color_warper")
    enabled = as_bool(raw["enabled"], label="color_warper.enabled")
    amount = as_number(raw["amount"], label="color_warper.amount")
    require(0.0 <= amount <= 1.0, "color_warper.amount out of range")
    rings_raw = raw["rings"]
    require(type(rings_raw) is list and len(rings_raw) == WARPER_RINGS, "color_warper.rings needs 3")
    rings = []
    for index, ring_raw in enumerate(rings_raw):
        label = f"color_warper.rings[{index}]"
        exact_fields(ring_raw, {"sat_level", "hue_shift", "sat_scale"}, label)
        level = as_number(ring_raw["sat_level"], label=f"{label}.sat_level")
        require(0.0 <= level <= 1.0, f"{label}.sat_level out of range")
        shifts = ring_raw["hue_shift"]
        scales = ring_raw["sat_scale"]
        require(type(shifts) is list and len(shifts) == WARPER_ANCHORS, f"{label}.hue_shift needs 6")
        require(type(scales) is list and len(scales) == WARPER_ANCHORS, f"{label}.sat_scale needs 6")
        shift_values = [as_number(item, label=f"{label}.hue_shift") for item in shifts]
        scale_values = [as_number(item, label=f"{label}.sat_scale") for item in scales]
        require(all(-60.0 <= item <= 60.0 for item in shift_values), f"{label}.hue_shift out of range")
        require(all(0.0 <= item <= 2.0 for item in scale_values), f"{label}.sat_scale out of range")
        rings.append({"sat_level": level, "hue_shift": shift_values, "sat_scale": scale_values})
    return {"enabled": enabled, "amount": amount, "rings": rings}


def _validate_secondaries(raw, with_hue_shift: bool = False) -> list[dict]:
    require(type(raw) is list and len(raw) <= MAX_SECONDARIES, "secondaries out of range")
    return [
        _validate_secondary(item, index, with_hue_shift)
        for index, item in enumerate(raw)
    ]


def _validate_curve(raw) -> dict:
    exact_fields(raw, _CURVE, "curve")
    return {
        "master": _curve_points(raw["master"], "curve.master"),
        "r": _curve_points(raw["r"], "curve.r"),
        "g": _curve_points(raw["g"], "curve.g"),
        "b": _curve_points(raw["b"], "curve.b"),
    }


def _validate_input(raw, with_range: bool = False) -> dict:
    exact_fields(raw, _INPUT | ({"range"} if with_range else set()), "input")
    require(type(raw["profile"]) is str, "input.profile must be a string")
    require(raw["profile"] in INPUT_PROFILES, "unsupported input profile")
    black = as_number(raw["black"], label="input.black")
    white = as_number(raw["white"], label="input.white")
    gamma = as_number(raw["gamma"], label="input.gamma")
    gain = as_number(raw["gain"], label="input.gain")
    require(0.0 <= black <= 1.0, "input.black out of range")
    require(0.0 <= white <= 1.0, "input.white out of range")
    require(white > black, "input.white must be > input.black")
    require(0.1 <= gamma <= 4.0, "input.gamma out of range")
    require(0.0 < gain <= 16.0, "input.gain out of range")
    result = {
        "profile": raw["profile"],
        "black": black,
        "white": white,
        "gamma": gamma,
        "gain": gain,
    }
    if with_range:
        require(type(raw["range"]) is str and raw["range"] in _RANGE_VALUES, "input.range unsupported")
        result["range"] = raw["range"]
    return result


def _validate_primary(raw) -> dict:
    exact_fields(raw, _PRIMARY, "primary")
    exposure = as_number(raw["exposure_ev"], label="primary.exposure_ev")
    wb = as_number(raw["wb_temp_offset"], label="primary.wb_temp_offset")
    contrast = as_number(raw["contrast"], label="primary.contrast")
    sat = as_number(raw["saturation"], label="primary.saturation")
    require(0.0 < contrast <= 8.0, "primary.contrast out of range")
    require(0.0 <= sat <= 8.0, "primary.saturation out of range")
    require(-8.0 <= exposure <= 8.0, "primary.exposure_ev out of range")
    require(-1.0 <= wb <= 1.0, "primary.wb_temp_offset out of range")
    return {"exposure_ev": exposure, "wb_temp_offset": wb, "contrast": contrast, "saturation": sat}


def _validate_cdl(raw) -> dict:
    exact_fields(raw, _CDL, "cdl")
    slope = rgb_triple(raw["slope"], label="cdl.slope")
    offset = rgb_triple(raw["offset"], label="cdl.offset")
    power = rgb_triple(raw["power"], label="cdl.power")
    sat = as_number(raw["saturation"], label="cdl.saturation")
    require(all(0.0 < c <= 16.0 for c in slope), "cdl.slope out of range")
    require(all(-1.0 <= c <= 1.0 for c in offset), "cdl.offset out of range")
    require(all(0.0 < c <= 8.0 for c in power), "cdl.power out of range")
    require(0.0 <= sat <= 8.0, "cdl.saturation out of range")
    return {"slope": list(slope), "offset": list(offset), "power": list(power), "saturation": sat}


def _validate_output(raw) -> dict:
    exact_fields(raw, _OUTPUT, "output")
    out_black = as_number(raw["black"], label="output.black")
    out_white = as_number(raw["white"], label="output.white")
    softclip = as_number(raw["softclip"], label="output.softclip")
    require(0.0 <= out_black <= 1.0, "output.black out of range")
    require(0.0 <= out_white <= 1.0, "output.white out of range")
    require(out_white > out_black, "output.white must be > output.black")
    require(0.0 <= softclip <= 1.0, "output.softclip must be in [0,1]")
    require(softclip <= (out_white - out_black), "output.softclip larger than output span")
    return {"black": out_black, "white": out_white, "softclip": softclip}


def _validate_lut_v0(raw) -> dict:
    exact_fields(raw, _LUT_V0, "lut")
    enabled = as_bool(raw["enabled"], label="lut.enabled")
    intensity = as_number(raw["intensity"], label="lut.intensity")
    require(0.0 <= intensity <= 1.0, "lut.intensity must be in [0,1]")
    return {"enabled": enabled, "intensity": intensity}


def _validate_lut_v1(raw, label: str = "lut") -> dict:
    exact_fields(raw, _LUT_V1, label)
    enabled = as_bool(raw["enabled"], label="lut.enabled")
    intensity = as_number(raw["intensity"], label="lut.intensity")
    require(0.0 <= intensity <= 1.0, "lut.intensity must be in [0,1]")
    name = raw["name"]
    require(type(name) is str and len(name) <= 128, "lut.name must be a short string")
    sha = raw["sha256"]
    require(type(sha) is str, "lut.sha256 must be a string")
    sha = sha.lower()
    require(sha == "" or bool(HEX64.fullmatch(sha)), "lut.sha256 must be empty or 64 hex")
    size = raw["size"]
    require(
        type(size) is int and (size == 0 or LUT_SIZE_MIN <= size <= LUT_SIZE_MAX),
        "lut.size unsupported",
    )
    if enabled:
        require(bool(sha) and size != 0 and bool(name.strip()), "enabled LUT needs name, sha256 and size")
    return {"enabled": enabled, "intensity": intensity, "name": name, "sha256": sha, "size": size}


def _domain_triple(raw, label: str) -> list[float]:
    require(type(raw) is list and len(raw) == 3, f"{label} must be 3 numbers")
    values = [as_number(item, label=label) for item in raw]
    require(all(0.0 <= item <= 1.0 for item in values), f"{label} out of range")
    return values


def _validate_lut_v2(raw) -> dict:
    exact_fields(raw, _LUT_V2, "lut")
    base = _validate_lut_v1({key: raw[key] for key in _LUT_V1})
    low = _domain_triple(raw["domain_min"], "lut.domain_min")
    high = _domain_triple(raw["domain_max"], "lut.domain_max")
    require(all(low[i] < high[i] for i in range(3)), "lut domain min must be < max")
    base["domain_min"] = low
    base["domain_max"] = high
    return base


def neutral_graph() -> dict:
    return {
        "enabled": False,
        "nodes": [
            {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
            {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
        ],
        "edges": [{"from": 1, "to": 2, "fromPort": 0, "toPort": 0}],
    }


_GRAPH_GRADE = {
    "exposure_ev",
    "contrast",
    "saturation",
    "wb_temp_offset",
    "curve",
    "cdl",
    "levels",
    "split_tone",
    "monochrome",
    "hue_sectors",
    "lut",
    "secondary",
}


def _validate_node_lut(raw) -> dict:
    exact_fields(raw, {"enabled", "slot", "intensity"}, "graph node lut")
    enabled = as_bool(raw["enabled"], label="node lut enabled")
    slot = raw["slot"]
    require(type(slot) is int and slot in (0, 1), "node lut slot must be 0 or 1")
    intensity = as_number(raw["intensity"], label="node lut intensity")
    require(0.0 <= intensity <= 1.0, "node lut intensity out of range")
    return {"enabled": enabled, "slot": slot, "intensity": intensity}


def _validate_graph_node(raw, index: int) -> dict:
    label = f"graph.nodes[{index}]"
    node_type = raw["type"]
    fields = {"id", "type", "name", "enabled", "mix", "grade"}
    if node_type == 2:
        fields = fields | {"inputCount"}
    exact_fields(raw, fields, label)
    node_id = raw["id"]
    require(type(node_id) is int and 1 <= node_id <= 999, f"{label}.id out of range")
    require(type(node_type) is int and node_type in (0, 1, 2, 5), f"{label}.type unsupported")
    name = raw["name"]
    require(type(name) is str and len(name) <= 32, f"{label}.name must be short")
    enabled = as_bool(raw["enabled"], label=f"{label}.enabled")
    mix = as_number(raw["mix"], label=f"{label}.mix")
    require(0.0 <= mix <= 1.0, f"{label}.mix out of range")
    grade_raw = raw["grade"]
    require(type(grade_raw) is dict, f"{label}.grade must be object")
    require(set(grade_raw).issubset(_GRAPH_GRADE), f"{label}.grade has unknown keys")
    input_count = None
    if node_type == 2:
        input_count = raw["inputCount"]
        require(type(input_count) is int and input_count == 2, f"{label}.inputCount must be 2 for now")
        require(not grade_raw, f"{label}.grade must be empty for a mix node")
    grade: dict = {}
    for key, value in grade_raw.items():
        if key == "curve":
            grade[key] = _validate_curve(value)
        elif key == "cdl":
            grade[key] = _validate_cdl(value)
        elif key == "levels":
            grade[key] = _validate_levels(value)
        elif key == "split_tone":
            grade[key] = _validate_split_tone(value)
        elif key == "monochrome":
            grade[key] = _validate_monochrome(value)
        elif key == "hue_sectors":
            grade[key] = _validate_hue_sectors(value)
        elif key == "lut":
            grade[key] = _validate_node_lut(value)
        elif key == "secondary":
            grade[key] = _validate_secondary(value, 0, with_hue_shift=True)
        else:
            number = as_number(value, label=f"{label}.grade.{key}")
            if key == "exposure_ev":
                require(-8.0 <= number <= 8.0, f"{label}.exposure_ev out of range")
            elif key == "contrast":
                require(0.01 <= number <= 8.0, f"{label}.contrast out of range")
            elif key == "saturation":
                require(0.0 <= number <= 8.0, f"{label}.saturation out of range")
            else:
                require(-1.0 <= number <= 1.0, f"{label}.wb_temp_offset out of range")
            grade[key] = number
    result = {
        "id": node_id,
        "type": node_type,
        "name": name,
        "enabled": enabled,
        "mix": mix,
        "grade": grade,
    }
    if input_count is not None:
        result["inputCount"] = input_count
    return result


def _validate_graph(raw) -> dict:
    exact_fields(raw, {"enabled", "nodes", "edges"}, "graph")
    enabled = as_bool(raw["enabled"], label="graph.enabled")
    nodes_raw = raw["nodes"]
    require(type(nodes_raw) is list and 2 <= len(nodes_raw) <= 9, "graph.nodes size out of range")
    nodes = [_validate_graph_node(item, index) for index, item in enumerate(nodes_raw)]
    ids = [node["id"] for node in nodes]
    require(len(set(ids)) == len(ids), "graph node ids must be unique")
    inputs = [node for node in nodes if node["type"] == 0]
    outputs = [node for node in nodes if node["type"] == 5]
    grades = [node for node in nodes if node["type"] == 1]
    require(len(inputs) == 1 and len(outputs) == 1, "graph needs one input and one output")
    if enabled:
        require(bool(grades), "enabled graph needs at least one grade node")
    edges_raw = raw["edges"]
    require(type(edges_raw) is list, "graph.edges must be list")
    edges = []
    for index, edge_raw in enumerate(edges_raw):
        label = f"graph.edges[{index}]"
        exact_fields(edge_raw, {"from", "to", "fromPort", "toPort"}, label)
        require(type(edge_raw["from"]) is int and edge_raw["from"] in ids, f"{label}.from unknown")
        require(type(edge_raw["to"]) is int and edge_raw["to"] in ids, f"{label}.to unknown")
        require(edge_raw["from"] != edge_raw["to"], f"{label} self loop")
        require(type(edge_raw["fromPort"]) is int and edge_raw["fromPort"] == 0, f"{label}.fromPort")
        require(type(edge_raw["toPort"]) is int and edge_raw["toPort"] >= 0, f"{label}.toPort")
        target = next(node for node in nodes if node["id"] == edge_raw["to"])
        if target["type"] == 2:
            require(edge_raw["toPort"] < target["inputCount"], f"{label}.toPort out of range")
        else:
            require(edge_raw["toPort"] == 0, f"{label}.toPort must be 0")
        edges.append(
            {
                "from": edge_raw["from"],
                "to": edge_raw["to"],
                "fromPort": 0,
                "toPort": edge_raw["toPort"],
            }
        )
    by_id = {node["id"]: node for node in nodes}
    inputs = [node for node in nodes if node["type"] == 0]
    outputs = [node for node in nodes if node["type"] == 5]
    mixes = [node for node in nodes if node["type"] == 2]
    require(len(mixes) <= 1, "graph supports at most one mix node")
    incoming: dict[int, list[dict]] = {}
    outgoing: dict[int, list[dict]] = {}
    for edge in edges:
        incoming.setdefault(edge["to"], []).append(edge)
        outgoing.setdefault(edge["from"], []).append(edge)
    for node in nodes:
        node_id = node["id"]
        if node["type"] == 0:
            require(node_id not in incoming, "input node cannot have inputs")
        if node["type"] == 5:
            require(not outgoing.get(node_id), "output node cannot have outputs")
            require(len(incoming.get(node_id, [])) == 1, "output node needs one input")
        if node["type"] == 1:
            require(len(incoming.get(node_id, [])) == 1, "grade node needs one input")
            require(len(outgoing.get(node_id, [])) == 1, "grade node needs one output")
        if node["type"] == 2:
            require(len(incoming.get(node_id, [])) == 2, "mix node needs two inputs")
            require(len(outgoing.get(node_id, [])) == 1, "mix node needs one output")
            require(sorted(edge["toPort"] for edge in incoming[node_id]) == [0, 1], "mix ports must be 0 and 1")
    input_node = inputs[0]
    output_node = outputs[0]
    if mixes:
        mix = mixes[0]
        require(outgoing[mix["id"]][0]["to"] == output_node["id"], "mix must feed the output")
        branch_nodes: set[int] = set()
        for port in (0, 1):
            edge = next(item for item in incoming[mix["id"]] if item["toPort"] == port)
            current = edge["from"]
            seen: set[int] = set()
            while current != input_node["id"]:
                if current in seen:
                    raise ProtocolError("graph has a cycle")
                seen.add(current)
                node = by_id[current]
                require(node["type"] == 1, "mix branches may only contain grade nodes")
                current = incoming[node["id"]][0]["from"]
            require(not (branch_nodes & seen), "mix branches share nodes")
            branch_nodes |= seen
        expected = {input_node["id"], output_node["id"], mix["id"]} | branch_nodes
        require(expected == set(by_id), "graph has disconnected nodes")
    else:
        current = input_node["id"]
        seen: set[int] = set()
        while True:
            if current in seen:
                raise ProtocolError("graph has a cycle")
            seen.add(current)
            if current == output_node["id"]:
                break
            require(current in outgoing, "graph chain is broken")
            require(len(outgoing[current]) == 1, "graph node has multiple outputs")
            current = outgoing[current][0]["to"]
        require(len(seen) == len(nodes), "graph has disconnected nodes")
    return {"enabled": enabled, "nodes": nodes, "edges": edges}


def validate_grade_state(raw: dict) -> dict:
    require(type(raw) is dict, "grade_state must be an object")
    schema = raw.get("schema")
    if schema == SCHEMA_V16:
        exact_fields(raw, _ROOT_V16, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V16,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
            "hdr_zones": _validate_hdr_zones(raw["hdr_zones"]),
            "hue_curve": _validate_hue_curve(raw["hue_curve"]),
            "chroma_luma": _validate_chroma_luma(raw["chroma_luma"]),
            "color_warper": _validate_color_warper(raw["color_warper"]),
        }
    if schema == SCHEMA_V15:
        exact_fields(raw, _ROOT_V15, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V15,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
            "hdr_zones": _validate_hdr_zones(raw["hdr_zones"]),
            "hue_curve": _validate_hue_curve(raw["hue_curve"]),
            "chroma_luma": _validate_chroma_luma(raw["chroma_luma"]),
        }
    if schema == SCHEMA_V14:
        exact_fields(raw, _ROOT_V14, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V14,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
            "hdr_zones": _validate_hdr_zones(raw["hdr_zones"]),
            "hue_curve": _validate_hue_curve(raw["hue_curve"]),
        }
    if schema == SCHEMA_V13:
        exact_fields(raw, _ROOT_V13, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V13,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
            "hdr_zones": _validate_hdr_zones(raw["hdr_zones"]),
        }
    if schema == SCHEMA_V12:
        exact_fields(raw, _ROOT_V12, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V12,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
            "hdr_zones": _validate_hdr_zones(raw["hdr_zones"]),
        }
    if schema == SCHEMA_V11:
        exact_fields(raw, _ROOT_V11, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V11,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
        }
    if schema == SCHEMA_V10:
        exact_fields(raw, _ROOT_V10, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V10,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
        }
    if schema == SCHEMA_V9:
        exact_fields(raw, _ROOT_V9, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V9,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
            "graph": _validate_graph(raw["graph"]),
        }
    if schema == SCHEMA_V8:
        exact_fields(raw, _ROOT_V8, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V8,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v2(raw["lut"]),
            "style_lut": _validate_lut_v2(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
        }
    if schema == SCHEMA_V7:
        exact_fields(raw, _ROOT_V7, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V7,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "style_lut": _validate_lut_v1(raw["style_lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
        }
    if schema == SCHEMA_V6:
        exact_fields(raw, _ROOT_V6, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V6,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
            "hue_sectors": _validate_hue_sectors(raw["hue_sectors"]),
        }
    if schema == SCHEMA_V5:
        exact_fields(raw, _ROOT_V5, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V5,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
            "levels": _validate_levels(raw["levels"]),
            "split_tone": _validate_split_tone(raw["split_tone"]),
            "monochrome": _validate_monochrome(raw["monochrome"]),
        }
    if schema == SCHEMA_V4:
        exact_fields(raw, _ROOT_V4, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V4,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"], with_range=True),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
        }
    if schema == SCHEMA_V3:
        exact_fields(raw, _ROOT_V3, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V3,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"]),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"], with_hue_shift=True),
        }
    if schema == SCHEMA_V2:
        exact_fields(raw, _ROOT_V2, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V2,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"]),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
            "secondaries": _validate_secondaries(raw["secondaries"]),
        }
    if schema == SCHEMA_V1:
        exact_fields(raw, _ROOT_V1, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA_V1,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"]),
            "primary": _validate_primary(raw["primary"]),
            "curve": _validate_curve(raw["curve"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v1(raw["lut"]),
            "output": _validate_output(raw["output"]),
        }
    if schema == SCHEMA:
        exact_fields(raw, _ROOT_V0, "grade_state")
        require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")
        return {
            "schema": SCHEMA,
            "revision": raw["revision"],
            "input": _validate_input(raw["input"]),
            "primary": _validate_primary(raw["primary"]),
            "cdl": _validate_cdl(raw["cdl"]),
            "lut": _validate_lut_v0(raw["lut"]),
            "output": _validate_output(raw["output"]),
        }
    raise ProtocolError("unsupported grade_state schema")


def upgrade_grade_state(raw: dict) -> dict:
    """Return a v16 state; missing keys get neutral defaults and existing values are kept."""
    state = validate_grade_state(raw)
    if state["schema"] == SCHEMA_V16:
        return state
    if state["schema"] == SCHEMA:
        upgraded = copy.deepcopy(state)
        upgraded["schema"] = SCHEMA_V1
        upgraded["curve"] = {
            "master": _identity_points(),
            "r": _identity_points(),
            "g": _identity_points(),
            "b": _identity_points(),
        }
        upgraded["lut"] = {
            "enabled": state["lut"]["enabled"],
            "intensity": state["lut"]["intensity"],
            "name": "",
            "sha256": "",
            "size": 0,
        }
        if upgraded["lut"]["enabled"]:
            raise ProtocolError("cannot upgrade an enabled v0 placeholder LUT")
        state = validate_grade_state(upgraded)
    final = copy.deepcopy(state)
    final["schema"] = SCHEMA_V16
    final.setdefault("curve", {
        "master": _identity_points(),
        "r": _identity_points(),
        "g": _identity_points(),
        "b": _identity_points(),
    })
    final.setdefault("secondaries", [])
    for layer in final["secondaries"]:
        layer["adjust"].setdefault("hue_shift", 0.0)
    final.setdefault("input", {
        "profile": "rec709_sdr",
        "black": 0.0,
        "white": 1.0,
        "gamma": 1.0,
        "gain": 1.0,
    })
    final["input"].setdefault("range", "full")
    final.setdefault("levels", {
        channel: {"in": 0.0, "gamma": 1.0, "out": 1.0}
        for channel in ("r", "g", "b")
    })
    final.setdefault("split_tone", {
        "enabled": False,
        "shadow_hue": 210.0,
        "shadow_strength": 0.0,
        "highlight_hue": 45.0,
        "highlight_strength": 0.0,
        "balance": 0.5,
    })
    final.setdefault("monochrome", {"enabled": False, "amount": 1.0})
    final.setdefault("hue_sectors", neutral_hue_sectors())
    final.setdefault("style_lut", {
        "enabled": False,
        "intensity": 0.0,
        "name": "",
        "sha256": "",
        "size": 0,
    })
    for key in ("lut", "style_lut"):
        final[key].setdefault("domain_min", [0.0, 0.0, 0.0])
        final[key].setdefault("domain_max", [1.0, 1.0, 1.0])
    final.setdefault("graph", neutral_graph())
    final.setdefault("hdr_zones", neutral_hdr_zones())
    final.setdefault("hue_curve", neutral_hue_curve())
    final.setdefault("chroma_luma", neutral_chroma_luma())
    final.setdefault("color_warper", neutral_color_warper())
    return validate_grade_state(final)


def content_hash(state: dict) -> str:
    canonical = validate_grade_state(state)
    payload = copy.deepcopy(canonical)
    del payload["revision"]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


__all__ = [
    "SCHEMA",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "SCHEMA_V9",
    "SCHEMA_V10",
    "SCHEMA_V11",
    "SCHEMA_V12",
    "SCHEMA_V13",
    "SCHEMA_V14",
    "SCHEMA_V15",
    "SCHEMA_V16",
    "WARPER_RINGS",
    "WARPER_ANCHORS",
    "CHROMA_LUMA_GRID",
    "HUE_CURVE_STOPS",
    "HDR_ZONES",
    "HUE_SECTORS",
    "MAX_SECONDARIES",
    "INPUT_PROFILES",
    "LUT_SIZES",
    "MAX_CURVE_POINTS",
    "ProtocolError",
    "neutral_grade_state",
    "neutral_grade_state_v1",
    "neutral_grade_state_v2",
    "neutral_grade_state_v3",
    "neutral_grade_state_v4",
    "neutral_grade_state_v5",
    "neutral_grade_state_v6",
    "neutral_grade_state_v7",
    "neutral_grade_state_v8",
    "neutral_grade_state_v9",
    "neutral_grade_state_v10",
    "neutral_grade_state_v11",
    "neutral_grade_state_v12",
    "neutral_grade_state_v13",
    "neutral_grade_state_v14",
    "neutral_grade_state_v15",
    "neutral_grade_state_v16",
    "neutral_color_warper",
    "neutral_chroma_luma",
    "neutral_hue_curve",
    "neutral_hdr_zones",
    "neutral_graph",
    "neutral_hue_sectors",
    "upgrade_grade_state",
    "validate_grade_state",
    "content_hash",
]
