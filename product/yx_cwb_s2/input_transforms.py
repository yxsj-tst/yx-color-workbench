"""Input transforms: S-Log3 / S-Gamut3.Cine to display Rec.709.

Only publicly documented math is implemented:

- Sony S-Log3 curve constants (see ``tools/slog3_normalize.py`` for the same
  published values and vectors).
- BT.709 OETF (ITU-R BT.709-6).
- RGB-to-XYZ matrices built from published primaries and D65 white; the
  S-Gamut3.Cine primaries are the public Sony values also listed in
  ``tests/reference/working-domain-vectors.json``.

S-Cinetone has no verified inverse and is treated as a camera-rendered look
(technical bypass), never as scene-linear decoding.  HLG is not implemented
until its reference brightness and tone-mapping profile are fixed.
"""

from __future__ import annotations

import math

# Sony S-Log3 published constants (normalized full-range code 0..1).
CUT_LINEAR_REFLECTION = 0.01125
CUT_NORMALIZED_CODE = 171.2102946929 / 1023.0
LOG_OFFSET = 0.01
LOG_DENOM = 0.18 + LOG_OFFSET
LOG_SLOPE = 261.5
LOG_CODE_OFFSET = 420.0
LINEAR_CODE_OFFSET = 95.0
CODE_SCALE = 1023.0
LINEAR_18 = 0.18

# Sony S-Log2 published constants (Sony S-Log2 Technical Paper V1.0).
SLOG2_LOG_SLOPE = 0.432699
SLOG2_LOG_NUM = 155.0
SLOG2_LOG_DEN = 219.0
SLOG2_LOG_OFFSET = 0.037584
SLOG2_LOG_IRE_OFFSET = 0.616596
SLOG2_LOG_IRE_ADD = 0.03
SLOG2_LINEAR_SLOPE = 3.53881278538813
SLOG2_LINEAR_IRE_OFFSET = 0.030001222851889303
SLOG2_REFLECTION_SCALE = 0.9
SLOG2_BLACK_CV = 64.0
SLOG2_WHITE_CV = 876.0

# Normalized 10-bit video range (64..940); close to 8-bit 16..235.
LIMITED_BLACK_10BIT = 64.0 / 1023.0
LIMITED_WHITE_10BIT = 940.0 / 1023.0


# Public primaries (xy) and D65 white.
BT709_PRIMARIES = ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060))
S_GAMUT3_CINE_PRIMARIES = ((0.766, 0.275), (0.225, 0.800), (0.089, -0.087))
# Sony S-Gamut (the pairing used by S-Log2 Picture Profiles).
S_GAMUT_PRIMARIES = ((0.730, 0.280), (0.140, 0.855), (0.100, -0.050))
D65_WHITE = (0.3127, 0.3290)


