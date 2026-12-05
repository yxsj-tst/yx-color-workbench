"""可拖拽的主/RGB 曲线编辑器。只产生控制点，数学在 S2/Numpy 路径。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from yx_cwb_s2.curve import curve_value

CHANNELS = (("master", "主"), ("r", "R"), ("g", "G"), ("b", "B"))
MARGIN = 14
MAX_POINTS = 17
CHANNEL_COLORS = {
    "master": QColor("#e8eaed"),
    "r": QColor("#ff6b6b"),
    "g": QColor("#69db7c"),
    "b": QColor("#74a8ff"),
}


def clamp_points(points: list[list[float]]) -> list[list[float]]:
    """Sort, clamp to 0..1 and keep the endpoints at x=0 and x=1."""
    cleaned = [[min(1.0, max(0.0, float(x))), min(1.0, max(0.0, float(y)))] for x, y in points]
    cleaned.sort(key=lambda point: point[0])
    deduped: list[list[float]] = []
    for point in cleaned:
        if deduped and abs(point[0] - deduped[-1][0]) < 1e-6:
            continue
        deduped.append(point)
    if len(deduped) < 2:
        return [[0.0, 0.0], [1.0, 1.0]]
    deduped[0][0] = 0.0
    deduped[-1][0] = 1.0
    return deduped[:MAX_POINTS]


class CurveEditor(QWidget):
    points_changed = Signal(object)

    def __init__(self, channel: str = "master", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("curveEditor")
        self.setMinimumSize(220, 220)
        self._channel = channel
        self._points = [[0.0, 0.0], [1.0, 1.0]]
        self._editable = True
        self._drag_index: int | None = None

    def points(self) -> list[list[float]]:
        return [list(point) for point in self._points]

    def set_points(self, points: list[list[float]], editable: bool = True) -> None:
        self._points = clamp_points(points)
        self._editable = editable
        self.update()

    def set_editable(self, editable: bool) -> None:
        self._editable = editable

    def _to_pixel(self, point: list[float]) -> QPointF:
        width = max(1, self.width() - 2 * MARGIN)
        height = max(1, self.height() - 2 * MARGIN)
        return QPointF(MARGIN + point[0] * width, self.height() - MARGIN - point[1] * height)

    def _from_pixel(self, position: QPointF) -> list[float]:
        width = max(1, self.width() - 2 * MARGIN)
        height = max(1, self.height() - 2 * MARGIN)
        x = (position.x() - MARGIN) / width
        y = (self.height() - MARGIN - position.y()) / height
        return [min(1.0, max(0.0, x)), min(1.0, max(0.0, y))]

    def _nearest(self, position: QPointF, limit: float = 12.0) -> int | None:
        best: int | None = None
        best_distance = limit
        for index, point in enumerate(self._points):
            delta = self._to_pixel(point) - position
            distance = (delta.x() ** 2 + delta.y() ** 2) ** 0.5
            if distance < best_distance:
                best = index
                best_distance = distance
        return best

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#121316"))
        width = max(1, self.width() - 2 * MARGIN)
        height = max(1, self.height() - 2 * MARGIN)
        grid_pen = QPen(QColor("#2a2d33"))
        painter.setPen(grid_pen)
        for step in range(1, 4):
            x = MARGIN + width * step / 4
            y = self.height() - MARGIN - height * step / 4
            painter.drawLine(QPointF(x, MARGIN), QPointF(x, self.height() - MARGIN))
            painter.drawLine(QPointF(MARGIN, y), QPointF(self.width() - MARGIN, y))
        painter.setPen(QPen(QColor("#3a3e46"), 1, Qt.PenStyle.DashLine))
        painter.drawLine(
            QPointF(MARGIN, self.height() - MARGIN),
            QPointF(self.width() - MARGIN, MARGIN),
        )
        color = CHANNEL_COLORS.get(self._channel, QColor("#e8eaed"))
        painter.setPen(QPen(color, 2))
        previous = self._to_pixel([0.0, curve_value(self._points, 0.0)])
        for step in range(1, 65):
            x = step / 64.0
            current = self._to_pixel([x, curve_value(self._points, x)])
            painter.drawLine(previous, current)
            previous = current
        painter.setBrush(color)
        for point in self._points:
            painter.drawEllipse(self._to_pixel(point), 4.5, 4.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#c9cdd3")))
        painter.drawRect(MARGIN, MARGIN, width, height)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if not self._editable:
            return
        if event.button() == Qt.MouseButton.RightButton:
            index = self._nearest(event.position())
            if index not in (None, 0, len(self._points) - 1):
                del self._points[index]
                self.update()
                self.points_changed.emit(self.points())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        index = self._nearest(event.position())
        if index is None:
            return
        self._drag_index = index
        self._apply_drag(event.position())

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt override
        if not self._editable or event.button() != Qt.MouseButton.LeftButton:
            return
        if self._nearest(event.position()) is not None:
            return
        if len(self._points) >= MAX_POINTS:
            return
        point = self._from_pixel(event.position())
        if point[0] <= 0.0 or point[0] >= 1.0:
            return
        self._points.append(point)
        self._points = clamp_points(self._points)
        self.update()
        self.points_changed.emit(self.points())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        if not self._editable or self._drag_index is None:
            return
        self._apply_drag(event.position())

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._drag_index = None

    def _apply_drag(self, position: QPointF) -> None:
        index = self._drag_index
        if index is None or not (0 <= index < len(self._points)):
            return
        point = self._from_pixel(position)
        if index == 0:
            point[0] = 0.0
        elif index == len(self._points) - 1:
            point[0] = 1.0
        else:
            low = self._points[index - 1][0] + 1e-4
            high = self._points[index + 1][0] - 1e-4
            point[0] = min(high, max(low, point[0]))
        self._points[index] = point
        self.update()
        self.points_changed.emit(self.points())


class CurvePanel(QWidget):
    curve_changed = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.editors: dict[str, CurveEditor] = {}
        for channel, label in CHANNELS:
            editor = CurveEditor(channel)
            editor.points_changed.connect(
                lambda points, key=channel: self.curve_changed.emit(key, points)
            )
            self.tabs.addTab(editor, label)
            self.editors[channel] = editor
        layout.addWidget(self.tabs)

    def set_curves(self, curves: dict, editable: bool = True) -> None:
        for channel, editor in self.editors.items():
            if channel in curves:
                editor.set_points(curves[channel], editable)
            editor.set_editable(editable)

    def set_editable(self, editable: bool) -> None:
        for editor in self.editors.values():
            editor.set_editable(editable)


__all__ = ["CurveEditor", "CurvePanel", "clamp_points"]
