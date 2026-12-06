"""三路色轮（Lift / Gamma / Gain）映射到 CDL offset / power / slope。"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QImage,
    QPainter,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

WHEELS = (
    ("offset", "Lift 阴影", 0.0, 0.20),
    ("power", "Gamma 中间", 1.0, 0.40),
    ("slope", "Gain 高光", 1.0, 0.40),
)


def _hue_rgb(x: float, y: float) -> tuple[float, float, float]:
    """Unit-disc position -> mean-zero RGB direction."""
    radius = math.hypot(x, y)
    if radius < 1e-9:
        return 0.0, 0.0, 0.0
    angle = math.degrees(math.atan2(y, x))
    color = QColor.fromHsvF((angle % 360.0) / 360.0, 1.0, 1.0)
    red, green, blue = color.redF(), color.greenF(), color.blueF()
    mean = (red + green + blue) / 3.0
    scale = min(1.0, radius)
    return (red - mean) * scale, (green - mean) * scale, (blue - mean) * scale


class ColorWheel(QWidget):
    position_changed = Signal(float, float)

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(96, 96)
        self.setMaximumSize(140, 140)
        self._title = title
        self._x = 0.0
        self._y = 0.0
        self._disc: QImage | None = None
        self._dragging = False

    def reset(self) -> None:
        self._x = 0.0
        self._y = 0.0
        self.update()

    def position(self) -> tuple[float, float]:
        return self._x, self._y

    def set_position(self, x: float, y: float) -> None:
        radius = math.hypot(x, y)
        if radius > 1.0:
            x, y = x / radius, y / radius
        self._x, self._y = x, y
        self.update()

    def _disc_image(self, size: int) -> QImage:
        if self._disc is not None and self._disc.width() == size:
            return self._disc
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(size / 2.0, size / 2.0)
        radius = size / 2.0 - 2.0
        cone = QConicalGradient(center, 0.0)
        for index in range(13):
            hue = 1.0 - index / 12.0
            cone.setColorAt(index / 12.0, QColor.fromHsvF(hue % 1.0, 1.0, 1.0))
        painter.setBrush(cone)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, radius, radius)
        radial = QRadialGradient(center, radius, center)
        radial.setColorAt(0.0, QColor(255, 255, 255, 255))
        radial.setColorAt(0.55, QColor(255, 255, 255, 70))
        radial.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(radial)
        painter.drawEllipse(center, radius, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QColor("#3a3e46"))
        painter.drawEllipse(center, radius, radius)
        painter.end()
        self._disc = image
        return image

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        size = min(self.width(), self.height())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, size, size)
        painter.drawImage(rect, self._disc_image(max(8, int(size) - 2)))
        center = size / 2.0
        radius = size / 2.0 - 3.0
        x = center + self._x * radius
        y = center + self._y * radius
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QColor("#f5f6f7"))
        painter.drawEllipse(QPointF(x, y), 5.0, 5.0)
        painter.setPen(QColor("#17181b"))
        painter.drawEllipse(QPointF(x, y), 4.0, 4.0)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._update_from_pos(event.position())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self._dragging:
            self._update_from_pos(event.position())

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._dragging = False

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt override
        self.reset()
        self.position_changed.emit(self._x, self._y)

    def _update_from_pos(self, pos: QPointF) -> None:
        size = min(self.width(), self.height())
        radius = size / 2.0 - 3.0
        if radius <= 0:
            return
        x = (pos.x() - size / 2.0) / radius
        y = (pos.y() - size / 2.0) / radius
        length = math.hypot(x, y)
        if length > 1.0:
            x, y = x / length, y / length
        self._x, self._y = x, y
        self.update()
        self.position_changed.emit(self._x, self._y)


class WheelPanel(QWidget):
    """四宫格：阴影/中间/高光色轮 + 全局曝光/白平衡，输出 CDL 向量。"""

    wheels_changed = Signal(str, object)
    global_changed = Signal(float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._syncing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        grid = QGridLayout()
        grid.setSpacing(10)
        self.wheels: dict[str, ColorWheel] = {}
        self.lumas: dict[str, QSlider] = {}
        self._pos_labels: dict[str, QLabel] = {}
        cells = (
            ("offset", "Lift 阴影", 0, 0),
            ("power", "Gamma 中间", 0, 1),
            ("slope", "Gain 高光", 1, 0),
        )
        for key, label, row, column in cells:
            cell = QWidget()
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(6, 6, 6, 6)
            cell_layout.setSpacing(4)
            title = QLabel(label)
            title.setObjectName("wheelTitle")
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            wheel = ColorWheel(key)
            wheel.position_changed.connect(
                lambda _x, _y, k=key: self._emit(k)
            )
            pos_label = QLabel("X +0.000   Y +0.000")
            pos_label.setObjectName("wheelPos")
            pos_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            luma = QSlider(Qt.Orientation.Horizontal)
            luma.setRange(-100, 100)
            luma.setValue(0)
            luma.setToolTip(f"{key} 亮度")
            luma.valueChanged.connect(lambda _v, k=key: self._emit(k))
            cell_layout.addWidget(title)
            cell_layout.addWidget(wheel, 0, Qt.AlignmentFlag.AlignHCenter)
            cell_layout.addWidget(pos_label)
            cell_layout.addWidget(luma)
            grid.addWidget(cell, row, column)
            self.wheels[key] = wheel
            self.lumas[key] = luma
            self._pos_labels[key] = pos_label
        global_cell = QWidget()
        global_layout = QVBoxLayout(global_cell)
        global_layout.setContentsMargins(6, 6, 6, 6)
        global_layout.setSpacing(4)
        global_title = QLabel("全局 曝光 / 白平衡")
        global_title.setObjectName("wheelTitle")
        global_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.global_wheel = ColorWheel("global")
        self.global_wheel.position_changed.connect(self._emit_global)
        global_pos = QLabel("X +0.000   Y +0.000")
        global_pos.setObjectName("wheelPos")
        global_pos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("X 白平衡 · Y 曝光")
        hint.setObjectName("wheelHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        global_layout.addWidget(global_title)
        global_layout.addWidget(self.global_wheel, 0, Qt.AlignmentFlag.AlignHCenter)
        global_layout.addWidget(global_pos)
        global_layout.addWidget(hint)
        grid.addWidget(global_cell, 1, 1)
        self._pos_labels["global"] = global_pos
        layout.addLayout(grid)
        self.readout = QLabel("拖动色轮；双击复位")
        self.readout.setObjectName("wheelReadout")
        layout.addWidget(self.readout)

    def _update_position_label(self, key: str) -> None:
        if key == "global":
            x, y = self.global_wheel.position()
        else:
            x, y = self.wheels[key].position()
        self._pos_labels[key].setText(f"X {x:+.3f}   Y {y:+.3f}")

    def _emit_global(self, *_args) -> None:
        if self._syncing:
            return
        self._update_position_label("global")
        x, y = self.global_wheel.position()
        self.global_changed.emit(x, y)

    def set_global(self, x: float, y: float) -> None:
        self._syncing = True
        try:
            self.global_wheel.set_position(x, y)
            self._update_position_label("global")
        finally:
            self._syncing = False

    def _emit(self, key: str) -> None:
        if self._syncing:
            return
        self._update_position_label(key)
        self.wheels_changed.emit(key, self.values_for(key))
        self.readout.setText(
            " / ".join(
                f"{label}: {value:.3f}"
                for label, value in zip(("Lift", "Gamma", "Gain"), self._all_lumas())
            )
        )

    def _all_lumas(self) -> list[float]:
        return [self.lumas[key].value() / 100.0 for key, _l, _n, _s in WHEELS]

    def values_for(self, key: str) -> tuple[float, float, float]:
        for wheel_key, _label, neutral, scale in WHEELS:
            if wheel_key != key:
                continue
            x, y = self.wheels[key].position()
            dr, dg, db = _hue_rgb(x, y)
            luma = self.lumas[key].value() / 100.0
            values = tuple(neutral + (d + luma) * scale for d in (dr, dg, db))
            return values
        raise KeyError(key)

    def set_value(self, key: str, values: list[float]) -> None:
        for wheel_key, _label, neutral, scale in WHEELS:
            if wheel_key != key:
                continue
            self._syncing = True
            try:
                mean = sum(values) / 3.0
                luma = (mean - neutral) / scale
                luma = max(-1.0, min(1.0, luma))
                deltas = [(value - mean) / scale for value in values]
                red, green, blue = deltas
                x = red - (green + blue) / 2.0
                y = (green - blue) * 0.8660254
                radius = math.hypot(x, y)
                if radius > 1.0:
                    x, y = x / radius, y / radius
                self.wheels[key].set_position(x, y)
                self.lumas[key].setValue(int(round(luma * 100)))
                self._update_position_label(key)
            finally:
                self._syncing = False
            return
        raise KeyError(key)


__all__ = ["ColorWheel", "WheelPanel", "WHEELS"]