def _invert3(matrix: list[list[float]]) -> list[list[float]]:
    a, b, c = matrix[0]
    d, e, f = matrix[1]
    g, h, i = matrix[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-15:
        raise ValueError("singular matrix")
    return [
        [(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
        [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
        [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det],
    ]


def _mul3(left: list[list[float]], right: list[list[float]]) -> list[list[float]]:
    return [
        [
            sum(left[row][k] * right[k][col] for k in range(3))
            for col in range(3)
        ]
        for row in range(3)
    ]


def _apply3(matrix: list[list[float]], rgb: list[float]) -> list[float]:
    return [
        sum(matrix[row][col] * rgb[col] for col in range(3))
        for row in range(3)
    ]


def rgb_to_xyz_matrix(
    primaries: tuple[tuple[float, float], ...], white: tuple[float, float]
) -> list[list[float]]:
    """Standard RGB->XYZ matrix from chromaticities (D65, no adaptation)."""
    columns = []
    for x, y in primaries:
        if abs(y) < 1e-12:
            raise ValueError("invalid primary")
        columns.append((x / y, 1.0, (1.0 - x - y) / y))
    matrix = [[columns[col][row] for col in range(3)] for row in range(3)]
    white_xyz = [white[0] / white[1], 1.0, (1.0 - white[0] - white[1]) / white[1]]
    scale = _apply3(_invert3(matrix), white_xyz)
    for row in range(3):
        for col in range(3):
            matrix[row][col] *= scale[col]
    return matrix


BT709_TO_XYZ = rgb_to_xyz_matrix(BT709_PRIMARIES, D65_WHITE)
S_GAMUT3_CINE_TO_XYZ = rgb_to_xyz_matrix(S_GAMUT3_CINE_PRIMARIES, D65_WHITE)
S_GAMUT_TO_XYZ = rgb_to_xyz_matrix(S_GAMUT_PRIMARIES, D65_WHITE)
S_GAMUT3_CINE_TO_BT709 = _mul3(_invert3(BT709_TO_XYZ), S_GAMUT3_CINE_TO_XYZ)
S_GAMUT_TO_BT709 = _mul3(_invert3(BT709_TO_XYZ), S_GAMUT_TO_XYZ)


def slog3_to_scene_linear(code: float) -> float:
    """Decode one normalized full-range S-Log3 code to scene-linear reflection."""
    value = min(1.0, max(0.0, float(code)))
    if value >= CUT_NORMALIZED_CODE:
        exponent = (value * CODE_SCALE - LOG_CODE_OFFSET) / LOG_SLOPE
        return (10.0**exponent) * LOG_DENOM - LOG_OFFSET
    return (value * CODE_SCALE - LINEAR_CODE_OFFSET) * CUT_LINEAR_REFLECTION / (
        171.2102946929 - LINEAR_CODE_OFFSET
    )


def scene_linear_to_bt709(value: float) -> float:
    """BT.709-6 OETF for one linear channel."""
    if value <= 0.0:
        return 0.0
    if value < 0.018:
        return 4.5 * value
    return 1.099 * (value**0.45) - 0.099


def slog3_to_rec709_display(rgb: list[float]) -> list[float]:
    """S-Log3 code values (S-Gamut3.Cine) to display-referred Rec.709 0..1."""
    scene = [slog3_to_scene_linear(value) for value in rgb]
    linear709 = _apply3(S_GAMUT3_CINE_TO_BT709, scene)
    return [min(1.0, max(0.0, scene_linear_to_bt709(value))) for value in linear709]


def slog2_to_scene_linear(code: float) -> float:
    """Decode one normalized full-range S-Log2 code (0..1, 10-bit/1023)."""
    value = min(1.0, max(0.0, float(code)))
    ire = (value * 1023.0 - SLOG2_BLACK_CV) / SLOG2_WHITE_CV
    if ire >= SLOG2_LINEAR_IRE_OFFSET:
        scene_ire = (
            SLOG2_LOG_DEN
            * (
                10.0 ** ((ire - SLOG2_LOG_IRE_OFFSET - SLOG2_LOG_IRE_ADD) / SLOG2_LOG_SLOPE)
                - SLOG2_LOG_OFFSET
            )
            / SLOG2_LOG_NUM
        )
    else:
        scene_ire = (ire - SLOG2_LINEAR_IRE_OFFSET) / SLOG2_LINEAR_SLOPE
    return scene_ire * SLOG2_REFLECTION_SCALE


def slog2_to_rec709_display(rgb: list[float]) -> list[float]:
    """S-Log2 code values (S-Gamut) to display-referred Rec.709 0..1."""
    scene = [slog2_to_scene_linear(value) for value in rgb]
    linear709 = _apply3(S_GAMUT_TO_BT709, scene)
    return [min(1.0, max(0.0, scene_linear_to_bt709(value))) for value in linear709]


def expand_limited_signal(rgb: list[float]) -> list[float]:
    """Expand normalized 10-bit video-range code values to full range 0..1."""
    span = LIMITED_WHITE_10BIT - LIMITED_BLACK_10BIT
    return [min(1.0, max(0.0, (value - LIMITED_BLACK_10BIT) / span)) for value in rgb]


def neutralize_signal(rgb: list[float]) -> list[float]:
    """S-Cinetone look bypass: keep the camera-rendered signal untouched."""
    return [min(1.0, max(0.0, float(value))) for value in rgb]


def slog3_18_percent_code() -> float:
    return (LOG_CODE_OFFSET + math.log10((LINEAR_18 + LOG_OFFSET) / LOG_DENOM) * LOG_SLOPE) / CODE_SCALE


__all__ = [
    "BT709_TO_XYZ",
    "S_GAMUT3_CINE_TO_BT709",
    "scene_linear_to_bt709",
    "slog3_18_percent_code",
    "slog3_to_rec709_display",
    "slog3_to_scene_linear",
    "expand_limited_signal",
    "neutralize_signal",
    "rgb_to_xyz_matrix",
]
