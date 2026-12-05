"""二级调色控件：限定器、Power Window、局部曝光/饱和。"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def default_layer() -> dict:
    return {
        "enabled": True,
        "name": "次级 1",
        "qualifier": {
            "hue_center": 0.0,
            "hue_width": 60.0,
            "sat_range": [0.2, 1.0],
            "luma_range": [0.0, 1.0],
            "softness": 0.3,
        },
        "window": {
            "enabled": False,
            "left": 0.0,
            "right": 1.0,
            "top": 0.0,
            "bottom": 1.0,
            "feather": 0.0,
        },
        "adjust": {"exposure_ev": 0.0, "saturation": 1.0},
    }


def _spin(minimum: float, maximum: float, step: float, decimals: int = 2) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    return box


class SecondaryPanel(QWidget):
    layer_changed = Signal(object)
    eyedropper_toggled = Signal(bool)
    mask_toggled = Signal(bool)
    window_edit_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("secondaryPanel")
        self._syncing = False
        self._layer = default_layer()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        top = QHBoxLayout()
        self.enabled = QCheckBox("启用二级")
        self.enabled.setObjectName("chkSecondaryEnabled")
        self.pick_btn = QPushButton("吸管取样")
        self.pick_btn.setObjectName("btnEyedropper")
        self.pick_btn.setCheckable(True)
        self.pick_btn.setToolTip("打开后在预览画面点一下，取该点的色相/饱和/亮度")
        self.mask_view = QCheckBox("显示 mask")
        self.mask_view.setObjectName("chkSecondaryMask")
        top.addWidget(self.enabled)
        top.addWidget(self.pick_btn)
        top.addWidget(self.mask_view)
        top.addStretch(1)
        layout.addLayout(top)

        qualifier_form = QFormLayout()
        self.hue_center = _spin(0.0, 360.0, 1.0, 1)
        self.hue_width = _spin(0.0, 180.0, 1.0, 1)
        self.sat_min = _spin(0.0, 1.0, 0.01)
        self.sat_max = _spin(0.0, 1.0, 0.01)
        self.luma_min = _spin(0.0, 1.0, 0.01)
        self.luma_max = _spin(0.0, 1.0, 0.01)
        self.softness = _spin(0.0, 1.0, 0.01)
        qualifier_form.addRow("色相中心°", self.hue_center)
        qualifier_form.addRow("色相宽度°", self.hue_width)
        range_row = QWidget()
        range_layout = QHBoxLayout(range_row)
        range_layout.setContentsMargins(0, 0, 0, 0)
        range_layout.addWidget(QLabel("饱和"))
        range_layout.addWidget(self.sat_min)
        range_layout.addWidget(QLabel("–"))
        range_layout.addWidget(self.sat_max)
        qualifier_form.addRow(range_row)
        luma_row = QWidget()
        luma_layout = QHBoxLayout(luma_row)
        luma_layout.setContentsMargins(0, 0, 0, 0)
        luma_layout.addWidget(QLabel("亮度"))
        luma_layout.addWidget(self.luma_min)
        luma_layout.addWidget(QLabel("–"))
        luma_layout.addWidget(self.luma_max)
        qualifier_form.addRow(luma_row)
        qualifier_form.addRow("软度", self.softness)
        layout.addLayout(qualifier_form)

        window_row = QHBoxLayout()
        self.window_enabled = QCheckBox("Power Window")
        self.window_enabled.setObjectName("chkSecondaryWindow")
        self.window_pick_btn = QPushButton("框选窗口")
        self.window_pick_btn.setObjectName("btnWindowPick")
        self.window_pick_btn.setCheckable(True)
        self.window_pick_btn.setToolTip("打开后在预览画面拖出矩形")
        window_row.addWidget(self.window_enabled)
        window_row.addWidget(self.window_pick_btn)
        window_row.addStretch(1)
        layout.addLayout(window_row)

        window_form = QFormLayout()
        self.window_left = _spin(0.0, 1.0, 0.01)
        self.window_right = _spin(0.0, 1.0, 0.01)
        self.window_top = _spin(0.0, 1.0, 0.01)
        self.window_bottom = _spin(0.0, 1.0, 0.01)
        self.window_feather = _spin(0.0, 1.0, 0.01)
        window_form.addRow("左", self.window_left)
        window_form.addRow("右", self.window_right)
        window_form.addRow("上", self.window_top)
        window_form.addRow("下", self.window_bottom)
        window_form.addRow("羽化", self.window_feather)
        layout.addLayout(window_form)

        adjust_form = QFormLayout()
        self.exposure = _spin(-4.0, 4.0, 0.05)
        self.saturation = _spin(0.0, 4.0, 0.05)
        adjust_form.addRow("局部曝光 (EV)", self.exposure)
        adjust_form.addRow("局部饱和", self.saturation)
        layout.addLayout(adjust_form)
        layout.addStretch(1)

        self.enabled.toggled.connect(self._emit)
        self.window_enabled.toggled.connect(self._emit)
        for box in (
            self.hue_center,
            self.hue_width,
            self.sat_min,
            self.sat_max,
            self.luma_min,
            self.luma_max,
            self.softness,
            self.window_left,
            self.window_right,
            self.window_top,
            self.window_bottom,
            self.window_feather,
            self.exposure,
            self.saturation,
        ):
            box.valueChanged.connect(self._emit)
        self.pick_btn.toggled.connect(self.eyedropper_toggled.emit)
        self.window_pick_btn.toggled.connect(self._on_window_pick)
        self.mask_view.toggled.connect(self.mask_toggled.emit)
        self.set_layer(default_layer(), True)

    def layer(self) -> dict:
        return {
            "enabled": self.enabled.isChecked(),
            "name": self._layer.get("name", "次级 1"),
            "qualifier": {
                "hue_center": float(self.hue_center.value()),
                "hue_width": float(self.hue_width.value()),
                "sat_range": [float(self.sat_min.value()), float(self.sat_max.value())],
                "luma_range": [float(self.luma_min.value()), float(self.luma_max.value())],
                "softness": float(self.softness.value()),
            },
            "window": {
                "enabled": self.window_enabled.isChecked(),
                "left": float(self.window_left.value()),
                "right": float(self.window_right.value()),
                "top": float(self.window_top.value()),
                "bottom": float(self.window_bottom.value()),
                "feather": float(self.window_feather.value()),
            },
            "adjust": {
                "exposure_ev": float(self.exposure.value()),
                "saturation": float(self.saturation.value()),
            },
        }

    def set_layer(self, layer: dict, editable: bool = True) -> None:
        self._syncing = True
        try:
            self._layer = dict(layer)
            qualifier = layer["qualifier"]
            window = layer["window"]
            adjust = layer["adjust"]
            self.enabled.setChecked(bool(layer["enabled"]))
            self.hue_center.setValue(float(qualifier["hue_center"]))
            self.hue_width.setValue(float(qualifier["hue_width"]))
            self.sat_min.setValue(float(qualifier["sat_range"][0]))
            self.sat_max.setValue(float(qualifier["sat_range"][1]))
            self.luma_min.setValue(float(qualifier["luma_range"][0]))
            self.luma_max.setValue(float(qualifier["luma_range"][1]))
            self.softness.setValue(float(qualifier["softness"]))
            self.window_enabled.setChecked(bool(window["enabled"]))
            self.window_left.setValue(float(window["left"]))
            self.window_right.setValue(float(window["right"]))
            self.window_top.setValue(float(window["top"]))
            self.window_bottom.setValue(float(window["bottom"]))
            self.window_feather.setValue(float(window["feather"]))
            self.exposure.setValue(float(adjust["exposure_ev"]))
            self.saturation.setValue(float(adjust["saturation"]))
            for widget in (
                self.enabled,
                self.hue_center,
                self.hue_width,
                self.sat_min,
                self.sat_max,
                self.luma_min,
                self.luma_max,
                self.softness,
                self.window_enabled,
                self.window_left,
                self.window_right,
                self.window_top,
                self.window_bottom,
                self.window_feather,
                self.exposure,
                self.saturation,
                self.pick_btn,
                self.mask_view,
                self.window_pick_btn,
            ):
                widget.setEnabled(editable)
        finally:
            self._syncing = False

    def _on_window_pick(self, checked: bool) -> None:
        if checked:
            self.window_enabled.setChecked(True)
        self.window_edit_toggled.emit(bool(checked))

    def _emit(self, *_args) -> None:
        if self._syncing:
            return
        layer = self.layer()
        self._layer = dict(layer)
        self.layer_changed.emit(layer)


__all__ = ["SecondaryPanel", "default_layer"]
