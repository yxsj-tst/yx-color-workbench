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
INPUT_PROFILES = frozenset(
    {
        "unconfirmed",
        "rec709_sdr",
        "slog2_sgamut",
        "slog3_sgamut3_cine",
        "s_cinetone_look",
    }
)
LUT_SIZES = frozenset({17, 33, 65})  # bake targets
LUT_SIZE_MIN = 2
LUT_SIZE_MAX = 129
MAX_CURVE_POINTS = 17

_ROOT_V0 = {"schema", "revision", "input", "primary", "cdl", "lut", "output"}
_ROOT_V1 = {"schema", "revision", "input", "primary", "curve", "cdl", "lut", "output"}
_INPUT = {"profile", "black", "white", "gamma", "gain"}
_PRIMARY = {"exposure_ev", "wb_temp_offset", "contrast", "saturation"}
_CURVE = {"master", "r", "g", "b"}
_CDL = {"slope", "offset", "power", "saturation"}
_LUT_V0 = {"enabled", "intensity"}
_LUT_V1 = {"enabled", "intensity", "name", "sha256", "size"}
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


def _validate_curve(raw) -> dict:
    exact_fields(raw, _CURVE, "curve")
    return {
        "master": _curve_points(raw["master"], "curve.master"),
        "r": _curve_points(raw["r"], "curve.r"),
        "g": _curve_points(raw["g"], "curve.g"),
        "b": _curve_points(raw["b"], "curve.b"),
    }


def _validate_input(raw) -> dict:
    exact_fields(raw, _INPUT, "input")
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
    return {"profile": raw["profile"], "black": black, "white": white, "gamma": gamma, "gain": gain}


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


def _validate_lut_v1(raw) -> dict:
    exact_fields(raw, _LUT_V1, "lut")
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


def validate_grade_state(raw: dict) -> dict:
    require(type(raw) is dict, "grade_state must be an object")
    schema = raw.get("schema")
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
    """Return a v1 state; v0 is lifted with identity curves and no LUT reference."""
    state = validate_grade_state(raw)
    if state["schema"] == SCHEMA_V1:
        return state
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
        # v0's placeholder look has no file reference; lifting it would be a
        # silent semantic change, so require the caller to decide.
        raise ProtocolError("cannot upgrade an enabled v0 placeholder LUT")
    return validate_grade_state(upgraded)


def content_hash(state: dict) -> str:
    canonical = validate_grade_state(state)
    payload = copy.deepcopy(canonical)
    del payload["revision"]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


__all__ = [
    "SCHEMA",
    "SCHEMA_V1",
    "INPUT_PROFILES",
    "LUT_SIZES",
    "MAX_CURVE_POINTS",
    "ProtocolError",
    "neutral_grade_state",
    "neutral_grade_state_v1",
    "upgrade_grade_state",
    "validate_grade_state",
    "content_hash",
]
