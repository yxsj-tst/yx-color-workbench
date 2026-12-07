"""Vectorised local rendering of S2 grade_state.v0 for the image preview.

The authoritative math is ``yx_cwb_s2.apply.apply_grade_state``.  This module is
a NumPy fast path for interactive preview only; equivalence tests pin it to the
reference implementation.  It never touches OBS, GPU shared textures or devices.
"""

from __future__ import annotations

import colorsys
import math

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from yx_cwb_s2.apply import apply_grade_state
from yx_cwb_s2.curve import curve_tangents
from yx_cwb_s2.grade_state import (
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    HUE_SECTORS,
    validate_grade_state,
)
from yx_cwb_s2.hlg import (
    BT2020_LUMA,
    RGB2020_TO_XYZ,
    XYZ_TO_RGB709,
)
from yx_cwb_s2.input_transforms import (
    LIMITED_BLACK_10BIT,
    LIMITED_WHITE_10BIT,
    S_GAMUT3_CINE_TO_BT709,
    S_GAMUT_TO_BT709,
)

_SLOG3_CUT_CODE = 171.2102946929 / 1023.0
_MATRIX_CINE_TO_709 = np.array(S_GAMUT3_CINE_TO_BT709, dtype=np.float64)
_MATRIX_SGAMUT_TO_709 = np.array(S_GAMUT_TO_BT709, dtype=np.float64)

_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
_WORK_LIMIT = 1_000_000.0


def _pow_safe(values: np.ndarray, power: float) -> np.ndarray:
    if power == 1.0:
        return np.clip(values, -_WORK_LIMIT, _WORK_LIMIT)
    with np.errstate(over="ignore", invalid="ignore"):
        result = np.where(
            values < 0.0,
            -np.power(np.abs(values), power),
            np.power(values, power),
        )
    sign = np.where(values < 0.0, -_WORK_LIMIT, _WORK_LIMIT)
    result = np.where(np.isfinite(result), result, sign)
    return np.clip(result, -_WORK_LIMIT, _WORK_LIMIT)


def _soft_toward_hi(values: np.ndarray, hi: float, soft: float) -> np.ndarray:
    knee = hi - soft
    t = values - knee
    shaped = hi - soft * np.exp(-t / soft)
    return np.where(values <= knee, values, shaped)


def _soft_toward_lo(values: np.ndarray, lo: float, soft: float) -> np.ndarray:
    knee = lo + soft
    t = knee - values
    shaped = lo + soft * np.exp(-t / soft)
    return np.where(values >= knee, values, shaped)


_CURVE_TABLE_SIZE = 2049


def _curve_table_lookup(values: np.ndarray, table: np.ndarray) -> np.ndarray:
    x = np.clip(values, 0.0, 1.0) * (_CURVE_TABLE_SIZE - 1)
    index = np.floor(x).astype(np.intp)
    index = np.minimum(index, _CURVE_TABLE_SIZE - 2)
    fraction = x - index
    return table[index] * (1.0 - fraction) + table[index + 1] * fraction


def _apply_curve_array(values: np.ndarray, points) -> np.ndarray:
    xs = np.array([point[0] for point in points], dtype=np.float64)
    ys = np.array([point[1] for point in points], dtype=np.float64)
    tangents = np.array(curve_tangents(points), dtype=np.float64)
    x = np.clip(values, 0.0, 1.0)
    index = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
    x0 = xs[index]
    x1 = xs[index + 1]
    y0 = ys[index]
    y1 = ys[index + 1]
    width = x1 - x0
    t = np.where(width > 0.0, (x - x0) / np.maximum(width, 1e-12), 1.0)
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * y0
        + (t3 - 2.0 * t2 + t) * width * tangents[index]
        + (-2.0 * t3 + 3.0 * t2) * y1
        + (t3 - t2) * width * tangents[index + 1]
    )


def _sample_lut_array(
    lut, size: int, rgb: np.ndarray, domain_min=None, domain_max=None
) -> np.ndarray:
    if isinstance(lut, dict):
        if int(lut.get("size", size)) != size:
            raise ValueError("lut data size mismatch")
        data = lut["data"]
    else:
        data = lut
    table = np.asarray(data, dtype=np.float64)
    if table.size != size**3 * 3:
        raise ValueError("lut data length does not match size")
    grid = table.reshape(size, size, size, 3)  # cube order: [blue, green, red]
    values = rgb
    if domain_min is not None and domain_max is not None:
        span = np.maximum(np.asarray(domain_max) - np.asarray(domain_min), 1e-9)
        values = (values - np.asarray(domain_min)) / span
    scaled = np.clip(values, 0.0, 1.0) * (size - 1)
    lower = np.floor(scaled).astype(np.int64)
    upper = np.minimum(lower + 1, size - 1)
    frac = scaled - lower
    blue0, green0, red0 = lower[..., 2], lower[..., 1], lower[..., 0]
    blue1, green1, red1 = upper[..., 2], upper[..., 1], upper[..., 0]
    fr = frac[..., 0:1]
    fg = frac[..., 1:2]
    fb = frac[..., 2:3]
    c000 = grid[blue0, green0, red0]
    c100 = grid[blue0, green0, red1]
    c010 = grid[blue0, green1, red0]
    c110 = grid[blue0, green1, red1]
    c001 = grid[blue1, green0, red0]
    c101 = grid[blue1, green0, red1]
    c011 = grid[blue1, green1, red0]
    c111 = grid[blue1, green1, red1]
    c00 = c000 * (1.0 - fr) + c100 * fr
    c10 = c010 * (1.0 - fr) + c110 * fr
    c01 = c001 * (1.0 - fr) + c101 * fr
    c11 = c011 * (1.0 - fr) + c111 * fr
    c0 = c00 * (1.0 - fg) + c10 * fg
    c1 = c01 * (1.0 - fg) + c11 * fg
    return c0 * (1.0 - fb) + c1 * fb


