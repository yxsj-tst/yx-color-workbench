"""二级调色控件：多层、限定器、Power Window、局部曝光/饱和。"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QLineEdit,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

MAX_LAYERS = 4


def default_layer(index: int = 1) -> dict:
    return {
        "enabled": True,
        "name": f"次级 {index}",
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
        "adjust": {"exposure_ev": 0.0, "saturation": 1.0, "hue_shift": 0.0},
    }


def _spin(minimum: float, maximum: float, step: float, decimals: int = 2) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    return box


class SecondaryPanel(QWidget):
    layers_changed = Signal(object)
    eyedropper_toggled = Signal(bool)
    mask_toggled = Signal(bool)
    window_edit_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("secondaryPanel")
        self._syncing = False
        self._layers: list[dict] = [default_layer(1)]
        self._selected = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        layer_row = QHBoxLayout()
        layer_row.addWidget(QLabel("层"))
        self.layer_combo = QComboBox()
        self.layer_combo.setObjectName("cmbSecondaryLayer")
        self.layer_combo.currentIndexChanged.connect(self._on_layer_selected)
        self.add_btn = QPushButton("新增")
        self.add_btn.setObjectName("btnSecondaryAdd")
        self.add_btn.clicked.connect(self._on_add_layer)
        self.remove_btn = QPushButton("删除")
        self.remove_btn.setObjectName("btnSecondaryRemove")
        self.remove_btn.clicked.connect(self._on_remove_layer)
        layer_row.addWidget(self.layer_combo, 1)
        layer_row.addWidget(self.add_btn)
        layer_row.addWidget(self.remove_btn)
        layout.addLayout(layer_row)

        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("名称"))
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("txtSecondaryName")
        self.name_edit.setPlaceholderText("层名称")
        self.name_edit.editingFinished.connect(self._on_name_edited)
        self.move_up_btn = QPushButton("上移")
        self.move_up_btn.setObjectName("btnSecondaryUp")
        self.move_up_btn.clicked.connect(self._on_move_up)
        self.move_down_btn = QPushButton("下移")
        self.move_down_btn.setObjectName("btnSecondaryDown")
        self.move_down_btn.clicked.connect(self._on_move_down)
        name_row.addWidget(self.name_edit, 1)
        name_row.addWidget(self.move_up_btn)
        name_row.addWidget(self.move_down_btn)
        layout.addLayout(name_row)

        top = QHBoxLayout()
        self.enabled = QCheckBox("启用本层")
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
        sat_row = QWidget()
        sat_layout = QHBoxLayout(sat_row)
        sat_layout.setContentsMargins(0, 0, 0, 0)
        sat_layout.addWidget(QLabel("饱和"))
        sat_layout.addWidget(self.sat_min)
        sat_layout.addWidget(QLabel("–"))
        sat_layout.addWidget(self.sat_max)
        qualifier_form.addRow(sat_row)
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
        self.hue_shift = _spin(-180.0, 180.0, 1.0, 0)
        adjust_form.addRow("局部曝光 (EV)", self.exposure)
        adjust_form.addRow("局部饱和", self.saturation)
        adjust_form.addRow("局部色相偏移°", self.hue_shift)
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
            self.hue_shift,
        ):
            box.valueChanged.connect(self._emit)
        self.pick_btn.toggled.connect(self.eyedropper_toggled.emit)
        self.mask_view.toggled.connect(self.mask_toggled.emit)
        self.window_pick_btn.toggled.connect(self._on_window_pick)
        self._refresh_combo()
        self._load_layer(self._layers[0])

    def current_index(self) -> int:
        return self._selected

    def current_layer(self) -> dict:
        return self.layer()

    def layer(self) -> dict:
        base = (
            self._layers[self._selected]
            if self._layers and self._selected < len(self._layers)
            else default_layer(1)
        )
        return {
            "enabled": self.enabled.isChecked(),
            "name": str(base.get("name", f"次级 {self._selected + 1}")),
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
                "hue_shift": float(self.hue_shift.value()),
            },
        }

    def set_layers(self, layers: list[dict], editable: bool = True) -> None:
        self._syncing = True
        try:
            self._layers = [dict(item) for item in layers]
            if self._layers:
                self._selected = min(self._selected, len(self._layers) - 1)
                self._refresh_combo()
                self._load_layer(self._layers[self._selected])
            else:
                self._refresh_combo()
                self._load_layer(default_layer(1))
                self.enabled.setChecked(False)
            self._set_editable(editable)
        finally:
            self._syncing = False

    def apply_pick(self, hue: float, saturation: float, value: float) -> None:
        if not self._layers:
            self._layers = [default_layer(1)]
            self._selected = 0
        layer = self.layer()
        layer["qualifier"]["hue_center"] = float(hue)
        layer["qualifier"]["sat_range"] = [
            max(0.0, float(saturation) - 0.15),
            min(1.0, float(saturation) + 0.15),
        ]
        layer["qualifier"]["luma_range"] = [
            max(0.0, float(value) - 0.10),
            min(1.0, float(value) + 0.10),
        ]
        self._layers[self._selected] = layer
        self._load_layer(layer)
        self._emit_layers()

    def apply_window(self, left: float, top: float, right: float, bottom: float) -> None:
        if not self._layers:
            self._layers = [default_layer(1)]
            self._selected = 0
        layer = self.layer()
        layer["window"].update(
            {
                "enabled": True,
                "left": float(left),
                "right": float(right),
                "top": float(top),
                "bottom": float(bottom),
            }
        )
        self._layers[self._selected] = layer
        self._load_layer(layer)
        self._emit_layers()

    def _set_editable(self, editable: bool) -> None:
        for widget in (
            self.layer_combo,
            self.add_btn,
            self.remove_btn,
            self.name_edit,
            self.move_up_btn,
            self.move_down_btn,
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
            self.hue_shift,
            self.pick_btn,
            self.mask_view,
            self.window_pick_btn,
        ):
            widget.setEnabled(editable)

    def _refresh_combo(self) -> None:
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        if self._layers:
            for index, layer in enumerate(self._layers):
                marker = "✓" if layer.get("enabled", True) else "✗"
                self.layer_combo.addItem(f"{marker} {index + 1} · {layer.get('name', '')}")
            self.layer_combo.setCurrentIndex(min(self._selected, len(self._layers) - 1))
        else:
            self.layer_combo.addItem("（无二级层）")
        self.layer_combo.blockSignals(False)

    def _load_layer(self, layer: dict) -> None:
        self._syncing = True
        try:
            qualifier = layer["qualifier"]
            window = layer["window"]
            adjust = layer["adjust"]
            self.enabled.setChecked(bool(layer["enabled"]))
            self.name_edit.setText(str(layer.get("name", "")))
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
            self.hue_shift.setValue(float(adjust.get("hue_shift", 0.0)))
        finally:
            self._syncing = False

    def _on_layer_selected(self, index: int) -> None:
        if self._syncing or index < 0 or not self._layers:
            return
        if self._selected < len(self._layers):
            self._layers[self._selected] = self.layer()
        self._selected = int(index)
        self._load_layer(self._layers[self._selected])

    def _on_name_edited(self) -> None:
        if self._syncing or not self._layers:
            return
        name = self.name_edit.text().strip()[:32]
        if not name:
            self.name_edit.setText(str(self._layers[self._selected].get("name", "")))
            return
        layer = self.layer()
        layer["name"] = name
        self._layers[self._selected] = layer
        self._refresh_combo()
        self._emit_layers()

    def _on_move_up(self) -> None:
        if self._syncing or self._selected <= 0 or not self._layers:
            return
        self._layers[self._selected] = self.layer()
        index = self._selected
        self._layers[index - 1], self._layers[index] = self._layers[index], self._layers[index - 1]
        self._selected = index - 1
        self._refresh_combo()
        self._load_layer(self._layers[self._selected])
        self._emit_layers()

    def _on_move_down(self) -> None:
        if self._syncing or not self._layers or self._selected >= len(self._layers) - 1:
            return
        self._layers[self._selected] = self.layer()
        index = self._selected
        self._layers[index + 1], self._layers[index] = self._layers[index], self._layers[index + 1]
        self._selected = index + 1
        self._refresh_combo()
        self._load_layer(self._layers[self._selected])
        self._emit_layers()

    def _on_add_layer(self) -> None:
        if self._syncing or len(self._layers) >= MAX_LAYERS:
            return
        if self._layers:
            self._layers[self._selected] = self.layer()
        self._layers.append(default_layer(len(self._layers) + 1))
        self._selected = len(self._layers) - 1
        self._load_layer(self._layers[self._selected])
        self._refresh_combo()
        self._emit_layers()

    def _on_remove_layer(self) -> None:
        if self._syncing or not self._layers:
            return
        del self._layers[self._selected]
        self._selected = max(0, min(self._selected, len(self._layers) - 1))
        if self._layers:
            self._load_layer(self._layers[self._selected])
        else:
            self._load_layer(default_layer(1))
            self.enabled.setChecked(False)
        self._refresh_combo()
        self._emit_layers()

    def _on_window_pick(self, checked: bool) -> None:
        if checked:
            self.window_enabled.setChecked(True)
        self.window_edit_toggled.emit(bool(checked))

    def _emit(self, *_args) -> None:
        if self._syncing:
            return
        if not self._layers:
            self._layers = [default_layer(1)]
            self._selected = 0
            self._refresh_combo()
        self._layers[self._selected] = self.layer()
        self._emit_layers()

    def _emit_layers(self) -> None:
        self.layers_changed.emit([dict(item) for item in self._layers])


__all__ = ["MAX_LAYERS", "SecondaryPanel", "default_layer"]
