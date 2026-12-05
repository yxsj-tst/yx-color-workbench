"""Deterministic float-RGB apply chain for grade_state v0 and v1. No OBS/GPU.

v0 keeps the historical placeholder LUT.  v1 adds master/RGB curves and a real
3D LUT supplied by the caller as ``{"size": n, "data": [r,g,b, ...]}`` ordered
red-fastest (the .cube order).
"""

from __future__ import annotations

import math
from typing import Sequence

from .grade_state import SCHEMA_V1, validate_grade_state
from .input_transforms import (
    neutralize_signal,
    slog2_to_rec709_display,
    slog3_to_rec709_display,
)
from .protocol import ProtocolError, require

# Rec.709 luma coefficients (scene-referred linear approximation for sat pivots).
_LUMA = (0.2126, 0.7152, 0.0722)
_WORK_LIMIT = 1_000_000.0


def _as_pixels(rgb: Sequence[Sequence[float]]) -> list[list[float]]:
    require(len(rgb) > 0, "rgb must be non-empty")
    out: list[list[float]] = []
    for i, pixel in enumerate(rgb):
        require(type(pixel) is list or type(pixel) is tuple, f"rgb[{i}] must be a sequence")
        require(len(pixel) == 3, f"rgb[{i}] must have 3 channels")
        channels: list[float] = []
        for j, value in enumerate(pixel):
            require(type(value) is int or type(value) is float, f"rgb[{i}][{j}] must be a number")
            number = float(value)
            require(math.isfinite(number), f"rgb[{i}][{j}] must be finite")
            channels.append(number)
        out.append(channels)
    return out


def _sat(pixel: list[float], amount: float) -> None:
    y = _LUMA[0] * pixel[0] + _LUMA[1] * pixel[1] + _LUMA[2] * pixel[2]
    for c in range(3):
        pixel[c] = y + amount * (pixel[c] - y)


def _finite_work(value: float) -> float:
    if not math.isfinite(value):
        return math.copysign(_WORK_LIMIT, 1.0 if value == 0.0 else value)
    if value > _WORK_LIMIT:
        return _WORK_LIMIT
    if value < -_WORK_LIMIT:
        return -_WORK_LIMIT
    return value


def _pow_safe(value: float, power: float) -> float:
    try:
        if value < 0.0:
            result = -((-value) ** power)
        else:
            result = value**power
    except OverflowError:
        result = math.copysign(_WORK_LIMIT, -1.0 if value < 0.0 else 1.0)
    return _finite_work(result)


def _soft_toward_hi(x: float, hi: float, soft: float) -> float:
    knee = hi - soft
    if x <= knee:
        return x
    t = x - knee
    return hi - soft * math.exp(-t / soft)


def _soft_toward_lo(x: float, lo: float, soft: float) -> float:
    knee = lo + soft
    if x >= knee:
        return x
    t = knee - x
    return lo + soft * math.exp(-t / soft)


def _apply_input(pixels: list[list[float]], inp: dict) -> None:
    profile = inp["profile"]
    if profile == "slog2_sgamut":
        for pixel in pixels:
            pixel[:] = slog2_to_rec709_display(pixel)
    elif profile == "slog3_sgamut3_cine":
        for pixel in pixels:
            pixel[:] = slog3_to_rec709_display(pixel)
    elif profile == "s_cinetone_look":
        for pixel in pixels:
            pixel[:] = neutralize_signal(pixel)
        return
    elif profile != "rec709_sdr":
        return
    black = inp["black"]
    white = inp["white"]
    gamma = inp["gamma"]
    gain = inp["gain"]
    span = white - black
    for pixel in pixels:
        for c in range(3):
            x = (pixel[c] - black) / span
            x = max(0.0, x)
            pixel[c] = _finite_work(gain * _pow_safe(x, 1.0 / gamma))


def _apply_primary(pixels: list[list[float]], primary: dict) -> None:
    exposure = 2.0 ** primary["exposure_ev"]
    wb = primary["wb_temp_offset"]
    wb_r = 1.0 + wb
    wb_b = 1.0 - wb
    contrast = primary["contrast"]
    for pixel in pixels:
        pixel[0] = _finite_work(pixel[0] * exposure * wb_r)
        pixel[1] = _finite_work(pixel[1] * exposure)
        pixel[2] = _finite_work(pixel[2] * exposure * wb_b)
        for c in range(3):
            pixel[c] = _finite_work(0.5 + contrast * (pixel[c] - 0.5))
        _sat(pixel, primary["saturation"])
        for c in range(3):
            pixel[c] = _finite_work(pixel[c])


def _curve_value(points: Sequence[Sequence[float]], value: float) -> float:
    x = min(1.0, max(0.0, value))
    for index in range(len(points) - 1):
        x0, y0 = points[index]
        x1, y1 = points[index + 1]
        if x <= x1:
            if x1 == x0:
                return y1
            t = (x - x0) / (x1 - x0)
            return y0 + t * (y1 - y0)
    return points[-1][1]