def _rgb_to_hsv_array(rgb: np.ndarray):
    maximum = rgb.max(axis=-1)
    minimum = rgb.min(axis=-1)
    delta = maximum - minimum
    safe_delta = np.maximum(delta, 1e-12)
    red, green, blue = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.zeros_like(maximum)
    colored = delta > 1e-12
    is_red = (maximum == red)
    is_green = (maximum == green) & ~is_red
    is_blue = (maximum == blue) & ~is_red & ~is_green
    hue = np.where(colored & is_red, ((green - blue) / safe_delta) % 6.0, hue)
    hue = np.where(colored & is_green, (blue - red) / safe_delta + 2.0, hue)
    hue = np.where(colored & is_blue, (red - green) / safe_delta + 4.0, hue)
    hue = hue * 60.0
    saturation = np.where(maximum > 0.0, delta / np.maximum(maximum, 1e-12), 0.0)
    return hue, saturation, maximum


def _hue_mask_array(hue, center: float, width: float, softness: float):
    if width >= 180.0:
        return np.ones_like(hue)
    distance = np.abs(hue - center)
    distance = np.minimum(distance, 360.0 - distance)
    inner = width * (1.0 - softness)
    if width <= inner:
        return np.where(distance <= inner, 1.0, 0.0)
    return np.where(
        distance >= width,
        0.0,
        np.where(distance <= inner, 1.0, (width - distance) / (width - inner)),
    )


def _range_mask_array(values, low: float, high: float, softness: float):
    half = softness * (high - low) / 2.0
    if half <= 0.0:
        return np.where((values >= low) & (values <= high), 1.0, 0.0)
    lower = np.where(values < low, np.clip(1.0 - (low - values) / half, 0.0, 1.0), 1.0)
    upper = np.where(values > high, np.clip(1.0 - (values - high) / half, 0.0, 1.0), 1.0)
    return lower * upper


def _window_mask_array(layer: dict, height: int, width: int):
    window = layer["window"]
    if not window["enabled"]:
        return None
    yy, xx = np.mgrid[0:height, 0:width]
    x = xx / (width - 1) if width > 1 else np.full_like(xx, 0.5, dtype=np.float64)
    y = yy / (height - 1) if height > 1 else np.full_like(yy, 0.5, dtype=np.float64)
    inside = (
        (x >= window["left"])
        & (x <= window["right"])
        & (y >= window["top"])
        & (y <= window["bottom"])
    )
    feather = window["feather"]
    if feather <= 0.0:
        return np.where(inside, 1.0, 0.0)
    distance = np.minimum.reduce(
        [
            x - window["left"],
            window["right"] - x,
            y - window["top"],
            window["bottom"] - y,
        ]
    )
    return np.where(inside, np.clip(distance / feather, 0.0, 1.0), 0.0)


def secondary_mask(layer: dict, rgb: np.ndarray) -> np.ndarray:
    """Qualifier + window mask for one secondary layer, shape (h, w)."""
    base = np.clip(np.asarray(rgb, dtype=np.float64), 0.0, 1.0)
    if base.ndim != 3 or base.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    height, width = base.shape[0], base.shape[1]
    hue, saturation, _value = _rgb_to_hsv_array(base)
    luma = base @ _LUMA
    qualifier = layer["qualifier"]
    mask = _hue_mask_array(
        hue, qualifier["hue_center"], qualifier["hue_width"], qualifier["softness"]
    )
    mask = mask * _range_mask_array(
        saturation, qualifier["sat_range"][0], qualifier["sat_range"][1], qualifier["softness"]
    )
    mask = mask * _range_mask_array(
        luma, qualifier["luma_range"][0], qualifier["luma_range"][1], qualifier["softness"]
    )
    window = _window_mask_array(layer, height, width)
    if window is not None:
        mask = mask * window
    return mask


def _hsv_to_rgb_array(hue: np.ndarray, saturation: np.ndarray, value: np.ndarray) -> np.ndarray:
    h = (hue % 360.0) / 60.0
    index = np.floor(h).astype(np.int64) % 6
    fraction = h - np.floor(h)
    p = value * (1.0 - saturation)
    q = value * (1.0 - saturation * fraction)
    t = value * (1.0 - saturation * (1.0 - fraction))
    red = np.select(
        [index == 0, index == 1, index == 2, index == 3, index == 4, index == 5],
        [value, q, p, p, t, value],
    )
    green = np.select(
        [index == 0, index == 1, index == 2, index == 3, index == 4, index == 5],
        [t, value, value, q, p, p],
    )
    blue = np.select(
        [index == 0, index == 1, index == 2, index == 3, index == 4, index == 5],
        [p, p, t, value, value, q],
    )
    return np.stack([red, green, blue], axis=-1)


