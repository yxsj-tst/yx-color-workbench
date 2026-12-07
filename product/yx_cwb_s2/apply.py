"""Deterministic float-RGB apply chain for grade_state v0 and v1. No OBS/GPU.

v0 keeps the historical placeholder LUT.  v1 adds master/RGB curves and a real
3D LUT supplied by the caller as ``{"size": n, "data": [r,g,b, ...]}`` ordered
red-fastest (the .cube order).
"""

from __future__ import annotations

import colorsys
import math
from typing import Sequence

from .grade_state import (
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
    validate_grade_state,
)
from .curve import curve_value
from .hlg import hlg_to_sdr_signal
from .input_transforms import (
    expand_limited_signal,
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


def _graph_order(graph: dict) -> list[dict]:
    by_id = {node["id"]: node for node in graph["nodes"]}
    outgoing = {edge["from"]: edge["to"] for edge in graph["edges"]}
    start = next(node["id"] for node in graph["nodes"] if node["type"] == 0)
    order: list[dict] = []
    current = start
    while current in by_id:
        node = by_id[current]
        order.append(node)
        if node["type"] == 5:
            break
        current = outgoing[current]
    return order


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


_NEUTRAL_PRIMARY = {"exposure_ev": 0.0, "wb_temp_offset": 0.0, "contrast": 1.0, "saturation": 1.0}


def _apply_graph_node(
    pixels: list[list[float]], node: dict, base: dict, lut_data, style_data, size
) -> None:
    grade = node["grade"]
    merged = dict(_NEUTRAL_PRIMARY)
    for key in ("exposure_ev", "contrast", "saturation", "wb_temp_offset"):
        if key in grade:
            merged[key] = grade[key]
    previous = [list(pixel) for pixel in pixels]
    _apply_primary(pixels, merged)
    if "curve" in grade:
        _apply_curves(pixels, grade["curve"])
    if "cdl" in grade:
        _apply_cdl(pixels, grade["cdl"])
    if any(key in grade for key in ("levels", "split_tone", "monochrome")):
        _apply_creative(
            pixels,
            grade.get("levels", _NEUTRAL_LEVELS),
            grade.get("split_tone", _NEUTRAL_SPLIT),
            grade.get("monochrome", _NEUTRAL_MONO),
        )
    if "hue_sectors" in grade:
        _apply_hue_sectors(pixels, grade["hue_sectors"])
    if "secondary" in grade:
        _apply_secondaries(pixels, [grade["secondary"]], size)
    if "lut" in grade:
        spec = grade["lut"]
        if spec["slot"] == 0:
            _apply_node_lut(pixels, spec, base["lut"], lut_data)
        else:
            _apply_node_lut(pixels, spec, base["style_lut"], style_data)
    mix = node["mix"]
    if mix < 1.0:
        for index, pixel in enumerate(pixels):
            old = previous[index]
            pixels[index] = [
                old[channel] + mix * (pixel[channel] - old[channel])
                for channel in range(3)
            ]


def _apply_graph(
    pixels: list[list[float]], graph: dict, base: dict, lut_data=None, style_data=None, size=None
) -> None:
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
        lanes = [[list(pixel) for pixel in pixels] for _ in range(2)]
        for lane, chain in zip(lanes, chains):
            for node in chain:
                if node["enabled"]:
                    _apply_graph_node(lane, node, base, lut_data, style_data, size)
        if not mix["enabled"]:
            t = 0.0
        else:
            t = mix["mix"]
        for index in range(len(pixels)):
            pixels[index] = [
                lanes[0][index][channel] * (1.0 - t) + lanes[1][index][channel] * t
                for channel in range(3)
            ]
        return
    current = input_id
    while True:
        node = by_id[current]
        if node["type"] == 1 and node["enabled"]:
            _apply_graph_node(pixels, node, base, lut_data, style_data, size)
        if node["type"] == 5:
            break
        current = outgoing[current]


def _apply_input(pixels: list[list[float]], inp: dict) -> None:
    if inp.get("range") == "limited":
        for pixel in pixels:
            pixel[:] = expand_limited_signal(pixel)
    profile = inp["profile"]
    if profile == "hlg_bt2100":
        for pixel in pixels:
            pixel[:] = hlg_to_sdr_signal(pixel)
    elif profile == "slog2_sgamut":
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
    return curve_value(points, value)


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


def _apply_node_lut(pixels: list[list[float]], spec: dict, ref: dict, data) -> None:
    if not spec["enabled"] or spec["intensity"] <= 0.0:
        return
    if data is None:
        raise ProtocolError("enabled node LUT requires lut data")
    if type(data) is dict:
        size = int(data["size"])
        table = data["data"]
    else:
        size = ref["size"]
        table = data
    low = ref.get("domain_min", [0.0, 0.0, 0.0])
    high = ref.get("domain_max", [1.0, 1.0, 1.0])
    span = [high[i] - low[i] for i in range(3)]
    t = spec["intensity"]
    for pixel in pixels:
        mapped = [min(1.0, max(0.0, (pixel[i] - low[i]) / span[i])) for i in range(3)]
        looked = _sample_lut(table, size, mapped)
        for c in range(3):
            pixel[c] = _finite_work((1.0 - t) * pixel[c] + t * looked[c])



def _apply_lut_v2(pixels: list[list[float]], lut: dict, data) -> None:
    if not lut["enabled"] or lut["intensity"] <= 0.0:
        return
    if data is None:
        raise ProtocolError("enabled LUT requires lut data")
    size = lut["size"]
    if type(data) is dict:
        require(int(data.get("size", -1)) == size, "lut data size mismatch")
        table = data["data"]
    else:
        table = data
    low = lut.get("domain_min", [0.0, 0.0, 0.0])
    high = lut.get("domain_max", [1.0, 1.0, 1.0])
    span = [high[i] - low[i] for i in range(3)]
    t = lut["intensity"]
    for pixel in pixels:
        mapped = [min(1.0, max(0.0, (pixel[i] - low[i]) / span[i])) for i in range(3)]
        looked = _sample_lut(table, size, mapped)
        for c in range(3):
            pixel[c] = _finite_work((1.0 - t) * pixel[c] + t * looked[c])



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


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))


