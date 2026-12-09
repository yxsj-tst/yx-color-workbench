"""Local scopes: waveform, vectorscope and luma histogram renderers."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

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


def waveform_ire_range(rgb: np.ndarray) -> dict:
    """8-bit limited-range IRE for the darkest/brightest luma in the frame."""
    values = np.asarray(rgb, dtype=np.float64)
    luma = np.clip(values @ _LUMA, 0.0, 1.0)
    codes = np.clip(luma * 255.0, 0.0, 255.0)
    ire = (codes - 16.0) / 219.0 * 100.0
    return {"white_ire": float(ire.max()), "black_ire": float(ire.min())}


def _paint_waveform_grid(image, *, labels: bool, stats: dict | None = None) -> None:
    painter = QPainter(image)
    height = image.height()
    width = image.width()
    painter.setPen(QPen(QColor(255, 255, 255, 55), 1))
    for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = int(round(fraction * (height - 1)))
        painter.drawLine(0, y, width - 1, y)
    if labels:
        painter.setFont(QFont("Microsoft YaHei", 9))
        painter.setPen(QColor(220, 225, 230, 200))
        ticks = ((0.0, "100", "235"), (0.25, "75", "180"), (0.5, "50", "126"), (0.75, "25", "71"), (1.0, "0", "16"))
        for fraction, ire_label, code_label in ticks:
            y = int(round(fraction * (height - 1)))
            painter.drawText(4, min(height - 2, y + 10), ire_label)
            painter.setPen(QColor(160, 168, 178, 170))
            painter.drawText(width - 30, min(height - 2, y + 10), code_label)
            painter.setPen(QColor(220, 225, 230, 200))
        painter.setFont(QFont("Microsoft YaHei", 7))
        painter.setPen(QColor(180, 186, 194, 130))
        painter.drawText(width - 42, 11, "8bit")
        if stats is not None:
            white = f"超白 {stats['white_ire']:.0f} IRE : 255"
            black = f"超黑 {stats['black_ire']:.0f} IRE : 0"
            painter.setPen(QColor(230, 210, 160, 200))
            painter.drawText(max(0, width - 118), 22, white)
            painter.setPen(QColor(160, 190, 230, 200))
            painter.drawText(max(0, width - 118), height - 4, black)
    painter.end()


def _paint_false_color_legend(image) -> None:
    height = image.height()
    width = image.width()
    if height < 60 or width < 80:
        return
    legend_height = min(22, max(16, height // 7))
    top = height - legend_height
    colours = [colour for _threshold, colour in _FALSE_COLOR_BANDS] + [(1.0, 1.0, 1.0)]
    labels = ["<2", "2-8", "8-20", "20-35", "35-55", "55-80", "80-95", "95+"]
    painter = QPainter(image)
    painter.fillRect(0, top, width, legend_height, QColor(18, 20, 24, 225))
    cell = width / len(colours)
    painter.setFont(QFont("Microsoft YaHei", 7))
    for index, colour in enumerate(colours):
        x = int(index * cell)
        swatch = QColor(
            int(colour[0] * 255), int(colour[1] * 255), int(colour[2] * 255)
        )
        painter.fillRect(x + 2, top + 3, max(4, int(cell) - 8), legend_height - 13, swatch)
        painter.setPen(QColor(230, 232, 236))
        painter.drawText(
            x + 2, top + legend_height - 3, max(4, int(cell) - 4), 10, Qt.AlignmentFlag.AlignLeft, labels[index]
        )
    painter.end()


def _paint_vectorscope_graticule(image) -> None:
    size = image.width()
    center = size / 2.0
    painter = QPainter(image)
    painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
    painter.drawLine(QPointF(center, 0.0), QPointF(center, float(size)))
    painter.drawLine(QPointF(0.0, center), QPointF(float(size), center))
    angle = math.radians(123.0)
    length = size * 0.42
    painter.setPen(QPen(QColor(255, 200, 120, 170), 1, Qt.PenStyle.DashLine))
    painter.drawLine(
        QPointF(center, center),
        QPointF(center + length * math.cos(angle), center - length * math.sin(angle)),
    )
    painter.end()


def waveform_image(rgb: np.ndarray, width: int = 256, height: int = 128):
    grid = waveform_rgb(rgb, width=width, height=height)
    image = array_to_qimage(
        np.repeat(np.flipud(grid)[:, :, None], 3, axis=2) * np.array([0.35, 0.95, 0.55])
    )
    _paint_waveform_grid(image, labels=True, stats=waveform_ire_range(rgb))
    return image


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
    image = array_to_qimage(
        np.repeat(grid[:, :, None], 3, axis=2) * np.array([0.95, 0.75, 0.35])
    )
    _paint_vectorscope_graticule(image)
    return image


def _channel_waveform(channel: np.ndarray, width: int, height: int) -> np.ndarray:
    rows, columns = channel.shape
    grid = np.zeros((height, width), dtype=np.float64)
    column_index = np.minimum((np.arange(columns) * width // columns), width - 1)
    column_index = np.broadcast_to(column_index, channel.shape)
    row_index = np.minimum((np.clip(channel, 0.0, 1.0) * (height - 1)).astype(np.int64), height - 1)
    np.add.at(grid, (row_index, column_index), 1.0)
    peak = grid.max()
    if peak > 0:
        grid = np.log1p(grid) / np.log1p(peak)
    return grid


def parade_rgb(rgb: np.ndarray, width: int = 160, height: int = 128) -> np.ndarray:
    """Separate R/G/B waveforms laid out side by side."""
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    return np.stack(
        [
            _channel_waveform(values[..., 0], width, height),
            _channel_waveform(values[..., 1], width, height),
            _channel_waveform(values[..., 2], width, height),
        ],
        axis=1,
    )


def parade_image(rgb: np.ndarray, width: int = 160, height: int = 128):
    grid = parade_rgb(rgb, width=width, height=height)
    panel = np.zeros((height, width * 3, 3), dtype=np.float64)
    tints = (
        np.array([1.0, 0.25, 0.25]),
        np.array([0.3, 1.0, 0.35]),
        np.array([0.35, 0.55, 1.0]),
    )
    for channel, tint in enumerate(tints):
        column = np.flipud(grid[:, channel, :])
        panel[:, channel * width : (channel + 1) * width, :] = column[:, :, None] * tint
    image = array_to_qimage(panel)
    _paint_waveform_grid(image, labels=False)
    painter = QPainter(image)
    painter.setPen(QPen(QColor(255, 255, 255, 45), 1))
    for panel_index in (1, 2):
        x = panel_index * width
        painter.drawLine(x, 0, x, height - 1)
    painter.end()
    return image


_FALSE_COLOR_BANDS = (
    (0.02, (0.25, 0.0, 0.35)),
    (0.08, (0.0, 0.2, 0.85)),
    (0.20, (0.0, 0.8, 0.8)),
    (0.35, (0.0, 0.7, 0.1)),
    (0.55, (0.9, 0.9, 0.0)),
    (0.80, (1.0, 0.45, 0.0)),
    (0.95, (0.9, 0.0, 0.0)),
)


def false_color_image(rgb: np.ndarray):
    """Approximate false colour: purple shadows, green/yellow mid, red/white highlights."""
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    luma = np.clip(values @ _LUMA, 0.0, 1.0)
    output = np.ones((*luma.shape, 3), dtype=np.float64)
    assigned = np.zeros(luma.shape, dtype=bool)
    for threshold, colour in _FALSE_COLOR_BANDS:
        band = (~assigned) & (luma < threshold)
        output[band] = colour
        assigned = assigned | band
    image = array_to_qimage(output)
    _paint_false_color_legend(image)
    return image


__all__ = [
    "false_color_image",
    "parade_image",
    "parade_rgb",
    "vectorscope_image",
    "vectorscope_rgb",
    "waveform_image",
    "waveform_ire_range",
    "waveform_rgb",
]