def _apply_secondaries_array(out: np.ndarray, layers: list[dict]) -> np.ndarray:
    active = [layer for layer in layers if layer["enabled"]]
    if not active:
        return out
    height, width = out.shape[0], out.shape[1]
    for layer in active:
        adjust = layer["adjust"]
        if (
            adjust["exposure_ev"] == 0.0
            and adjust["saturation"] == 1.0
            and adjust.get("hue_shift", 0.0) == 0.0
        ):
            continue
        base = np.clip(out, 0.0, 1.0)
        mask = secondary_mask(layer, base)
        exposure = 2.0 ** adjust["exposure_ev"]
        exposed = np.clip(base * exposure, 0.0, 1.0)
        y = exposed @ _LUMA
        adjusted = np.clip(
            y[..., None] + adjust["saturation"] * (exposed - y[..., None]), 0.0, 1.0
        )
        shift = float(adjust.get("hue_shift", 0.0))
        if shift:
            hue, saturation, value = _rgb_to_hsv_array(adjusted)
            adjusted = _hsv_to_rgb_array(hue + shift, saturation, value)
        out = out + mask[..., None] * (adjusted - out)
    return out


_HLG_A = 0.17883277
_HLG_B = 1.0 - 4.0 * _HLG_A
_HLG_C = 0.5 - _HLG_A * np.log(4.0 * _HLG_A)
_MATRIX_2020_TO_XYZ = np.array(RGB2020_TO_XYZ, dtype=np.float64)
_MATRIX_XYZ_TO_709 = np.array(XYZ_TO_RGB709, dtype=np.float64)
_LUMA_709 = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def _hermite_array(values, x0, x1, y0, y1, m0, m1):
    width = x1 - x0
    t = (values - x0) / width
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * y0
        + (t3 - 2.0 * t2 + t) * width * m0
        + (-2.0 * t3 + 3.0 * t2) * y1
        + (t3 - t2) * width * m1
    )


def _hlg_to_sdr_array(values: np.ndarray) -> np.ndarray:
    code = np.clip(values, 0.0, 1.0)
    scene = np.where(
        code <= 0.5,
        code * code / 3.0,
        (np.exp((code - _HLG_C) / _HLG_A) + _HLG_B) / 12.0,
    )
    luma = scene @ np.array(BT2020_LUMA, dtype=np.float64)
    gain = np.where(luma > 0.0, 291.0 * np.power(np.maximum(luma, 1e-12), 0.03), 0.0)
    display = scene * gain[..., None]
    xyz = display @ _MATRIX_2020_TO_XYZ.T
    y = xyz[..., 1]
    mapped = np.where(y <= 55.0, np.maximum(y, 0.0), 0.0)
    seg1 = _hermite_array(
        y, 55.0, 74.09229312124313, 55.0, 69.62998201252866, 1.0, 0.23676547429416755
    )
    mapped = np.where((y > 55.0) & (y <= 74.09229312124313), seg1, mapped)
    seg2 = _hermite_array(
        y,
        74.09229312124313,
        291.00000807316985,
        69.62998201252866,
        100.0,
        0.23676547429416755,
        0.0,
    )
    mapped = np.where((y > 74.09229312124313) & (y <= 291.00000807316985), seg2, mapped)
    mapped = np.where(y > 291.00000807316985, 100.0, mapped)
    scale = np.where(y > 0.0, mapped / np.maximum(y, 1e-12), 0.0)
    raw = ((xyz * scale[..., None]) @ _MATRIX_XYZ_TO_709.T) / 100.0
    inside = np.all((raw >= 0.0) & (raw <= 1.0), axis=-1)
    neutral = raw @ _LUMA_709
    bad = ~inside & ((neutral < 0.0) | (neutral > 1.0))
    if np.any(bad):
        raise ValueError("tone_mapped_luminance_outside_target_volume")
    delta = raw - neutral[..., None]
    with np.errstate(divide="ignore", invalid="ignore"):
        scale_pos = np.where(delta > 0.0, (1.0 - neutral[..., None]) / np.maximum(delta, 1e-12), np.inf)
        scale_neg = np.where(delta < 0.0, -neutral[..., None] / np.minimum(delta, -1e-12), np.inf)
    fit = np.minimum(1.0, np.minimum(scale_pos.min(-1), scale_neg.min(-1)))
    mapped_rgb = np.where(inside[..., None], raw, neutral[..., None] + fit[..., None] * delta)
    mapped_rgb = np.where(np.abs(mapped_rgb) <= 1e-12, 0.0, mapped_rgb)
    mapped_rgb = np.where(np.abs(mapped_rgb - 1.0) <= 1e-12, 1.0, mapped_rgb)
    mapped_rgb = np.clip(mapped_rgb, 0.0, 1.0)
    return np.power(np.maximum(mapped_rgb, 0.0), 1.0 / 2.4)