def _hue_mask(hue: float, center: float, width: float, softness: float) -> float:
    if width >= 180.0:
        return 1.0
    distance = abs(hue - center)
    distance = min(distance, 360.0 - distance)
    if distance >= width:
        return 0.0
    inner = width * (1.0 - softness)
    if distance <= inner:
        return 1.0
    if width <= inner:
        return 0.0
    return (width - distance) / (width - inner)


def _range_mask(value: float, low: float, high: float, softness: float) -> float:
    if low <= value <= high:
        return 1.0
    half = softness * (high - low) / 2.0
    if half <= 0.0:
        return 0.0
    if value < low:
        return _clamp01(1.0 - (low - value) / half)
    return _clamp01(1.0 - (value - high) / half)


def _window_mask(window: dict, x: float, y: float) -> float:
    if not window["enabled"]:
        return 1.0
    if not (window["left"] <= x <= window["right"] and window["top"] <= y <= window["bottom"]):
        return 0.0
    feather = window["feather"]
    if feather <= 0.0:
        return 1.0
    distance = min(x - window["left"], window["right"] - x, y - window["top"], window["bottom"] - y)
    return _clamp01(distance / feather)


def _secondary_mask(layer: dict, pixel: Sequence[float], x: float, y: float) -> float:
    red, green, blue = (_clamp01(pixel[0]), _clamp01(pixel[1]), _clamp01(pixel[2]))
    hue, sat, _value = colorsys.rgb_to_hsv(red, green, blue)
    qualifier = layer["qualifier"]
    luma = _LUMA[0] * red + _LUMA[1] * green + _LUMA[2] * blue
    mask = _hue_mask(hue * 360.0, qualifier["hue_center"], qualifier["hue_width"], qualifier["softness"])
    mask *= _range_mask(sat, qualifier["sat_range"][0], qualifier["sat_range"][1], qualifier["softness"])
    mask *= _range_mask(luma, qualifier["luma_range"][0], qualifier["luma_range"][1], qualifier["softness"])
    mask *= _window_mask(layer["window"], x, y)
    return mask


