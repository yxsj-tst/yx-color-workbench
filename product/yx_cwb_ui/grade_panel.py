"""Qt 调色控件：色轮、一级校正、CDL、输入解释、输出限幅、LUT。值归 bridge/S2。"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .color_wheel import WheelPanel
from .curve_editor import CurvePanel
from .secondary_panel import SecondaryPanel, default_layer


def _spin(minimum: float, maximum: float, step: float, decimals: int = 3) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    return box


def _rgb_row(boxes: list[QDoubleSpinBox]) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    for label, box in zip(("R", "G", "B"), boxes):
        layout.addWidget(QLabel(label))
        layout.addWidget(box, 1)
    return row


def _page(form: QFormLayout) -> QWidget:
    page = QWidget()
    page.setLayout(form)
    form.setContentsMargins(8, 8, 8, 8)
    return page


class GradeControlsPanel(QWidget):
    """色轮 + 一级 + CDL + 输入 + 输出 + LUT。只发编辑信号，不做 S2 数学。"""

    primary_changed = Signal(str, float)
    cdl_saturation_changed = Signal(float)
    cdl_vector_changed = Signal(str, int, float)
    lut_changed = Signal(bool, float)
    input_changed = Signal(str, float)
    input_profile_changed = Signal(str)
    input_range_changed = Signal(str)
    output_changed = Signal(str, float)
    wheel_changed = Signal(str, object)
    primary_wheel_changed = Signal(float, float)
    curve_changed = Signal(str, object)
    secondary_changed = Signal(object)
    eyedropper_toggled = Signal(bool)
    mask_toggled = Signal(bool)
    window_edit_toggled = Signal(bool)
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

        self.wheels = WheelPanel()
        self.wheels.wheels_changed.connect(self._emit_wheel)
        self.wheels.global_changed.connect(self._emit_primary_wheel)
        self.curves = CurvePanel()
        self.curves.curve_changed.connect(self._emit_curve)
        self.secondaries = SecondaryPanel()
        self.secondaries.layers_changed.connect(self._emit_secondary)
        self.secondaries.eyedropper_toggled.connect(self.eyedropper_toggled.emit)
        self.secondaries.mask_toggled.connect(self.mask_toggled.emit)
        self.secondaries.window_edit_toggled.connect(self.window_edit_toggled.emit)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("gradeTabs")
        self.tabs.addTab(self.wheels, "色轮")
        self.tabs.addTab(self.curves, "曲线")
        layout.addWidget(self.tabs, 1)

        # 一级校正
        primary_form = QFormLayout()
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
        primary_form.addRow("曝光 (EV)", self.exposure)
        primary_form.addRow("白平衡偏移", self.wb)
        primary_form.addRow("对比度", self.contrast)
        primary_form.addRow("饱和度", self.saturation)
        self.tabs.addTab(_page(primary_form), "一级")

        # CDL
        cdl_form = QFormLayout()
        self.cdl_slope = [_spin(0.01, 8.0, 0.01) for _ in range(3)]
        self.cdl_offset = [_spin(-1.0, 1.0, 0.01) for _ in range(3)]
        self.cdl_power = [_spin(0.01, 8.0, 0.01) for _ in range(3)]
        for index, box in enumerate(self.cdl_slope):
            box.setObjectName(f"spinSlope{index}")
            box.setToolTip("cdl.slope；1 为中性")
        for index, box in enumerate(self.cdl_offset):
            box.setObjectName(f"spinOffset{index}")
            box.setToolTip("cdl.offset；0 为中性")
        for index, box in enumerate(self.cdl_power):
            box.setObjectName(f"spinPower{index}")
            box.setToolTip("cdl.power；1 为中性")
        self.cdl_sat = _spin(0.0, 8.0, 0.05)
        self.cdl_sat.setObjectName("spinCdlSat")
        self.cdl_sat.setToolTip("cdl.saturation；1 为中性")
        cdl_form.addRow("斜率 Slope", _rgb_row(self.cdl_slope))
        cdl_form.addRow("偏移 Offset", _rgb_row(self.cdl_offset))
        cdl_form.addRow("幂 Power", _rgb_row(self.cdl_power))
        cdl_form.addRow("CDL 饱和", self.cdl_sat)
        self.tabs.addTab(_page(cdl_form), "CDL")

        # 输入解释
        input_form = QFormLayout()
        self.input_range = QComboBox()
        self.input_range.setObjectName("cmbInputRange")
        self.input_range.addItem("全范围（full）", "full")
        self.input_range.addItem("有限范围（10-bit limited）", "limited")
        self.input_range.currentIndexChanged.connect(self._emit_input_range)
        input_form.addRow("范围", self.input_range)
        self.input_profile = QComboBox()
        self.input_profile.setObjectName("cmbInputProfile")
        self.input_profile.addItem("未确认（旁路）", "unconfirmed")
        self.input_profile.addItem("Rec.709 SDR", "rec709_sdr")
        self.input_profile.addItem("S-Log2 / S-Gamut", "slog2_sgamut")
        self.input_profile.addItem("S-Log3 / S-Gamut3.Cine", "slog3_sgamut3_cine")
        self.input_profile.addItem("HLG / BT.2100", "hlg_bt2100")
        self.input_profile.addItem("S-Cinetone（相机 look）", "s_cinetone_look")
        self.input_profile.setToolTip("输入解释；HLG 按 Method B 基线转 SDR")
        self.input_profile.currentIndexChanged.connect(self._emit_input_profile)
        input_form.addRow("输入 profile", self.input_profile)
        self.in_black = _spin(0.0, 1.0, 0.01)
        self.in_black.setToolTip("input.black；0 为中性")
        self.in_white = _spin(0.0, 1.0, 0.01)
        self.in_white.setToolTip("input.white；1 为中性")
        self.in_gamma = _spin(0.1, 4.0, 0.01)
        self.in_gamma.setToolTip("input.gamma；1 为中性")
        self.in_gain = _spin(0.0, 16.0, 0.05)
        self.in_gain.setToolTip("input.gain；1 为中性")
        input_form.addRow("黑位", self.in_black)
        input_form.addRow("白位", self.in_white)
        input_form.addRow("伽马", self.in_gamma)
        input_form.addRow("增益", self.in_gain)
        self.tabs.addTab(_page(input_form), "输入")

        # 输出限幅
        output_form = QFormLayout()
        self.out_black = _spin(0.0, 1.0, 0.01)
        self.out_black.setToolTip("output.black；0 为中性")
        self.out_white = _spin(0.0, 1.0, 0.01)
        self.out_white.setToolTip("output.white；1 为中性")
        self.out_softclip = _spin(0.0, 1.0, 0.01)
        self.out_softclip.setToolTip("output.softclip；0 为关闭")
        output_form.addRow("黑位", self.out_black)
        output_form.addRow("白位", self.out_white)
        output_form.addRow("软限幅", self.out_softclip)
        self.tabs.addTab(_page(output_form), "输出")

        # LUT
        lut_form = QFormLayout()
        self.lut_enabled = QCheckBox("启用 LUT")
        self.lut_enabled.setObjectName("chkLutEnabled")
        self.lut_enabled.setToolTip("lut.enabled；当前为占位 look，不是 LUT 文件")
        self.lut_intensity = _spin(0.0, 1.0, 0.05)
        self.lut_intensity.setObjectName("spinLutIntensity")
        self.lut_intensity.setToolTip("lut.intensity；0 为不混合")
        lut_form.addRow(self.lut_enabled)
        lut_form.addRow("LUT 强度", self.lut_intensity)
        self.tabs.addTab(self.secondaries, "二级")
        self.tabs.addTab(_page(lut_form), "LUT")

        self.reset_btn = QPushButton("全部重置为中性")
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
        for key, boxes in (
            ("slope", self.cdl_slope),
            ("offset", self.cdl_offset),
            ("power", self.cdl_power),
        ):
            for channel, box in enumerate(boxes):
                box.valueChanged.connect(
                    lambda value, k=key, c=channel: self._emit_cdl_vector(k, c, value)
                )
        for key, box in (
            ("black", self.in_black),
            ("white", self.in_white),
            ("gamma", self.in_gamma),
            ("gain", self.in_gain),
        ):
            box.valueChanged.connect(lambda value, k=key: self._emit_input(k, value))
        for key, box in (
            ("black", self.out_black),
            ("white", self.out_white),
            ("softclip", self.out_softclip),
        ):
            box.valueChanged.connect(lambda value, k=key: self._emit_output(k, value))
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

    def _emit_cdl_vector(self, key: str, channel: int, value: float) -> None:
        if self._syncing:
            return
        self.cdl_vector_changed.emit(key, int(channel), float(value))

    def _emit_secondary(self, layers) -> None:
        if self._syncing:
            return
        self.secondary_changed.emit([dict(item) for item in layers])

    def _emit_primary_wheel(self, x: float, y: float) -> None:
        if self._syncing:
            return
        self.primary_wheel_changed.emit(float(x), float(y))

    def _emit_wheel(self, key: str, values) -> None:
        if self._syncing:
            return
        self.wheel_changed.emit(str(key), tuple(float(v) for v in values))

    def _emit_curve(self, channel: str, points) -> None:
        if self._syncing:
            return
        self.curve_changed.emit(str(channel), [list(point) for point in points])

    def _emit_input_range(self, _index: int) -> None:
        if self._syncing:
            return
        value = self.input_range.currentData()
        if value:
            self.input_range_changed.emit(str(value))

    def _emit_input_profile(self, _index: int) -> None:
        if self._syncing:
            return
        profile = self.input_profile.currentData()
        if profile:
            self.input_profile_changed.emit(str(profile))

    def _emit_input(self, key: str, value: float) -> None:
        if self._syncing:
            return
        self.input_changed.emit(key, float(value))

    def _emit_output(self, key: str, value: float) -> None:
        if self._syncing:
            return
        self.output_changed.emit(key, float(value))

    def _emit_lut(self, _checked: bool = False) -> None:
        if self._syncing:
            return
        self.lut_changed.emit(self.lut_enabled.isChecked(), float(self.lut_intensity.value()))

    def _emit_lut_intensity(self, _value: float) -> None:
        if not self._syncing:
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
            for key in ("offset", "power", "slope"):
                self.wheels.set_value(key, state["cdl"][key])
            self.wheels.set_global(
                float(state["primary"]["wb_temp_offset"]) / 0.5,
                float(state["primary"]["exposure_ev"]) / 2.0,
            )
            self.curves.set_curves(state["curve"], editable)
            self.secondaries.set_layers(state.get("secondaries", []), editable)
            for channel in range(3):
                self.cdl_slope[channel].setValue(float(state["cdl"]["slope"][channel]))
                self.cdl_offset[channel].setValue(float(state["cdl"]["offset"][channel]))
                self.cdl_power[channel].setValue(float(state["cdl"]["power"][channel]))
            self.cdl_sat.setValue(float(state["cdl"]["saturation"]))
            range_index = self.input_range.findData(state["input"].get("range", "full"))
            if range_index >= 0:
                self.input_range.setCurrentIndex(range_index)
            index = self.input_profile.findData(state["input"]["profile"])
            if index >= 0:
                self.input_profile.setCurrentIndex(index)
            self.in_black.setValue(float(state["input"]["black"]))
            self.in_white.setValue(float(state["input"]["white"]))
            self.in_gamma.setValue(float(state["input"]["gamma"]))
            self.in_gain.setValue(float(state["input"]["gain"]))
            self.out_black.setValue(float(state["output"]["black"]))
            self.out_white.setValue(float(state["output"]["white"]))
            self.out_softclip.setValue(float(state["output"]["softclip"]))
            self.lut_enabled.setChecked(bool(state["lut"]["enabled"]))
            self.lut_intensity.setValue(float(state["lut"]["intensity"]))
            widgets = [
                self.wheels,
                self.curves,
                self.secondaries,
                self.exposure,
                self.wb,
                self.contrast,
                self.saturation,
                *self.cdl_slope,
                *self.cdl_offset,
                *self.cdl_power,
                self.cdl_sat,
                self.input_range,
                self.input_profile,
                self.in_black,
                self.in_white,
                self.in_gamma,
                self.in_gain,
                self.out_black,
                self.out_white,
                self.out_softclip,
                self.lut_enabled,
                self.lut_intensity,
                self.reset_btn,
                self.commit_btn,
            ]
            for widget in widgets:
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


def grade_commit_hash(grade_vm: dict) -> str:
    return str(grade_vm["content_hash"])