def _slog2_to_rec709_array(values: np.ndarray) -> np.ndarray:
    code = np.clip(values, 0.0, 1.0)
    ire = (code * 1023.0 - 64.0) / 876.0
    high = (
        219.0
        * (
            np.power(10.0, (ire - 0.616596 - 0.03) / 0.432699)
            - 0.037584
        )
        / 155.0
    )
    low = (ire - 0.030001222851889303) / 3.53881278538813
    scene = np.where(ire >= 0.030001222851889303, high, low) * 0.9
    linear709 = scene @ _MATRIX_SGAMUT_TO_709.T
    encoded = np.where(
        linear709 < 0.018,
        4.5 * linear709,
        1.099 * np.power(np.maximum(linear709, 0.0), 0.45) - 0.099,
    )
    return np.clip(encoded, 0.0, 1.0)


def _slog3_to_rec709_array(values: np.ndarray) -> np.ndarray:
    code = np.clip(values, 0.0, 1.0)
    exponent = (code * 1023.0 - 420.0) / 261.5
    log_scene = np.power(10.0, exponent) * 0.19 - 0.01
    linear_scene = (code * 1023.0 - 95.0) * 0.01125 / (171.2102946929 - 95.0)
    scene = np.where(code >= _SLOG3_CUT_CODE, log_scene, linear_scene)
    linear709 = scene @ _MATRIX_CINE_TO_709.T
    encoded = np.where(
        linear709 < 0.018,
        4.5 * linear709,
        1.099 * np.power(np.maximum(linear709, 0.0), 0.45) - 0.099,
    )
    return np.clip(encoded, 0.0, 1.0)




def _apply_levels_array(out: np.ndarray, levels: dict) -> np.ndarray:
    for channel, key in enumerate(("r", "g", "b")):
        level = levels[key]
        span = 1.0 - level["in"]
        values = np.clip(out[..., channel], 0.0, 1.0)
        values = np.clip((values - level["in"]) / span, 0.0, None) ** (1.0 / level["gamma"])
        out[..., channel] = values * level["out"]
    return out


def _hue_direction_array(hue: float) -> np.ndarray:
    red, green, blue = colorsys.hsv_to_rgb((hue % 360.0) / 360.0, 1.0, 1.0)
    mean = (red + green + blue) / 3.0
    return np.array([red - mean, green - mean, blue - mean], dtype=np.float64)


def _apply_creative_array(out: np.ndarray, grade: dict) -> np.ndarray:
    out = _apply_levels_array(out, grade["levels"])
    split = grade["split_tone"]
    if split["enabled"]:
        luma = out @ _LUMA
        balance = split["balance"]
        if balance > 0.0:
            shadow_weight = np.clip((balance - luma) / balance, 0.0, 1.0)
        else:
            shadow_weight = np.where(luma <= 0.0, 1.0, 0.0)
        if balance < 1.0:
            highlight_weight = np.clip((luma - balance) / (1.0 - balance), 0.0, 1.0)
        else:
            highlight_weight = np.where(luma >= 1.0, 1.0, 0.0)
        shadow = _hue_direction_array(split["shadow_hue"]) * split["shadow_strength"]
        highlight = _hue_direction_array(split["highlight_hue"]) * split["highlight_strength"]
        out = out + shadow * shadow_weight[..., None] + highlight * highlight_weight[..., None]
    mono = grade["monochrome"]
    if mono["enabled"]:
        luma = out @ _LUMA
        out = out * (1.0 - mono["amount"]) + luma[..., None] * mono["amount"]
    return out






_HDR_CENTERS = np.array([-6.0, -4.5, -3.0, -1.5, -0.5, 0.5], dtype=np.float64)


def _apply_hdr_zones_array(out: np.ndarray, zones: dict) -> np.ndarray:
    if not zones["enabled"]:
        return out
    luma = np.clip(out @ _LUMA, 1e-6, None)
    level = np.log2(luma)
    weights = np.exp(-0.5 * ((level[..., None] - _HDR_CENTERS) / 1.0) ** 2)
    total = weights.sum(axis=-1, keepdims=True)
    weights = np.where(total > 0.0, weights / np.maximum(total, 1e-300), 1.0 / 6.0)
    exposures = np.asarray(zones["exposure"], dtype=np.float64)
    sats = np.asarray(zones["saturation"], dtype=np.float64)
    stops = weights @ exposures
    sat = weights @ sats
    out = out * (2.0 ** stops)[..., None]
    y = out @ _LUMA
    out = y[..., None] + sat[..., None] * (out - y[..., None])
    out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)
    if zones["protect"]:
        over = np.maximum(out - 0.9, 0.0)
        out = np.where(out > 0.9, 0.9 + over / (1.0 + over * 4.0), out)
    return out



_HUE_STOPS = np.array([0.0, 90.0, 180.0, 270.0, 360.0], dtype=np.float64)




