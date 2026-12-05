"""8-bit BT.709 studio/legal limited-range Y′CbCr pack after inverse-BT.1886 R′G′B′."""

from __future__ import annotations

# BT.709 luma coefficients (ITU-R BT.709-6); shared with Method B LUMA709.
KR = 0.2126
KG = 0.7152
KB = 0.0722

Y_SCALE = 219.0
C_SCALE = 224.0

CODE_Y_BLACK = 16
CODE_Y_WHITE = 235
CODE_C_MIN = 16
CODE_C_MAX = 240
CODE_C_MID = 128

CHROMA_B_DENOM = 2.0 * (1.0 - KB)  # 1.8556
CHROMA_R_DENOM = 2.0 * (1.0 - KR)  # 1.5748


def rgb_to_ycbcr_float(signal: list[float]) -> tuple[float, float, float]:
    """BT.709 R′G′B′ (full-range normalized E′) to nominal Y′, Cb, Cr offsets in [~0,1] and ~±0.5."""
    r, g, b = (float(signal[0]), float(signal[1]), float(signal[2]))
    y = KR * r + KG * g + KB * b
    cb = (b - y) / CHROMA_B_DENOM + 0.5
    cr = (r - y) / CHROMA_R_DENOM + 0.5
    return y, cb, cr


def ycbcr_float_to_rgb(y: float, cb: float, cr: float) -> list[float]:
    """Inverse BT.709 matrix from nominal float Y′, Cb, Cr (offset form)."""
    cb_off = cb - 0.5
    cr_off = cr - 0.5
    r = y + CHROMA_R_DENOM * cr_off
    b = y + CHROMA_B_DENOM * cb_off
    g = y - (KR / KG) * CHROMA_R_DENOM * cr_off - (KB / KG) * CHROMA_B_DENOM * cb_off
    return [r, g, b]


def _quantize_luma(y: float) -> tuple[int, bool]:
    clipped = False
    if not isinstance(y, (int, float)) or not (y == y):
        return CODE_Y_BLACK, True
    raw = round(CODE_Y_BLACK + float(y) * Y_SCALE)
    if raw < CODE_Y_BLACK:
        clipped = True
        raw = CODE_Y_BLACK
    elif raw > CODE_Y_WHITE:
        clipped = True
        raw = CODE_Y_WHITE
    return int(raw), clipped


def _quantize_chroma(c: float) -> tuple[int, bool]:
    clipped = False
    if not isinstance(c, (int, float)) or not (c == c):
        return CODE_C_MID, True
    raw = round(CODE_C_MID + (float(c) - 0.5) * C_SCALE)
    if raw < CODE_C_MIN:
        clipped = True
        raw = CODE_C_MIN
    elif raw > CODE_C_MAX:
        clipped = True
        raw = CODE_C_MAX
    return int(raw), clipped


def pack_limited_ycbcr(signal: list[float]) -> tuple[list[int], bool]:
    """Pack R′G′B′ E′ in nominally [0,1] to 8-bit limited Y′CbCr [Y,Cb,Cr] codes."""
    clipped = False
    working: list[float] = []
    for value in signal:
        if not isinstance(value, (int, float)) or not (value == value):
            clipped = True
            working.append(0.0)
            continue
        if value < 0.0 or value > 1.0:
            clipped = True
        working.append(float(value))

    y_f, cb_f, cr_f = rgb_to_ycbcr_float(working)
    y_code, y_clip = _quantize_luma(y_f)
    cb_code, cb_clip = _quantize_chroma(cb_f)
    cr_code, cr_clip = _quantize_chroma(cr_f)
    clipped = clipped or y_clip or cb_clip or cr_clip
    return [y_code, cb_code, cr_code], clipped


def unpack_limited_ycbcr(codes: list[int]) -> list[float]:
    """Inverse pack: limited codes to normalized full-range R′G′B′ E′."""
    y = (int(codes[0]) - CODE_Y_BLACK) / Y_SCALE
    cb = (int(codes[1]) - CODE_C_MID) / C_SCALE + 0.5
    cr = (int(codes[2]) - CODE_C_MID) / C_SCALE + 0.5
    return ycbcr_float_to_rgb(y, cb, cr)


def round_trip_max_code_error(signal: list[float]) -> int:
    """Max per-component code error after pack → unpack → pack."""
    first, _ = pack_limited_ycbcr(signal)
    restored = unpack_limited_ycbcr(first)
    second, _ = pack_limited_ycbcr(restored)
    return max(abs(a - b) for a, b in zip(first, second))