def _secondary_adjust(pixel: list[float], layer: dict, mask: float) -> list[float]:
    exposure = 2.0 ** layer["adjust"]["exposure_ev"]
    saturation = layer["adjust"]["saturation"]
    base = [_clamp01(value) for value in pixel[:3]]
    exposed = [_clamp01(value * exposure) for value in base]
    luma = _LUMA[0] * exposed[0] + _LUMA[1] * exposed[1] + _LUMA[2] * exposed[2]
    adjusted = [_clamp01(luma + saturation * (value - luma)) for value in exposed]
    hue_shift = layer["adjust"].get("hue_shift", 0.0)
    if hue_shift:
        hue, sat, value = colorsys.rgb_to_hsv(*adjusted)
        adjusted = list(colorsys.hsv_to_rgb((hue + hue_shift / 360.0) % 1.0, sat, value))
    return [value + mask * (new - value) for value, new in zip(pixel[:3], adjusted)]


def _levels_value(value: float, level: dict) -> float:
    x = _clamp01(value)
    span = 1.0 - level["in"]
    t = max(0.0, (x - level["in"]) / span)
    if t > 0.0:
        t = t ** (1.0 / level["gamma"])
    return t * level["out"]


def _hue_direction(hue: float) -> tuple[float, float, float]:
    red, green, blue = colorsys.hsv_to_rgb((hue % 360.0) / 360.0, 1.0, 1.0)
    mean = (red + green + blue) / 3.0
    return red - mean, green - mean, blue - mean


def _apply_creative(pixels: list[list[float]], levels: dict, split_tone: dict, monochrome: dict) -> None:
    for pixel in pixels:
        for channel, key in enumerate(("r", "g", "b")):
            pixel[channel] = _levels_value(pixel[channel], levels[key])
    if split_tone["enabled"]:
        shadow = _hue_direction(split_tone["shadow_hue"])
        highlight = _hue_direction(split_tone["highlight_hue"])
        balance = split_tone["balance"]
        for pixel in pixels:
            luma = _LUMA[0] * pixel[0] + _LUMA[1] * pixel[1] + _LUMA[2] * pixel[2]
            shadow_weight = (
                min(1.0, max(0.0, (balance - luma) / balance))
                if balance > 0.0
                else (1.0 if luma <= 0.0 else 0.0)
            )
            highlight_weight = (
                min(1.0, max(0.0, (luma - balance) / (1.0 - balance)))
                if balance < 1.0
                else (1.0 if luma >= 1.0 else 0.0)
            )
            for channel in range(3):
                pixel[channel] += (
                    shadow[channel] * split_tone["shadow_strength"] * shadow_weight
                    + highlight[channel] * split_tone["highlight_strength"] * highlight_weight
                )
    if monochrome["enabled"]:
        amount = monochrome["amount"]
        for pixel in pixels:
            luma = _LUMA[0] * pixel[0] + _LUMA[1] * pixel[1] + _LUMA[2] * pixel[2]
            for channel in range(3):
                pixel[channel] = pixel[channel] * (1.0 - amount) + luma * amount


_HDR_CENTERS = (-8.0, -6.0, -4.0, -2.0, -0.5, 0.5)


def _apply_hdr_zones(pixels: list[list[float]], zones: dict) -> None:
    if not zones["enabled"]:
        return
    exposures = zones["exposure"]
    sats = zones["saturation"]
    for pixel in pixels:
        luma = 0.2126 * pixel[0] + 0.7152 * pixel[1] + 0.0722 * pixel[2]
        level = math.log2(max(luma, 1e-6))
        weights = []
        total = 0.0
        for center in _HDR_CENTERS:
            weight = math.exp(-0.5 * ((level - center) / 1.0) ** 2)
            weights.append(weight)
            total += weight
        if total <= 0.0:
            weights = [1.0 / 6.0] * 6
        else:
            weights = [weight / total for weight in weights]
        stops = sum(weights[i] * exposures[i] for i in range(6))
        sat = sum(weights[i] * sats[i] for i in range(6))
        scale = 2.0 ** stops
        for channel in range(3):
            pixel[channel] *= scale
        luma_after = 0.2126 * pixel[0] + 0.7152 * pixel[1] + 0.0722 * pixel[2]
        for channel in range(3):
            pixel[channel] = luma_after + sat * (pixel[channel] - luma_after)
            pixel[channel] = _finite_work(pixel[channel])
            if zones["protect"] and pixel[channel] > 0.9:
                over = pixel[channel] - 0.9
                pixel[channel] = 0.9 + over / (1.0 + over * 4.0)


_HUE_STOPS = (0.0, 90.0, 180.0, 270.0, 360.0)