def _bilinear_grid(grid: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    x = np.clip(u, 0.0, 1.0) * 3.0
    y = np.clip(v, 0.0, 1.0) * 3.0
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    x1 = np.minimum(x0 + 1, 3)
    y1 = np.minimum(y0 + 1, 3)
    tx = x - x0
    ty = y - y0
    return (
        grid[y0, x0] * (1 - tx) * (1 - ty)
        + grid[y0, x1] * tx * (1 - ty)
        + grid[y1, x0] * (1 - tx) * ty
        + grid[y1, x1] * tx * ty
    )




_WARPER_ANCHOR_HUES = np.array([0.0, 60.0, 120.0, 180.0, 240.0, 300.0], dtype=np.float64)


def _apply_color_warper_array(out: np.ndarray, warper: dict) -> np.ndarray:
    if not warper["enabled"] or warper["amount"] <= 0.0:
        return out
    hue, saturation, value = _rgb_to_hsv_array(np.clip(out, 0.0, 1.0))
    distance = np.abs(hue[..., None] - _WARPER_ANCHOR_HUES)
    distance = np.minimum(distance, 360.0 - distance)
    hue_weights = np.clip(1.0 - distance / 60.0, 0.0, 1.0)
    levels = np.array([ring["sat_level"] for ring in warper["rings"]], dtype=np.float64)
    radial = np.clip(1.0 - np.abs(saturation[..., None] - levels) / 0.5, 0.0, 1.0)
    weights = radial[..., :, None] * hue_weights[..., None, :]
    total = np.maximum(weights.sum(axis=(-2, -1), keepdims=True), 1e-9)
    shifts = np.array([ring["hue_shift"] for ring in warper["rings"]], dtype=np.float64)
    scales = np.array([ring["sat_scale"] for ring in warper["rings"]], dtype=np.float64)
    shift = (weights * shifts).sum(axis=(-2, -1)) / total[..., 0, 0]
    scale = (weights * scales).sum(axis=(-2, -1)) / total[..., 0, 0]
    new_hue = (hue + shift) % 360.0
    new_sat = np.clip(saturation * scale, 0.0, 2.0)
    warped = _hsv_to_rgb_array(new_hue, new_sat, value)
    amount = warper["amount"]
    return out * (1.0 - amount) + warped * amount

def _apply_chroma_luma_array(out: np.ndarray, table: dict) -> np.ndarray:
    if not table["enabled"]:
        return out
    red, green, blue = out[..., 0], out[..., 1], out[..., 2]
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    cb = -0.1146 * red - 0.3854 * green + 0.5 * blue
    cr = 0.5 * red - 0.4542 * green - 0.0458 * blue
    grids = {
        key: np.asarray(table[key], dtype=np.float64).reshape(4, 4)
        for key in ("cb", "cr", "luma")
    }
    dcb = _bilinear_grid(grids["cb"], cb + 0.5, cr + 0.5)
    dcr = _bilinear_grid(grids["cr"], cb + 0.5, cr + 0.5)
    dy = _bilinear_grid(grids["luma"], cb + 0.5, cr + 0.5)
    luma = luma + dy
    cb = cb + dcb
    cr = cr + dcr
    result = np.empty_like(out)
    result[..., 0] = luma + 1.5748 * cr
    result[..., 1] = luma - 0.1873 * cb - 0.4681 * cr
    result[..., 2] = luma + 1.8556 * cb
    return np.clip(result, -_WORK_LIMIT, _WORK_LIMIT)

def _apply_hue_curve_array(out: np.ndarray, curve: dict) -> np.ndarray:
    if not curve["enabled"]:
        return out
    hue, saturation, value = _rgb_to_hsv_array(np.clip(out, 0.0, 1.0))
    shift = np.interp(hue, _HUE_STOPS, np.asarray(curve["shifts"], dtype=np.float64))
    return _hsv_to_rgb_array((hue + shift) % 360.0, saturation, value)

def _apply_hue_sectors_array(out: np.ndarray, sectors: dict) -> np.ndarray:
    if not sectors["enabled"]:
        return out
    hue, saturation, value = _rgb_to_hsv_array(np.clip(out, 0.0, 1.0))
    shifts = np.asarray(sectors["hue_shift"], dtype=np.float64)
    sats = np.asarray(sectors["saturation"], dtype=np.float64)
    lumas = np.asarray(sectors["luma"], dtype=np.float64)
    index = np.floor((hue + 10.0) / 20.0).astype(np.int64) % HUE_SECTORS
    center = index * 20.0
    distance = np.abs(hue - center)
    distance = np.minimum(distance, 360.0 - distance)
    plus = (index + 1) % HUE_SECTORS
    minus = (index - 1) % HUE_SECTORS
    d_plus = np.abs(hue - plus * 20.0)
    d_plus = np.minimum(d_plus, 360.0 - d_plus)
    d_minus = np.abs(hue - minus * 20.0)
    d_minus = np.minimum(d_minus, 360.0 - d_minus)
    other = np.where(d_plus <= d_minus, plus, minus)
    weight = np.clip(1.0 - distance / 20.0, 0.0, 1.0)
    shift = weight * shifts[index] + (1.0 - weight) * shifts[other]
    sat_factor = weight * sats[index] + (1.0 - weight) * sats[other]
    luma_factor = weight * lumas[index] + (1.0 - weight) * lumas[other]
    new_hue = (hue + shift) % 360.0
    new_sat = np.clip(saturation * (1.0 + sat_factor), 0.0, 2.0)
    new_value = np.clip(value * (1.0 + luma_factor), 0.0, 4.0)
    return _hsv_to_rgb_array(new_hue, new_sat, new_value)



_NEUTRAL_PRIMARY = {"exposure_ev": 0.0, "wb_temp_offset": 0.0, "contrast": 1.0, "saturation": 1.0}


def _apply_primary_array(out: np.ndarray, primary: dict) -> np.ndarray:
    exposure = 2.0 ** primary["exposure_ev"]
    wb = primary["wb_temp_offset"]
    out[..., 0] = out[..., 0] * exposure * (1.0 + wb)
    out[..., 1] = out[..., 1] * exposure
    out[..., 2] = out[..., 2] * exposure * (1.0 - wb)
    contrast = primary["contrast"]
    out = 0.5 + contrast * (out - 0.5)
    out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)
    y = out @ _LUMA
    out = y[..., None] + primary["saturation"] * (out - y[..., None])
    return np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)




