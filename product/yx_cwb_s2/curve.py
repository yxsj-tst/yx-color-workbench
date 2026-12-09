"""Monotone cubic (Fritsch-Carlson) interpolation shared by curves and preview.

Curves keep their control points exact, never overshoot between neighbouring
points and stay monotone where the points are monotone.  Pure Python so the S2
reference chain and the editor can use it without NumPy.
"""

from __future__ import annotations

from bisect import bisect_right
from typing import Sequence


def _clamp01(value: float) -> float:
    return min(1.0, max(0.0, value))


def curve_tangents(points: Sequence[Sequence[float]]) -> list[float]:
    """Fritsch-Carlson tangents for sorted control points."""
    count = len(points)
    if count < 2:
        return [0.0] * count
    xs = [float(point[0]) for point in points]
    ys = [float(point[1]) for point in points]
    secants = [
        (ys[index + 1] - ys[index]) / (xs[index + 1] - xs[index])
        for index in range(count - 1)
    ]
    tangents = [0.0] * count
    tangents[0] = secants[0]
    tangents[-1] = secants[-1]
    for index in range(1, count - 1):
        if secants[index - 1] * secants[index] <= 0.0:
            tangents[index] = 0.0
        else:
            tangents[index] = (secants[index - 1] + secants[index]) / 2.0
    for index in range(count - 1):
        secant = secants[index]
        if secant == 0.0:
            tangents[index] = 0.0
            tangents[index + 1] = 0.0
            continue
        alpha = tangents[index] / secant
        beta = tangents[index + 1] / secant
        magnitude = alpha * alpha + beta * beta
        if magnitude > 9.0:
            scale = 3.0 / (magnitude**0.5)
            tangents[index] = scale * alpha * secant
            tangents[index + 1] = scale * beta * secant
    return tangents


def curve_value(points: Sequence[Sequence[float]], value: float) -> float:
    """Evaluate one curve at x in 0..1 with monotone cubic interpolation."""
    xs = [float(point[0]) for point in points]
    ys = [float(point[1]) for point in points]
    x = min(xs[-1], max(xs[0], _clamp01(value)))
    tangents = curve_tangents(points)
    index = bisect_right(xs, x) - 1
    index = min(len(xs) - 2, max(0, index))
    x0, x1 = xs[index], xs[index + 1]
    y0, y1 = ys[index], ys[index + 1]
    width = x1 - x0
    if width <= 0.0:
        return y1
    t = (x - x0) / width
    t2 = t * t
    t3 = t2 * t
    return (
        (2.0 * t3 - 3.0 * t2 + 1.0) * y0
        + (t3 - 2.0 * t2 + t) * width * tangents[index]
        + (-2.0 * t3 + 3.0 * t2) * y1
        + (t3 - t2) * width * tangents[index + 1]
    )


__all__ = ["curve_tangents", "curve_value"]
