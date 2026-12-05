"""Integer RGB code range expand to normalized float (synthetic CPU input reference)."""

from __future__ import annotations

from typing import Any

POLICY_ID = "range-expand/v0.1"

_SUPPORTED_BIT_DEPTHS = (8, 10)

_RANGE_ALIASES: dict[str, str] = {
    "full": "full",
    "narrow": "narrow",
    "partial": "narrow",
    "legal": "narrow",
}


def normalize_range_name(range_mode: str) -> str:
    key = range_mode.strip().lower()
    if key not in _RANGE_ALIASES:
        raise ValueError("unknown_range")
    return _RANGE_ALIASES[key]


def max_code_for_bit_depth(bit_depth: int) -> int:
    if bit_depth not in _SUPPORTED_BIT_DEPTHS:
        raise ValueError("unsupported_bit_depth")
    return (1 << bit_depth) - 1


def validate_rgb_code(code: object, max_code: int) -> None:
    if isinstance(code, bool) or not isinstance(code, int):
        raise ValueError("invalid_code_value")
    if code < 0 or code > max_code:
        raise ValueError("invalid_code_value")


def validate_rgb_codes(rgb_codes: list[object], bit_depth: int) -> None:
    max_code = max_code_for_bit_depth(bit_depth)
    for code in rgb_codes:
        validate_rgb_code(code, max_code)


def narrow_scale_and_limits(bit_depth: int) -> tuple[int, int, int]:
    """Return (scale, nominal_black, nominal_white) for studio/legal narrow RGB."""
    max_code_for_bit_depth(bit_depth)
    scale = 1 << (bit_depth - 8)
    black = 16 * scale
    white = 235 * scale
    return scale, black, white


def expand_single_code(
    code: int,
    bit_depth: int,
    range_mode: str,
) -> tuple[float, bool, bool]:
    validate_rgb_code(code, max_code_for_bit_depth(bit_depth))
    canonical = normalize_range_name(range_mode)
    if canonical == "full":
        denom = float((1 << bit_depth) - 1)
        return float(code) / denom, False, False

    scale, black, white = narrow_scale_and_limits(bit_depth)
    normalized = (code - black) / float(219 * scale)
    below = code < black
    above = code > white
    return normalized, below, above


def expand_rgb_codes(
    rgb_codes: list[int],
    bit_depth: int,
    range_mode: str,
) -> list[float]:
    return [
        expand_single_code(code, bit_depth, range_mode)[0]
        for code in rgb_codes
    ]


def expand_range_v01(
    rgb_codes: list[int],
    bit_depth: int,
    range_mode: str,
) -> dict[str, Any]:
    validate_rgb_codes(rgb_codes, bit_depth)
    canonical = normalize_range_name(range_mode)
    normalized: list[float] = []
    below_flags: list[bool] = []
    above_flags: list[bool] = []
    for code in rgb_codes:
        value, below, above = expand_single_code(code, bit_depth, canonical)
        normalized.append(value)
        below_flags.append(below)
        above_flags.append(above)
    return {
        "policy": POLICY_ID,
        "bit_depth": bit_depth,
        "range": canonical,
        "rgb_codes": list(rgb_codes),
        "normalized_rgb": normalized,
        "below_nominal_black": below_flags,
        "above_nominal_white": above_flags,
    }