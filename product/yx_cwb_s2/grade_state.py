"""Versioned grade_state.v0 — validate, neutral factory, content hash."""

from __future__ import annotations

import copy
import hashlib
import json

from .protocol import ProtocolError, as_bool, as_number, exact_fields, require, rgb_triple

SCHEMA = "yx-color-workbench.grade-state.v0"
INPUT_PROFILES = frozenset({"unconfirmed", "rec709_sdr"})

_ROOT = {
    "schema",
    "revision",
    "input",
    "primary",
    "cdl",
    "lut",
    "output",
}
_INPUT = {"profile", "black", "white", "gamma", "gain"}
_PRIMARY = {"exposure_ev", "wb_temp_offset", "contrast", "saturation"}
_CDL = {"slope", "offset", "power", "saturation"}
_LUT = {"enabled", "intensity"}
_OUTPUT = {"black", "white", "softclip"}


def neutral_grade_state(*, revision: int = 0) -> dict:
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


def validate_grade_state(raw: dict) -> dict:
    exact_fields(raw, _ROOT, "grade_state")
    require(raw["schema"] == SCHEMA, "unsupported grade_state schema")
    require(type(raw["revision"]) is int and 0 <= raw["revision"] < 2**63, "revision out of range")

    inp = raw["input"]
    exact_fields(inp, _INPUT, "input")
    require(type(inp["profile"]) is str, "input.profile must be a string")
    require(inp["profile"] in INPUT_PROFILES, "unsupported input profile")
    black = as_number(inp["black"], label="input.black")
    white = as_number(inp["white"], label="input.white")
    gamma = as_number(inp["gamma"], label="input.gamma")
    gain = as_number(inp["gain"], label="input.gain")
    require(0.0 <= black <= 1.0, "input.black out of range")
    require(0.0 <= white <= 1.0, "input.white out of range")
    require(white > black, "input.white must be > input.black")
    require(0.1 <= gamma <= 4.0, "input.gamma out of range")
    require(0.0 < gain <= 16.0, "input.gain out of range")

    primary = raw["primary"]
    exact_fields(primary, _PRIMARY, "primary")
    exposure = as_number(primary["exposure_ev"], label="primary.exposure_ev")
    wb = as_number(primary["wb_temp_offset"], label="primary.wb_temp_offset")
    contrast = as_number(primary["contrast"], label="primary.contrast")
    sat = as_number(primary["saturation"], label="primary.saturation")
    require(0.0 < contrast <= 8.0, "primary.contrast out of range")
    require(0.0 <= sat <= 8.0, "primary.saturation out of range")
    require(-8.0 <= exposure <= 8.0, "primary.exposure_ev out of range")
    require(-1.0 <= wb <= 1.0, "primary.wb_temp_offset out of range")

    cdl = raw["cdl"]
    exact_fields(cdl, _CDL, "cdl")
    slope = rgb_triple(cdl["slope"], label="cdl.slope")
    offset = rgb_triple(cdl["offset"], label="cdl.offset")
    power = rgb_triple(cdl["power"], label="cdl.power")
    cdl_sat = as_number(cdl["saturation"], label="cdl.saturation")
    require(all(0.0 < c <= 16.0 for c in slope), "cdl.slope out of range")
    require(all(-1.0 <= c <= 1.0 for c in offset), "cdl.offset out of range")
    require(all(0.0 < c <= 8.0 for c in power), "cdl.power out of range")
    require(0.0 <= cdl_sat <= 8.0, "cdl.saturation out of range")

    lut = raw["lut"]
    exact_fields(lut, _LUT, "lut")
    enabled = as_bool(lut["enabled"], label="lut.enabled")
    intensity = as_number(lut["intensity"], label="lut.intensity")
    require(0.0 <= intensity <= 1.0, "lut.intensity must be in [0,1]")

    out = raw["output"]
    exact_fields(out, _OUTPUT, "output")
    out_black = as_number(out["black"], label="output.black")
    out_white = as_number(out["white"], label="output.white")
    softclip = as_number(out["softclip"], label="output.softclip")
    require(0.0 <= out_black <= 1.0, "output.black out of range")
    require(0.0 <= out_white <= 1.0, "output.white out of range")
    require(out_white > out_black, "output.white must be > output.black")
    require(0.0 <= softclip <= 1.0, "output.softclip must be in [0,1]")
    require(softclip <= (out_white - out_black), "output.softclip larger than output span")

    return {
        "schema": SCHEMA,
        "revision": raw["revision"],
        "input": {
            "profile": inp["profile"],
            "black": black,
            "white": white,
            "gamma": gamma,
            "gain": gain,
        },
        "primary": {
            "exposure_ev": exposure,
            "wb_temp_offset": wb,
            "contrast": contrast,
            "saturation": sat,
        },
        "cdl": {
            "slope": list(slope),
            "offset": list(offset),
            "power": list(power),
            "saturation": cdl_sat,
        },
        "lut": {"enabled": enabled, "intensity": intensity},
        "output": {"black": out_black, "white": out_white, "softclip": softclip},
    }


def content_hash(state: dict) -> str:
    canonical = validate_grade_state(state)
    payload = copy.deepcopy(canonical)
    del payload["revision"]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


__all__ = [
    "SCHEMA",
    "INPUT_PROFILES",
    "ProtocolError",
    "neutral_grade_state",
    "validate_grade_state",
    "content_hash",
]
