"""Deterministic float-RGB apply chain for grade_state.v0. No OBS/GPU."""

from __future__ import annotations

import math
from typing import Sequence

from .grade_state import validate_grade_state
from .protocol import require

# Rec.709 luma coefficients (scene-referred linear approximation for sat pivots).
_LUMA = (0.2126, 0.7152, 0.0722)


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


_WORK_LIMIT = 1_000_000.0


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
            # ASC CDL power is defined on the shaped signal; keep sign for negatives.
            result = -((-value) ** power)
        else:
            result = value**power
    except OverflowError:
        result = math.copysign(_WORK_LIMIT, -1.0 if value < 0.0 else 1.0)
    return _finite_work(result)


def _soft_toward_hi(x: float, hi: float, soft: float) -> float:
    """Asymptote to hi from below/above without exceeding hi."""
    knee = hi - soft
    if x <= knee:
        return x
    t = x - knee
    return hi - soft * math.exp(-t / soft)


def _soft_toward_lo(x: float, lo: float, soft: float) -> float:
    """Asymptote to lo without going below lo."""
    knee = lo + soft
    if x >= knee:
        return x
    t = knee - x
    return lo + soft * math.exp(-t / soft)


def apply_grade_state(rgb: Sequence[Sequence[float]], state: dict) -> list[list[float]]:
    """Apply validated grade_state to an iterable of RGB triples. Returns new pixels."""
    gs = validate_grade_state(state)
    pixels = _as_pixels(rgb)

    # Input min-set. unconfirmed → technical bypass (identity). rec709_sdr uses black/white/gamma/gain.
    if gs["input"]["profile"] == "rec709_sdr":
        black = gs["input"]["black"]
        white = gs["input"]["white"]
        gamma = gs["input"]["gamma"]
        gain = gs["input"]["gain"]
        span = white - black
        for pixel in pixels:
            for c in range(3):
                x = (pixel[c] - black) / span
                x = max(0.0, x)
                pixel[c] = _finite_work(gain * _pow_safe(x, 1.0 / gamma))

    primary = gs["primary"]
    exposure = 2.0 ** primary["exposure_ev"]
    wb = primary["wb_temp_offset"]
    # Simple warm/cool split: positive wb boosts R, cuts B.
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

    cdl = gs["cdl"]
    slope = cdl["slope"]
    offset = cdl["offset"]
    power = cdl["power"]
    for pixel in pixels:
        for c in range(3):
            pixel[c] = _pow_safe(pixel[c] * slope[c] + offset[c], power[c])
        _sat(pixel, cdl["saturation"])
        for c in range(3):
            pixel[c] = _finite_work(pixel[c])

    lut = gs["lut"]
    if lut["enabled"] and lut["intensity"] > 0.0:
        # Placeholder look: mild lift toward mid-gray; intensity blends vs identity.
        t = lut["intensity"]
        for pixel in pixels:
            for c in range(3):
                looked = 0.5 + 0.92 * (pixel[c] - 0.5)
                pixel[c] = _finite_work((1.0 - t) * pixel[c] + t * looked)

    out = gs["output"]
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
            # Absolute SDR display ceiling for first release.
            pixel[c] = min(1.0, max(0.0, x))

    return pixels


__all__ = ["apply_grade_state"]
