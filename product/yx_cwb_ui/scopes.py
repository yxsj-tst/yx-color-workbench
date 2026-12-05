"""Local scopes: waveform, vectorscope and luma histogram renderers."""

from __future__ import annotations

import numpy as np

from .grade_render import array_to_qimage

_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
_U = np.array([-0.114572, -0.385428, 0.5], dtype=np.float64)
_V = np.array([0.5, -0.454153, -0.045847], dtype=np.float64)


def waveform_rgb(rgb: np.ndarray, width: int = 256, height: int = 128) -> np.ndarray:
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    luma = np.clip(values @ _LUMA, 0.0, 1.0)
    rows, columns = luma.shape
    grid = np.zeros((height, width), dtype=np.float64)
    column_index = np.minimum((np.arange(columns) * width // columns), width - 1)
    column_index = np.broadcast_to(column_index, luma.shape)
    row_index = np.minimum((luma * (height - 1)).astype(np.int64), height - 1)
    np.add.at(grid, (row_index, column_index), 1.0)
    peak = grid.max()
    if peak > 0:
        grid = np.log1p(grid) / np.log1p(peak)
    return grid


def waveform_image(rgb: np.ndarray, width: int = 256, height: int = 128):
    grid = waveform_rgb(rgb, width=width, height=height)
    return array_to_qimage(np.repeat(grid[:, :, None], 3, axis=2) * np.array([0.35, 0.95, 0.55]))


def vectorscope_rgb(rgb: np.ndarray, size: int = 160) -> np.ndarray:
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    u = values @ _U
    v = values @ _V
    grid = np.zeros((size, size), dtype=np.float64)
    x = np.clip(((u + 0.5) * (size - 1)).astype(np.int64), 0, size - 1)
    y = np.clip(((0.5 - v) * (size - 1)).astype(np.int64), 0, size - 1)
    np.add.at(grid, (y, x), 1.0)
    peak = grid.max()
    if peak > 0:
        grid = np.log1p(grid) / np.log1p(peak)
    return grid


def vectorscope_image(rgb: np.ndarray, size: int = 160):
    grid = vectorscope_rgb(rgb, size=size)
    return array_to_qimage(np.repeat(grid[:, :, None], 3, axis=2) * np.array([0.95, 0.75, 0.35]))


__all__ = [
    "vectorscope_image",
    "vectorscope_rgb",
    "waveform_image",
    "waveform_rgb",
]
