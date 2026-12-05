"""8-bit studio/legal limited-range RGB pack after full-range inverse-BT.1886 signal."""

from __future__ import annotations

CODE_BLACK = 16
CODE_WHITE = 235
SIGNAL_SCALE = 219.0


def pack_limited_rgb(signal: list[float]) -> tuple[list[int], bool]:
    """Pack normalized display signal E' in [0,1] to 8-bit limited RGB codes.

    Out-of-gamut or non-finite inputs are clipped to [16,235] with clipped_flag=True.
  """
    clipped = False
    codes: list[int] = []
    for value in signal:
        if not isinstance(value, (int, float)) or not (value == value):  # NaN
            clipped = True
            codes.append(CODE_BLACK)
            continue
        if value < 0.0 or value > 1.0:
            clipped = True
        raw = round(CODE_BLACK + float(value) * SIGNAL_SCALE)
        if raw < CODE_BLACK:
            clipped = True
            raw = CODE_BLACK
        elif raw > CODE_WHITE:
            clipped = True
            raw = CODE_WHITE
        codes.append(int(raw))
    return codes, clipped


def unpack_limited_rgb(codes: list[int]) -> list[float]:
    """Inverse pack: codes in [16,235] to normalized full-range signal."""
    return [(int(code) - CODE_BLACK) / SIGNAL_SCALE for code in codes]


def round_trip_code_error(signal: list[float]) -> int:
    """Max per-channel code error after pack → unpack → pack."""
    first, _ = pack_limited_rgb(signal)
    restored = unpack_limited_rgb(first)
    second, _ = pack_limited_rgb(restored)
    return max(abs(a - b) for a, b in zip(first, second))