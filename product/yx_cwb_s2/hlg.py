"""HLG (BT.2100) to SDR BT.709 using the project's approved Method B baseline.

Constants mirror ``tests/reference/method-b-anchor-profile-v0.1.json`` (the
profile accepted for the prototype): 291 cd/m2 HLG display peak, gamma 1.03,
two-segment Hermite anchor tone curve to 100 cd/m2 SDR, BT.1886 2.4 encoding
and a neutral-axis BT.709 gamut map.  The maths is the public HLG inverse OETF
and BT.2446 Method B structure; it is cross-checked against the repository
reference pipeline in tests.
"""

from __future__ import annotations

import math

# BT.2100 HLG inverse OETF constants.
HLG_A = 0.17883277
HLG_B = 1.0 - 4.0 * HLG_A
HLG_C = 0.5 - HLG_A * math.log(4.0 * HLG_A)

# Method B anchor profile v0.1.
HLG_PEAK_CD_M2 = 291.0
HLG_GAMMA = 1.03
SDR_PEAK_CD_M2 = 100.0
TONEMAP_KNEE_X = 55.0
TONEMAP_KNEE_Y = 55.0
TONEMAP_REFERENCE_X = 74.09229312124313
TONEMAP_REFERENCE_Y = 69.62998201252866
TONEMAP_PEAK_X = 291.00000807316985
TONEMAP_PEAK_Y = 100.0
TONEMAP_SLOPE_KNEE = 1.0
TONEMAP_SLOPE_REFERENCE = 0.23676547429416755
TONEMAP_SLOPE_PEAK = 0.0
GAMUT_EPSILON = 1e-12

BT2020_LUMA = (0.2627, 0.6780, 0.0593)
LUMA709 = (0.2126, 0.7152, 0.0722)
RGB2020_TO_XYZ = (
    (0.6369580483012914, 0.14461690358620838, 0.1688809751641721),
    (0.2627002120112671, 0.6779980715188708, 0.0593017164698620),
    (0.0, 0.028072693049087428, 1.060985057710791),
)
XYZ_TO_RGB709 = (
    (3.2409699419045226, -1.537383177570094, -0.4986107602930034),
    (-0.9692436362808796, 1.8759675015077202, 0.04155505740717559),
    (0.05563007969699366, -0.20397695888897652, 1.0569715142428786),
)


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))


def _matrix_vector(matrix, vector):
    return [sum(row[index] * vector[index] for index in range(3)) for row in matrix]


def hlg_inverse_oetf(value: float) -> float:
    """HLG signal 0..1 to scene linear (BT.2100 inverse OETF)."""
    value = _clamp01(value)
    if value <= 0.5:
        return value * value / 3.0
    return (math.exp((value - HLG_C) / HLG_A) + HLG_B) / 12.0


def hlg_display_eotf(rgb: list[float]) -> list[float]:
    """HLG display light in cd/m2 after the OOTF (BT.2100 system gamma)."""
    scene = [hlg_inverse_oetf(value) for value in rgb]
    luminance = sum(weight * value for weight, value in zip(BT2020_LUMA, scene))
    if luminance <= 0.0:
        return [0.0, 0.0, 0.0]
    gain = HLG_PEAK_CD_M2 * math.pow(luminance, HLG_GAMMA - 1.0)
    return [gain * value for value in scene]


def _hermite(value: float, x0: float, x1: float, y0: float, y1: float, m0: float, m1: float) -> float:
    width = x1 - x0
    t = (value - x0) / width
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * y0
        + (t3 - 2.0 * t2 + t) * width * m0
        + (-2.0 * t3 + 3.0 * t2) * y1
        + (t3 - t2) * width * m1
    )


def tone_map(value: float) -> float:
    """Method B anchor tone curve from HLG display luma to SDR luma (cd/m2)."""
    if value <= TONEMAP_KNEE_X:
        return max(0.0, value)
    if value <= TONEMAP_REFERENCE_X:
        return _hermite(
            value,
            TONEMAP_KNEE_X,
            TONEMAP_REFERENCE_X,
            TONEMAP_KNEE_Y,
            TONEMAP_REFERENCE_Y,
            TONEMAP_SLOPE_KNEE,
            TONEMAP_SLOPE_REFERENCE,
        )
    if value <= TONEMAP_PEAK_X:
        return _hermite(
            value,
            TONEMAP_REFERENCE_X,
            TONEMAP_PEAK_X,
            TONEMAP_REFERENCE_Y,
            TONEMAP_PEAK_Y,
            TONEMAP_SLOPE_REFERENCE,
            TONEMAP_SLOPE_PEAK,
        )
    return TONEMAP_PEAK_Y


def _snap(value: float) -> float:
    if abs(value) <= GAMUT_EPSILON:
        return 0.0
    if abs(value - 1.0) <= GAMUT_EPSILON:
        return 1.0
    return value


def neutral_axis_gamut_map(rgb: list[float]) -> list[float]:
    """Desaturate toward the neutral axis until the colour fits BT.709."""
    rgb = [_snap(value) for value in rgb]
    if all(0.0 <= value <= 1.0 for value in rgb):
        return rgb
    neutral = sum(weight * value for weight, value in zip(LUMA709, rgb))
    if not 0.0 <= neutral <= 1.0:
        raise ValueError("tone_mapped_luminance_outside_target_volume")
    scale = 1.0
    for value in rgb:
        delta = value - neutral
        if delta > 0.0:
            scale = min(scale, (1.0 - neutral) / delta)
        elif delta < 0.0:
            scale = min(scale, -neutral / delta)
    return [_snap(neutral + scale * (value - neutral)) for value in rgb]


def hlg_to_sdr_signal(rgb: list[float]) -> list[float]:
    """HLG BT.2020 code values to display-referred BT.709 SDR signal 0..1."""
    display = hlg_display_eotf(rgb)
    xyz = _matrix_vector(RGB2020_TO_XYZ, display)
    input_y = xyz[1]
    output_y = tone_map(input_y)
    mapped_xyz = [0.0, 0.0, 0.0] if input_y == 0.0 else [value * output_y / input_y for value in xyz]
    raw_709 = [value / SDR_PEAK_CD_M2 for value in _matrix_vector(XYZ_TO_RGB709, mapped_xyz)]
    mapped_709 = neutral_axis_gamut_map(raw_709)
    return [math.pow(max(0.0, value), 1.0 / 2.4) for value in mapped_709]


__all__ = [
    "hlg_display_eotf",
    "hlg_inverse_oetf",
    "hlg_to_sdr_signal",
    "neutral_axis_gamut_map",
    "tone_map",
]
