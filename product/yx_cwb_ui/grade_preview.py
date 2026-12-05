"""Local still-image grade preview. Renders with S2 grade_state; no OBS/GPU."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .grade_render import preview_scale, render_qimage


class GradeImagePreview(QWidget):
    """Load one image, show raw or graded pixels, export the graded frame."""

    status_changed = Signal(str)

    MAX_PREVIEW_EDGE = 720

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gradeImagePreview")
        self._source: QImage | None = None
        self._state: dict | None = None
        self._mode = "raw"
        self._shown: QImage | None = None
        self._last_render_ms = 0.0

        layout = QHBoxLayout(self)
        self.image_label = QLabel("Load a still image to grade (no OBS, no camera).")
        self.image_label.setObjectName("gradePreviewImage")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(480, 270)
        self.image_label.setScaledContents(False)
        layout.addWidget(self.image_label, 3)

        controls = QVBoxLayout()
        self.mode_combo = QComboBox()
        self.mode_combo.setObjectName("gradePreviewMode")
        self.mode_combo.addItems(["raw", "graded"])
        self.mode_combo.currentTextChanged.connect(self.set_mode)
        self.load_btn = QPushButton("Load image…")
        self.load_btn.setObjectName("btnGradePreviewLoad")
        self.load_btn.clicked.connect(self._on_load_clicked)
        self.export_btn = QPushButton("Export graded PNG…")
        self.export_btn.setObjectName("btnGradePreviewExport")
        self.export_btn.clicked.connect(self._on_export_clicked)
        self.status = QLabel("no image")
        self.status.setObjectName("gradePreviewStatus")
        self.status.setWordWrap(True)
        controls.addWidget(QLabel("mode"))
        controls.addWidget(self.mode_combo)
        controls.addWidget(self.load_btn)
        controls.addWidget(self.export_btn)
        controls.addWidget(self.status)
        controls.addStretch(1)
        layout.addLayout(controls, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self.render_now)

    @property
    def source(self) -> QImage | None:
        return self._source

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def grade_state(self) -> dict | None:
        return self._state

    def shown_image(self) -> QImage | None:
        return self._shown

    def load_image(self, path: str | Path) -> bool:
        image = QImage(str(path))
        if image.isNull():
            raise ValueError(f"cannot load image: {path}")
        self._source = image
        self._schedule()
        return True

    def clear(self) -> None:
        self._source = None
        self._shown = None
        self.image_label.setPixmap(QPixmap())
        self.image_label.setText("Load a still image to grade (no OBS, no camera).")
        self._set_status("no image")

    def set_mode(self, mode: str) -> None:
        if mode not in ("raw", "graded") or mode == self._mode:
            return
        self._mode = mode
        if self.mode_combo.currentText() != mode:
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentText(mode)
            self.mode_combo.blockSignals(False)
        self._schedule()

    def set_grade_state(self, state: dict | None) -> None:
        if state is not None and self._state is not None and state == self._state:
            return
        self._state = state
        self._schedule()

    def _schedule(self) -> None:
        if self._source is not None:
            self._timer.start()

    def render_now(self) -> None:
        if self._source is None:
            return
        started = time.perf_counter()
        preview = preview_scale(self._source, self.MAX_PREVIEW_EDGE)
        if self._mode == "graded" and self._state is not None:
            shown = render_qimage(preview, self._state, "graded")
        else:
            shown = preview
        self._shown = shown
        self._last_render_ms = (time.perf_counter() - started) * 1000.0
        self._update_pixmap()
        source = self._source
        self._set_status(
            f"source {source.width()}x{source.height()} · preview "
            f"{shown.width()}x{shown.height()} · mode {self._mode} · "
            f"{self._last_render_ms:.1f} ms"
        )

    def _update_pixmap(self) -> None:
        if self._shown is None:
            return
        target = self.image_label.size()
        if target.width() <= 1 or target.height() <= 1:
            return
        pixmap = QPixmap.fromImage(self._shown).scaled(
            target,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        self.image_label.setPixmap(pixmap)
        self.image_label.setText("")

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._update_pixmap()

    def export_graded(self, path: str | Path) -> Path:
        if self._source is None:
            raise ValueError("no image loaded")
        if self._state is None:
            raise ValueError("no grade state")
        graded = render_qimage(self._source, self._state, "graded")
        target = Path(path)
        if not graded.save(str(target), "PNG"):
            raise ValueError(f"cannot save image: {target}")
        return target

    def _on_load_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load image", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            try:
                self.load_image(path)
            except ValueError as error:
                self._set_status(str(error))

    def _on_export_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export graded PNG", "graded.png", "PNG (*.png)"
        )
        if path:
            try:
                self.export_graded(path)
                self._set_status(f"exported {path}")
            except ValueError as error:
                self._set_status(str(error))

    def _set_status(self, text: str) -> None:
        self.status.setText(text)
        self.status_changed.emit(text)


__all__ = ["GradeImagePreview"]