def _grid_weights(u: float, v: float) -> list[tuple[int, float]]:
    x = min(3.0, max(0.0, u)) * 3.0
    y = min(3.0, max(0.0, v)) * 3.0
    x0 = int(math.floor(x))
    y0 = int(math.floor(y))
    x1 = min(x0 + 1, 3)
    y1 = min(y0 + 1, 3)
    tx = x - x0
    ty = y - y0
    return [
        (y0 * 4 + x0, (1 - tx) * (1 - ty)),
        (y0 * 4 + x1, tx * (1 - ty)),
        (y1 * 4 + x0, (1 - tx) * ty),
        (y1 * 4 + x1, tx * ty),
    ]


_WARPER_ANCHOR_HUES = (0.0, 60.0, 120.0, 180.0, 240.0, 300.0)


def _apply_color_warper(pixels: list[list[float]], warper: dict) -> None:
    if not warper["enabled"] or warper["amount"] <= 0.0:
        return
    amount = warper["amount"]
    for pixel in pixels:
        original = (pixel[0], pixel[1], pixel[2])
        red, green, blue = (_clamp01(original[0]), _clamp01(original[1]), _clamp01(original[2]))
        hue, sat, value = colorsys.rgb_to_hsv(red, green, blue)
        hue_deg = hue * 360.0
        shift = 0.0
        scale = 0.0
        total = 0.0
        for ring in warper["rings"]:
            radial = max(0.0, 1.0 - abs(sat - ring["sat_level"]) / 0.5)
            if radial <= 0.0:
                continue
            for anchor_index, anchor_hue in enumerate(_WARPER_ANCHOR_HUES):
                distance = abs(hue_deg - anchor_hue)
                distance = min(distance, 360.0 - distance)
                hue_weight = max(0.0, 1.0 - distance / 60.0)
                weight = radial * hue_weight
                if weight <= 0.0:
                    continue
                shift += weight * ring["hue_shift"][anchor_index]
                scale += weight * ring["sat_scale"][anchor_index]
                total += weight
        if total <= 0.0:
            continue
        shift /= total
        scale /= total
        new_hue = ((hue_deg + shift) % 360.0) / 360.0
        new_sat = min(2.0, max(0.0, sat * scale))
        warped = colorsys.hsv_to_rgb(new_hue, new_sat, value)
        for channel in range(3):
            pixel[channel] = _finite_work(original[channel] * (1 - amount) + warped[channel] * amount)


def _apply_chroma_luma(pixels: list[list[float]], table: dict) -> None:
    if not table["enabled"]:
        return
    cb_offsets = table["cb"]
    cr_offsets = table["cr"]
    luma_offsets = table["luma"]
    for pixel in pixels:
        red, green, blue = pixel
        luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
        cb = -0.1146 * red - 0.3854 * green + 0.5 * blue
        cr = 0.5 * red - 0.4542 * green - 0.0458 * blue
        weights = _grid_weights(cb + 0.5, cr + 0.5)
        dcb = sum(weight * cb_offsets[index] for index, weight in weights)
        dcr = sum(weight * cr_offsets[index] for index, weight in weights)
        dy = sum(weight * luma_offsets[index] for index, weight in weights)
        luma += dy
        cb += dcb
        cr += dcr
        pixel[0] = _finite_work(luma + 1.5748 * cr)
        pixel[1] = _finite_work(luma - 0.1873 * cb - 0.4681 * cr)
        pixel[2] = _finite_work(luma + 1.8556 * cb)


def _apply_hue_curve(pixels: list[list[float]], curve: dict) -> None:
    if not curve["enabled"]:
        return
    shifts = curve["shifts"]
    for pixel in pixels:
        red, green, blue = (_clamp01(pixel[0]), _clamp01(pixel[1]), _clamp01(pixel[2]))
        hue, sat, value = colorsys.rgb_to_hsv(red, green, blue)
        hue_deg = hue * 360.0
        for index in range(4):
            left, right = _HUE_STOPS[index], _HUE_STOPS[index + 1]
            if left <= hue_deg <= right:
                span = right - left
                frac = (hue_deg - left) / span if span else 0.0
                shift = shifts[index] * (1.0 - frac) + shifts[index + 1] * frac
                break
        else:
            shift = shifts[-1]
        pixel[:] = colorsys.hsv_to_rgb(((hue_deg + shift) % 360.0) / 360.0, sat, value)


