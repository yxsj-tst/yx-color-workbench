"""Qt grade controls for the local preview. Values owned by bridge/S2."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def _spin(minimum: float, maximum: float, step: float, decimals: int = 3) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    return box


class GradeControlsPanel(QWidget):
    """一级校正 + CDL 饱和 + LUT 强度。只发编辑信号，不做 S2 数学。"""

    primary_changed = Signal(str, float)
    cdl_saturation_changed = Signal(float)
    lut_changed = Signal(bool, float)
    reset_requested = Signal()
    commit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gradeControlsPanel")
        self._syncing = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel()
        self.status.setObjectName("gradeStatus")
        self.hash_label = QLabel()
        self.hash_label.setObjectName("gradeHash")
        self.hash_label.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addWidget(self.hash_label)

        form = QFormLayout()
        self.exposure = _spin(-8.0, 8.0, 0.05)
        self.exposure.setObjectName("spinExposure")
        self.exposure.setToolTip("primary.exposure_ev；0 为中性")
        self.wb = _spin(-1.0, 1.0, 0.01)
        self.wb.setObjectName("spinWb")
        self.wb.setToolTip("primary.wb_temp_offset；0 为中性，正值偏暖")
        self.contrast = _spin(0.01, 8.0, 0.05)
        self.contrast.setObjectName("spinContrast")
        self.contrast.setToolTip("primary.contrast；1 为中性")
        self.saturation = _spin(0.0, 8.0, 0.05)
        self.saturation.setObjectName("spinSaturation")
        self.saturation.setToolTip("primary.saturation；1 为中性")
        self.cdl_sat = _spin(0.0, 8.0, 0.05)
        self.cdl_sat.setObjectName("spinCdlSat")
        self.cdl_sat.setToolTip("cdl.saturation；1 为中性")
        self.lut_enabled = QCheckBox("启用 LUT")
        self.lut_enabled.setObjectName("chkLutEnabled")
        self.lut_enabled.setToolTip("lut.enabled；当前为占位 look，不是 LUT 文件")
        self.lut_intensity = _spin(0.0, 1.0, 0.05)
        self.lut_intensity.setObjectName("spinLutIntensity")
        self.lut_intensity.setToolTip("lut.intensity；0 为不混合")

        form.addRow("曝光 (EV)", self.exposure)
        form.addRow("白平衡偏移", self.wb)
        form.addRow("对比度", self.contrast)
        form.addRow("饱和度", self.saturation)
        form.addRow("CDL 饱和", self.cdl_sat)
        form.addRow(self.lut_enabled)
        form.addRow("LUT 强度", self.lut_intensity)
        layout.addLayout(form)

        self.reset_btn = QPushButton("重置为中性")
        self.reset_btn.setObjectName("btnGradeReset")
        layout.addWidget(self.reset_btn)
        self.commit_btn = QPushButton("提交到写入路径")
        self.commit_btn.setObjectName("btnGradeCommit")
        layout.addWidget(self.commit_btn)

        self.obs_note = QLabel()
        self.obs_note.setObjectName("gradeObsNote")
        self.obs_note.setWordWrap(True)
        layout.addWidget(self.obs_note)

        self.exposure.valueChanged.connect(lambda v: self._emit_primary("exposure_ev", v))
        self.wb.valueChanged.connect(lambda v: self._emit_primary("wb_temp_offset", v))
        self.contrast.valueChanged.connect(lambda v: self._emit_primary("contrast", v))
        self.saturation.valueChanged.connect(lambda v: self._emit_primary("saturation", v))
        self.cdl_sat.valueChanged.connect(self._emit_cdl_sat)
        self.lut_enabled.toggled.connect(self._emit_lut)
        self.lut_intensity.valueChanged.connect(self._emit_lut_intensity)
        self.reset_btn.clicked.connect(self.reset_requested.emit)
        self.commit_btn.clicked.connect(self.commit_requested.emit)

    def _emit_primary(self, key: str, value: float) -> None:
        if self._syncing:
            return
        self.primary_changed.emit(key, float(value))

    def _emit_cdl_sat(self, value: float) -> None:
        if self._syncing:
            return
        self.cdl_saturation_changed.emit(float(value))

    def _emit_lut(self, _checked: bool = False) -> None:
        if self._syncing:
            return
        self.lut_changed.emit(self.lut_enabled.isChecked(), float(self.lut_intensity.value()))

    def _emit_lut_intensity(self, _value: float) -> None:
        self._emit_lut()

    def apply_model(self, grade_vm: dict) -> None:
        self._syncing = True
        try:
            editable = bool(grade_vm["editable"])
            state = grade_vm["state"]
            primary = state["primary"]
            self.exposure.setValue(float(primary["exposure_ev"]))
            self.wb.setValue(float(primary["wb_temp_offset"]))
            self.contrast.setValue(float(primary["contrast"]))
            self.saturation.setValue(float(primary["saturation"]))
            self.cdl_sat.setValue(float(state["cdl"]["saturation"]))
            self.lut_enabled.setChecked(bool(state["lut"]["enabled"]))
            self.lut_intensity.setValue(float(state["lut"]["intensity"]))
            for widget in (
                self.exposure,
                self.wb,
                self.contrast,
                self.saturation,
                self.cdl_sat,
                self.lut_enabled,
                self.lut_intensity,
                self.reset_btn,
                self.commit_btn,
            ):
                widget.setEnabled(editable)
            self.status.setText(
                "可调色（本地草稿）" if editable else "当前阶段不显示调色控件"
            )
            self.hash_label.setText(
                f"版本 {state['revision']} · 内容哈希 {grade_vm['content_hash']}"
            )
            self.obs_note.setText(
                "写入路径："
                f"write_gate={grade_vm['obs_commit_allowed']}；"
                f"accepted={grade_vm['obs_committed']}；"
                f"reason={grade_vm['obs_commit_reason']}"
            )
            self.setVisible(editable)
        finally:
            self._syncing = False