def _apply_cdl_array(out: np.ndarray, cdl: dict) -> np.ndarray:
    slope = np.array(cdl["slope"], dtype=np.float64)
    offset = np.array(cdl["offset"], dtype=np.float64)
    power = np.array(cdl["power"], dtype=np.float64)
    shaped = out * slope + offset
    if np.all(power == 1.0):
        out = np.clip(shaped, -_WORK_LIMIT, _WORK_LIMIT)
    else:
        result = np.empty_like(shaped)
        for channel in range(3):
            result[..., channel] = _pow_safe(shaped[..., channel], float(power[channel]))
        out = np.clip(result, -_WORK_LIMIT, _WORK_LIMIT)
    y = out @ _LUMA
    out = y[..., None] + cdl["saturation"] * (out - y[..., None])
    return np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)

_NEUTRAL_LEVELS = {channel: {"in": 0.0, "gamma": 1.0, "out": 1.0} for channel in ("r", "g", "b")}
_NEUTRAL_SPLIT = {
    "enabled": False,
    "shadow_hue": 210.0,
    "shadow_strength": 0.0,
    "highlight_hue": 45.0,
    "highlight_strength": 0.0,
    "balance": 0.5,
}
_NEUTRAL_MONO = {"enabled": False, "amount": 1.0}


def _apply_graph_node_array(
    out: np.ndarray, node: dict, base: dict, lut_data, style_data
) -> np.ndarray:
    grade = node["grade"]
    merged = dict(_NEUTRAL_PRIMARY)
    for key in ("exposure_ev", "contrast", "saturation", "wb_temp_offset"):
        if key in grade:
            merged[key] = grade[key]
    previous = out.copy()
    out = _apply_primary_array(out, merged)
    if "curve" in grade:
        out = _apply_curve_array(out, grade["curve"]["master"])
        for channel, key in enumerate(("r", "g", "b")):
            out[..., channel] = _apply_curve_array(out[..., channel], grade["curve"][key])
    if "cdl" in grade:
        out = _apply_cdl_array(out, grade["cdl"])
    if any(key in grade for key in ("levels", "split_tone", "monochrome")):
        out = _apply_creative_array(
            out,
            {
                "levels": grade.get("levels", _NEUTRAL_LEVELS),
                "split_tone": grade.get("split_tone", _NEUTRAL_SPLIT),
                "monochrome": grade.get("monochrome", _NEUTRAL_MONO),
            },
        )
    if "hue_sectors" in grade:
        out = _apply_hue_sectors_array(out, grade["hue_sectors"])
    if "secondary" in grade:
        out = _apply_secondaries_array(out, [grade["secondary"]])
    if "lut" in grade:
        spec = grade["lut"]
        ref = base["lut"] if spec["slot"] == 0 else base["style_lut"]
        data = lut_data if spec["slot"] == 0 else style_data
        if spec["enabled"] and spec["intensity"] > 0.0:
            if data is None:
                raise ValueError("enabled node LUT requires lut data")
            size = int(data["size"]) if isinstance(data, dict) else int(ref["size"])
            looked = _sample_lut_array(
                data, size, out, ref.get("domain_min"), ref.get("domain_max")
            )
            out = (1.0 - spec["intensity"]) * out + spec["intensity"] * looked
    mix = node["mix"]
    if mix < 1.0:
        out = previous + mix * (out - previous)
    return out