def _apply_curves(pixels: list[list[float]], curve: dict) -> None:
    master = curve["master"]
    channels = (curve["r"], curve["g"], curve["b"])
    for pixel in pixels:
        for c in range(3):
            pixel[c] = _finite_work(_curve_value(master, pixel[c]))
        for c in range(3):
            pixel[c] = _finite_work(_curve_value(channels[c], pixel[c]))


def _apply_cdl(pixels: list[list[float]], cdl: dict) -> None:
    slope = cdl["slope"]
    offset = cdl["offset"]
    power = cdl["power"]
    for pixel in pixels:
        for c in range(3):
            pixel[c] = _pow_safe(pixel[c] * slope[c] + offset[c], power[c])
        _sat(pixel, cdl["saturation"])
        for c in range(3):
            pixel[c] = _finite_work(pixel[c])


def _sample_lut(data: Sequence[Sequence[float]], size: int, pixel: Sequence[float]) -> list[float]:
    require(len(data) == size**3, "lut data length does not match size")
    scaled = [min(1.0, max(0.0, float(value))) * (size - 1) for value in pixel]
    lower = [int(math.floor(v)) for v in scaled]
    upper = [min(v + 1, size - 1) for v in lower]
    frac = [scaled[i] - lower[i] for i in range(3)]
    red0, green0, blue0 = lower
    red1, green1, blue1 = upper
    fr, fg, fb = frac

    def at(red: int, green: int, blue: int) -> Sequence[float]:
        return data[(blue * size + green) * size + red]

    c000, c100 = at(red0, green0, blue0), at(red1, green0, blue0)
    c010, c110 = at(red0, green1, blue0), at(red1, green1, blue0)
    c001, c101 = at(red0, green0, blue1), at(red1, green0, blue1)
    c011, c111 = at(red0, green1, blue1), at(red1, green1, blue1)
    result = []
    for channel in range(3):
        c00 = c000[channel] * (1 - fr) + c100[channel] * fr
        c10 = c010[channel] * (1 - fr) + c110[channel] * fr
        c01 = c001[channel] * (1 - fr) + c101[channel] * fr
        c11 = c011[channel] * (1 - fr) + c111[channel] * fr
        c0 = c00 * (1 - fg) + c10 * fg
        c1 = c01 * (1 - fg) + c11 * fg
        result.append(c0 * (1 - fb) + c1 * fb)
    return result


def _apply_lut_v0(pixels: list[list[float]], lut: dict) -> None:
    if not lut["enabled"] or lut["intensity"] <= 0.0:
        return
    t = lut["intensity"]
    for pixel in pixels:
        for c in range(3):
            looked = 0.5 + 0.92 * (pixel[c] - 0.5)
            pixel[c] = _finite_work((1.0 - t) * pixel[c] + t * looked)


def _apply_lut_v1(pixels: list[list[float]], lut: dict, data) -> None:
    if not lut["enabled"] or lut["intensity"] <= 0.0:
        return
    if data is None:
        raise ProtocolError("enabled v1 LUT requires lut data")
    size = lut["size"]
    if type(data) is dict:
        require(int(data.get("size", -1)) == size, "lut data size mismatch")
        table = data["data"]
    else:
        table = data
    t = lut["intensity"]
    for pixel in pixels:
        looked = _sample_lut(table, size, pixel)
        for c in range(3):
            pixel[c] = _finite_work((1.0 - t) * pixel[c] + t * looked[c])


def _apply_output(pixels: list[list[float]], out: dict) -> None:
    lo = out["black"]
    hi = out["white"]
    soft = out["softclip"]
    for pixel in pixels:
        for c in range(3):
            x = pixel[c]
            if soft > 0.0:
                x = _soft_toward_hi(x, hi, soft)
                x = _soft_toward_lo(x, lo, soft)
            x = min(hi, max(lo, x))
            pixel[c] = min(1.0, max(0.0, x))


def apply_grade_state(
    rgb: Sequence[Sequence[float]], state: dict, lut=None
) -> list[list[float]]:
    """Apply a validated grade_state to RGB triples; returns new pixels."""
    gs = validate_grade_state(state)
    pixels = _as_pixels(rgb)

    _apply_input(pixels, gs["input"])
    _apply_primary(pixels, gs["primary"])
    if gs["schema"] == SCHEMA_V1:
        _apply_curves(pixels, gs["curve"])
        _apply_cdl(pixels, gs["cdl"])
        _apply_lut_v1(pixels, gs["lut"], lut)
    else:
        _apply_cdl(pixels, gs["cdl"])
        _apply_lut_v0(pixels, gs["lut"])
    _apply_output(pixels, gs["output"])
    return pixels


__all__ = ["apply_grade_state"]
