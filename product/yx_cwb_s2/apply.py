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
        require(len(pixel) == 3, f"rgb[{i}] must have 3 channels")
        out.append([float(pixel[0]), float(pixel[1]), float(pixel[2])])
    return out


def _sat(pixel: list[float], amount: float) -> None:
    y = _LUMA[0] * pixel[0] + _LUMA[1] * pixel[1] + _LUMA[2] * pixel[2]
    for c in range(3):
        pixel[c] = y + amount * (pixel[c] - y)


def _pow_safe(value: float, power: float) -> float:
    if value < 0.0:
        # ASC CDL power is defined on the shaped signal; keep sign for negatives.
        return -((-value) ** power)
    return value**power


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
                pixel[c] = gain * _pow_safe(x, 1.0 / gamma)

    primary = gs["primary"]
    exposure = 2.0 ** primary["exposure_ev"]
    wb = primary["wb_temp_offset"]
    # Simple warm/cool split: positive wb boosts R, cuts B.
    wb_r = 1.0 + wb
    wb_b = 1.0 - wb
    contrast = primary["contrast"]
    for pixel in pixels:
        pixel[0] *= exposure * wb_r
        pixel[1] *= exposure
        pixel[2] *= exposure * wb_b
        for c in range(3):
            pixel[c] = 0.5 + contrast * (pixel[c] - 0.5)
        _sat(pixel, primary["saturation"])

    cdl = gs["cdl"]
    slope = cdl["slope"]
    offset = cdl["offset"]
    power = cdl["power"]
    for pixel in pixels:
        for c in range(3):
            pixel[c] = _pow_safe(pixel[c] * slope[c] + offset[c], power[c])
        _sat(pixel, cdl["saturation"])

    lut = gs["lut"]
    if lut["enabled"] and lut["intensity"] > 0.0:
        # Placeholder look: mild lift toward mid-gray; intensity blends vs identity.
        t = lut["intensity"]
        for pixel in pixels:
            for c in range(3):
                looked = 0.5 + 0.92 * (pixel[c] - 0.5)
                pixel[c] = (1.0 - t) * pixel[c] + t * looked

    out = gs["output"]
    lo = out["black"]
    hi = out["white"]
    soft = out["softclip"]
    for pixel in pixels:
        for c in range(3):
            x = pixel[c]
            if soft > 0.0 and x > hi:
                # Soft knee above white toward white+soft.
                over = x - hi
                x = hi + soft * (1.0 - math.exp(-over / soft))
            elif soft > 0.0 and x < lo:
                under = lo - x
                x = lo - soft * (1.0 - math.exp(-under / soft))
            pixel[c] = min(hi + soft, max(lo - soft, x)) if soft > 0.0 else min(hi, max(lo, x))

    return pixels


__all__ = ["apply_grade_state"]