def _apply_graph_array(
    out: np.ndarray, graph: dict, base: dict, lut_data=None, style_data=None
) -> np.ndarray:
    by_id = {node["id"]: node for node in graph["nodes"]}
    incoming = {edge["to"]: edge for edge in graph["edges"]}
    outgoing = {edge["from"]: edge["to"] for edge in graph["edges"]}
    input_id = next(node["id"] for node in graph["nodes"] if node["type"] == 0)
    mixes = [node for node in graph["nodes"] if node["type"] == 2]
    if mixes:
        mix = mixes[0]
        chains = []
        for port in (0, 1):
            edge = next(
                item
                for item in graph["edges"]
                if item["to"] == mix["id"] and item["toPort"] == port
            )
            chain = []
            current = edge["from"]
            while current != input_id:
                chain.append(by_id[current])
                current = incoming[current]["from"]
            chains.append(list(reversed(chain)))
        lanes = [out.copy(), out.copy()]
        for index, chain in enumerate(chains):
            lane = lanes[index]
            for node in chain:
                if node["enabled"]:
                    lane = _apply_graph_node_array(lane, node, base, lut_data, style_data)
            lanes[index] = lane
        t = mix["mix"] if mix["enabled"] else 0.0
        return lanes[0] * (1.0 - t) + lanes[1] * t
    current = input_id
    while True:
        node = by_id[current]
        if node["type"] == 1 and node["enabled"]:
            out = _apply_graph_node_array(out, node, base, lut_data, style_data)
        if node["type"] == 5:
            break
        current = outgoing[current]
    return out