def _apply_hue_sectors(pixels: list[list[float]], sectors: dict) -> None:
    if not sectors["enabled"]:
        return
    shifts = sectors["hue_shift"]
    sats = sectors["saturation"]
    lumas = sectors["luma"]
    for pixel in pixels:
        red, green, blue = (_clamp01(pixel[0]), _clamp01(pixel[1]), _clamp01(pixel[2]))
        hue, sat, value = colorsys.rgb_to_hsv(red, green, blue)
        hue_deg = hue * 360.0
        shift = sat_factor = luma_factor = 0.0
        for index in range(18):
            center = index * 20.0
            distance = abs(hue_deg - center)
            distance = min(distance, 360.0 - distance)
            weight = max(0.0, 1.0 - distance / 20.0)
            if weight > 0.0:
                shift += weight * shifts[index]
                sat_factor += weight * sats[index]
                luma_factor += weight * lumas[index]
        new_hue = ((hue_deg + shift) % 360.0) / 360.0
        new_sat = min(2.0, max(0.0, sat * (1.0 + sat_factor)))
        new_value = min(4.0, max(0.0, value * (1.0 + luma_factor)))
        pixel[:] = colorsys.hsv_to_rgb(new_hue, new_sat, new_value)


def _apply_secondaries(
    pixels: list[list[float]], layers: list[dict], size: tuple[int, int] | None
) -> None:
    active = [layer for layer in layers if layer["enabled"]]
    if not active:
        return
    if size is None and any(layer["window"]["enabled"] for layer in active):
        raise ProtocolError("secondaries with a window require (height, width)")
    height, width = size if size is not None else (1, 1)
    for layer in active:
        adjust = layer["adjust"]
        if (
            adjust["exposure_ev"] == 0.0
            and adjust["saturation"] == 1.0
            and adjust.get("hue_shift", 0.0) == 0.0
        ):
            continue
        for index, pixel in enumerate(pixels):
            y = index // width / (height - 1) if height > 1 else 0.5
            x = index % width / (width - 1) if width > 1 else 0.5
            mask = _secondary_mask(layer, pixel, x, y)
            if mask <= 0.0:
                continue
            pixels[index] = _secondary_adjust(pixel, layer, mask)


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
    rgb: Sequence[Sequence[float]],
    state: dict,
    lut=None,
    size: tuple[int, int] | None = None,
    style_lut=None,
) -> list[list[float]]:
    """Apply a validated grade_state to RGB triples; returns new pixels."""
    gs = validate_grade_state(state)
    pixels = _as_pixels(rgb)

    _apply_input(pixels, gs["input"])
    if gs["schema"] in (SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16) and gs["graph"]["enabled"]:
        _apply_primary(pixels, gs["primary"])
        _apply_graph(pixels, gs["graph"], gs, lut, style_lut, size)
    else:
        _apply_primary(pixels, gs["primary"])
    if gs["schema"] in (SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
        _apply_curves(pixels, gs["curve"])
        _apply_cdl(pixels, gs["cdl"])
        if gs["schema"] in (SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_creative(pixels, gs["levels"], gs["split_tone"], gs["monochrome"])
        if gs["schema"] in (SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_hue_sectors(pixels, gs["hue_sectors"])
        if gs["schema"] in (SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_hue_curve(pixels, gs["hue_curve"])
        if gs["schema"] in (SCHEMA_V15, SCHEMA_V16):
            _apply_chroma_luma(pixels, gs["chroma_luma"])
        if gs["schema"] == SCHEMA_V16:
            _apply_color_warper(pixels, gs["color_warper"])
        if gs["schema"] in (SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_hdr_zones(pixels, gs["hdr_zones"])
        if gs["schema"] in (SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_secondaries(pixels, gs["secondaries"], size)
        if gs["schema"] in (SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14, SCHEMA_V15, SCHEMA_V16):
            _apply_lut_v2(pixels, gs["lut"], lut)
            _apply_lut_v2(pixels, gs["style_lut"], style_lut)
        else:
            _apply_lut_v1(pixels, gs["lut"], lut)
            if gs["schema"] == SCHEMA_V7:
                _apply_lut_v1(pixels, gs["style_lut"], style_lut)
    else:
        _apply_cdl(pixels, gs["cdl"])
        _apply_lut_v0(pixels, gs["lut"])
    _apply_output(pixels, gs["output"])
    return pixels


__all__ = ["apply_grade_state"]