def apply_grade_array(rgb: np.ndarray, state: dict, lut=None, style_lut=None) -> np.ndarray:
    """Apply a validated grade_state to an (h, w, 3) float array; returns a new array."""
    pixels = np.asarray(rgb, dtype=np.float64)
    if pixels.ndim != 3 or pixels.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    if not np.isfinite(pixels).all():
        raise ValueError("rgb must be finite")
    grade = validate_grade_state(state)
    out = pixels.copy()

    if grade["input"].get("range") == "limited":
        span = LIMITED_WHITE_10BIT - LIMITED_BLACK_10BIT
        out = np.clip((out - LIMITED_BLACK_10BIT) / span, 0.0, 1.0)

    profile = grade["input"]["profile"]
    if profile == "hlg_bt2100":
        out = _hlg_to_sdr_array(out)
    elif profile == "slog2_sgamut":
        out = _slog2_to_rec709_array(out)
    elif profile == "slog3_sgamut3_cine":
        out = _slog3_to_rec709_array(out)
    elif profile == "s_cinetone_look":
        out = np.clip(out, 0.0, 1.0)
    if profile in ("rec709_sdr", "slog3_sgamut3_cine"):
        black = grade["input"]["black"]
        white = grade["input"]["white"]
        gamma = grade["input"]["gamma"]
        gain = grade["input"]["gain"]
        if black != 0.0 or white != 1.0 or gamma != 1.0 or gain != 1.0:
            span = white - black
            out = np.maximum(0.0, (out - black) / span)
            out = gain * _pow_safe(out, 1.0 / gamma)

    if grade["schema"] in (SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) and grade["graph"]["enabled"]:
        out = _apply_primary_array(out, grade["primary"])
        out = _apply_graph_array(out, grade["graph"], grade, lut, style_lut)
    else:
        out = _apply_primary_array(out, grade["primary"])

    if grade["schema"] in (SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        grid = np.linspace(0.0, 1.0, _CURVE_TABLE_SIZE)
        master_table = _apply_curve_array(grid, grade["curve"]["master"])
        for channel, key in enumerate(("r", "g", "b")):
            channel_table = _apply_curve_array(master_table, grade["curve"][key])
            out[..., channel] = _curve_table_lookup(out[..., channel], channel_table)
        out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)

    out = _apply_cdl_array(out, grade["cdl"])
    out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)

    if grade["schema"] in (SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        levels_neutral = all(
            level["in"] == 0.0 and level["gamma"] == 1.0 and level["out"] == 1.0
            for level in grade["levels"].values()
        )
        if not levels_neutral or grade["split_tone"]["enabled"] or grade["monochrome"]["enabled"]:
            out = _apply_creative_array(out, grade)
    if grade["schema"] in (SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        out = _apply_hue_sectors_array(out, grade["hue_sectors"])
    if grade["schema"] in (SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        out = _apply_hue_curve_array(out, grade["hue_curve"])
    if grade["schema"] in (SCHEMA_V15, SCHEMA_V16):
        out = _apply_chroma_luma_array(out, grade["chroma_luma"])
    if grade["schema"] == SCHEMA_V16:
        out = _apply_color_warper_array(out, grade["color_warper"])
    if grade["schema"] in (SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        out = _apply_hdr_zones_array(out, grade["hdr_zones"])

    if grade["schema"] in (SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        out = _apply_secondaries_array(out, grade["secondaries"])

    lut_state = grade["lut"]
    if lut_state["enabled"] and lut_state["intensity"] > 0.0:
        t = float(lut_state["intensity"])
        if grade["schema"] in (SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            if lut is None:
                raise ValueError("enabled v1 LUT requires lut data")
            looked = _sample_lut_array(
                lut,
                int(lut_state["size"]),
                out,
                lut_state.get("domain_min") if grade["schema"] in (SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) else None,
                lut_state.get("domain_max") if grade["schema"] in (SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) else None,
            )
        else:
            looked = 0.5 + 0.92 * (out - 0.5)
        out = (1.0 - t) * out + t * looked
        out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)
    if grade["schema"] in (SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        style = grade["style_lut"]
        if style["enabled"] and style["intensity"] > 0.0:
            if style_lut is None:
                raise ValueError("enabled style LUT requires lut data")
            t = float(style["intensity"])
            looked = _sample_lut_array(
                style_lut,
                int(style["size"]),
                out,
                style.get("domain_min") if grade["schema"] in (SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) else None,
                style.get("domain_max") if grade["schema"] in (SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) else None,
            )
            out = (1.0 - t) * out + t * looked
            out = np.clip(out, -_WORK_LIMIT, _WORK_LIMIT)

    output = grade["output"]
    lo = output["black"]
    hi = output["white"]
    soft = output["softclip"]
    if soft > 0.0:
        out = _soft_toward_hi(out, hi, soft)
        out = _soft_toward_lo(out, lo, soft)
    out = np.clip(out, lo, hi)
    return np.clip(out, 0.0, 1.0)


def qimage_to_array(image: QImage) -> np.ndarray:
    """Convert a QImage to an (h, w, 3) float64 array in 0..1 without alpha loss."""
    if image.isNull():
        raise ValueError("image is null")
    converted = image.convertToFormat(QImage.Format.Format_RGB888)
    width = converted.width()
    height = converted.height()
    stride = converted.bytesPerLine()
    buffer = np.frombuffer(converted.constBits(), dtype=np.uint8, count=height * stride)
    rows = buffer.reshape(height, stride)[:, : width * 3].reshape(height, width, 3)
    return rows.astype(np.float64) / 255.0


def array_to_qimage(rgb: np.ndarray) -> QImage:
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    data = np.rint(np.clip(values, 0.0, 1.0) * 255.0).astype(np.uint8)
    contiguous = np.ascontiguousarray(data)
    height, width, _ = contiguous.shape
    image = QImage(
        contiguous.data,
        width,
        height,
        3 * width,
        QImage.Format.Format_RGB888,
    )
    return image.copy()


def render_qimage(
    image: QImage, state: dict, mode: str = "graded", lut=None, style_lut=None
) -> QImage:
    """Return raw or graded pixels for one image."""
    if mode == "raw":
        return image.copy()
    if mode != "graded":
        raise ValueError("mode must be raw|graded")
    return array_to_qimage(apply_grade_array(qimage_to_array(image), state, lut, style_lut))


def preview_scale(image: QImage, max_edge: int = 900) -> QImage:
    """Downscale for interactive rendering; keeps aspect ratio."""
    if max_edge <= 0:
        raise ValueError("max_edge must be positive")
    if max(image.width(), image.height()) <= max_edge:
        return image.copy()
    return image.scaled(
        max_edge,
        max_edge,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def luma_histogram(rgb: np.ndarray, bins: int = 128) -> np.ndarray:
    """Normalised luminance histogram (peak = 1) for the preview scope."""
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    if bins <= 0:
        raise ValueError("bins must be positive")
    luma = values @ _LUMA
    counts, _ = np.histogram(np.clip(luma, 0.0, 1.0), bins=bins, range=(0.0, 1.0))
    peak = float(counts.max())
    return counts.astype(np.float64) / peak if peak > 0 else counts.astype(np.float64)


def neutral_check(state: dict) -> bool:
    """True when the render is expected to be pixel identical to the source."""
    grade = validate_grade_state(state)
    primary = grade["primary"]
    cdl = grade["cdl"]
    lut = grade["lut"]
    output = grade["output"]
    inp = grade["input"]
    return (
        inp["profile"] == "rec709_sdr"
        and math.isclose(inp["black"], 0.0)
        and math.isclose(inp["white"], 1.0)
        and math.isclose(inp["gamma"], 1.0)
        and math.isclose(inp["gain"], 1.0)
        and math.isclose(primary["exposure_ev"], 0.0)
        and math.isclose(primary["wb_temp_offset"], 0.0)
        and math.isclose(primary["contrast"], 1.0)
        and math.isclose(primary["saturation"], 1.0)
        and all(math.isclose(v, 1.0) for v in cdl["slope"])
        and all(math.isclose(v, 0.0) for v in cdl["offset"])
        and all(math.isclose(v, 1.0) for v in cdl["power"])
        and math.isclose(cdl["saturation"], 1.0)
        and not lut["enabled"]
        and math.isclose(output["black"], 0.0)
        and math.isclose(output["white"], 1.0)
        and math.isclose(output["softclip"], 0.0)
    )


def reference_apply(rgb: np.ndarray, state: dict) -> np.ndarray:
    """Slow reference path used by tests and by very small images."""
    height, width, _ = np.shape(rgb)
    rows = rgb.reshape(-1, 3).tolist()
    graded = apply_grade_state(rows, state)
    return np.asarray(graded, dtype=np.float64).reshape(height, width, 3)


__all__ = [
    "apply_grade_array",
    "array_to_qimage",
    "luma_histogram",
    "neutral_check",
    "preview_scale",
    "qimage_to_array",
    "reference_apply",
    "render_qimage",
]
