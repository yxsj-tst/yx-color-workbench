"""Qt 调色控件：色轮、一级校正、CDL、输入解释、输出限幅、LUT。值归 bridge/S2。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLineEdit,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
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
    style_lut_changed = Signal(bool, float)
    lut_domain_changed = Signal(str, object)
    graph_enabled_changed = Signal(bool)
    graph_node_added = Signal(int)
    graph_node_removed = Signal(int)
    graph_node_changed = Signal(int, str, object)
    graph_parallel_requested = Signal()
    hdr_changed = Signal(str, object)
    hdr_zone_changed = Signal(int, str, float)
    graph_node_secondary_toggled = Signal(bool)
    graph_node_secondary_adjust = Signal(str, float)
    graph_secondary_edit_requested = Signal()
    hue_curve_enabled_changed = Signal(bool)
    hue_curve_shift_changed = Signal(int, float)
    chroma_luma_enabled_changed = Signal(bool)
    chroma_luma_value_changed = Signal(str, int, float)
    warper_enabled_changed = Signal(bool)
    warper_amount_changed = Signal(float)
    warper_anchor_changed = Signal(int, int, str, float)
    input_changed = Signal(str, float)
    input_profile_changed = Signal(str)
    input_range_changed = Signal(str)
    levels_changed = Signal(str, str, float)
    split_changed = Signal(str, object)
    mono_changed = Signal(str, object)
    hue_sector_enabled_changed = Signal(bool)
    hue_sector_changed = Signal(str, int, float)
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

        # 风格：Levels / 分离色调 / 单色
        creative = QWidget()
        creative_layout = QVBoxLayout(creative)
        creative_layout.setContentsMargins(8, 8, 8, 8)
        levels_group = QGroupBox("Levels（每通道）")
        levels_form = QFormLayout(levels_group)
        self.levels_boxes: dict[str, dict[str, QDoubleSpinBox]] = {}
        for channel in ("r", "g", "b"):
            boxes = {
                "in": _spin(0.0, 0.99, 0.01),
                "gamma": _spin(0.1, 10.0, 0.05, 2),
                "out": _spin(0.01, 4.0, 0.01),
            }
            self.levels_boxes[channel] = boxes
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            for label, field in (("入", "in"), ("γ", "gamma"), ("出", "out")):
                row_layout.addWidget(QLabel(label))
                row_layout.addWidget(boxes[field], 1)
                boxes[field].valueChanged.connect(
                    lambda value, c=channel, f=field: self._emit_level(c, f, value)
                )
            levels_form.addRow(channel.upper(), row)
        creative_layout.addWidget(levels_group)
        split_group = QGroupBox("分离色调")
        split_form = QFormLayout(split_group)
        self.split_enabled = QCheckBox("启用")
        self.split_enabled.toggled.connect(
            lambda checked: self._emit_split("enabled", checked)
        )
        self.split_shadow_hue = _spin(0.0, 360.0, 1.0, 1)
        self.split_shadow_strength = _spin(0.0, 1.0, 0.01)
        self.split_highlight_hue = _spin(0.0, 360.0, 1.0, 1)
        self.split_highlight_strength = _spin(0.0, 1.0, 0.01)
        self.split_balance = _spin(0.0, 1.0, 0.01)
        for field, box in (
            ("shadow_hue", self.split_shadow_hue),
            ("shadow_strength", self.split_shadow_strength),
            ("highlight_hue", self.split_highlight_hue),
            ("highlight_strength", self.split_highlight_strength),
            ("balance", self.split_balance),
        ):
            box.valueChanged.connect(lambda value, f=field: self._emit_split(f, value))
        shadow_row = QWidget()
        shadow_layout = QHBoxLayout(shadow_row)
        shadow_layout.setContentsMargins(0, 0, 0, 0)
        shadow_layout.addWidget(self.split_shadow_hue, 1)
        shadow_layout.addWidget(self.split_shadow_strength, 1)
        highlight_row = QWidget()
        highlight_layout = QHBoxLayout(highlight_row)
        highlight_layout.setContentsMargins(0, 0, 0, 0)
        highlight_layout.addWidget(self.split_highlight_hue, 1)
        highlight_layout.addWidget(self.split_highlight_strength, 1)
        split_form.addRow(self.split_enabled)
        split_form.addRow("阴影 色相/强度", shadow_row)
        split_form.addRow("高光 色相/强度", highlight_row)
        split_form.addRow("平衡", self.split_balance)
        creative_layout.addWidget(split_group)
        mono_group = QGroupBox("单色")
        mono_form = QFormLayout(mono_group)
        self.mono_enabled = QCheckBox("启用")
        self.mono_enabled.toggled.connect(
            lambda checked: self._emit_mono("enabled", checked)
        )
        self.mono_amount = _spin(0.0, 1.0, 0.01)
        self.mono_amount.valueChanged.connect(lambda value: self._emit_mono("amount", value))
        mono_form.addRow(self.mono_enabled)
        mono_form.addRow("强度", self.mono_amount)
        creative_layout.addWidget(mono_group)
        creative_layout.addStretch(1)
        self.tabs.addTab(creative, "风格")

        # 色相扇区
        hue_page = QWidget()
        hue_form = QFormLayout(hue_page)
        self.hue_sectors_enabled = QCheckBox("启用色相扇区")
        self.hue_sectors_enabled.toggled.connect(self._emit_hue_sector_enabled)
        self.hue_sector_combo = QComboBox()
        for index in range(18):
            self.hue_sector_combo.addItem(f"{index * 20}°–{(index + 1) * 20}°")
        self.hue_sector_combo.currentIndexChanged.connect(self._on_hue_sector_selected)
        self.hue_shift = _spin(-60.0, 60.0, 1.0, 1)
        self.hue_sat = _spin(-1.0, 1.0, 0.01)
        self.hue_luma = _spin(-1.0, 1.0, 0.01)
        self.hue_shift.valueChanged.connect(lambda value: self._emit_hue_sector("hue_shift", value))
        self.hue_sat.valueChanged.connect(lambda value: self._emit_hue_sector("saturation", value))
        self.hue_luma.valueChanged.connect(lambda value: self._emit_hue_sector("luma", value))
        hue_form.addRow(self.hue_sectors_enabled)
        hue_form.addRow("扇区", self.hue_sector_combo)
        hue_form.addRow("色相偏移°", self.hue_shift)
        hue_form.addRow("饱和度", self.hue_sat)
        hue_form.addRow("亮度", self.hue_luma)
        self._hue_sectors = {
            "enabled": False,
            "hue_shift": [0.0] * 18,
            "saturation": [0.0] * 18,
            "luma": [0.0] * 18,
        }
        self.tabs.addTab(hue_page, "色相扇区")

        # 节点图（一级节点链）
        node_page = QWidget()
        node_form = QFormLayout(node_page)
        self.graph_enabled = QCheckBox("启用节点图")
        self.graph_enabled.toggled.connect(self._emit_graph_enabled)
        self.graph_list = QListWidget()
        self.graph_list.currentRowChanged.connect(self._on_graph_node_selected)
        node_buttons = QWidget()
        node_button_layout = QHBoxLayout(node_buttons)
        node_button_layout.setContentsMargins(0, 0, 0, 0)
        self.graph_add_btn = QPushButton("添加一级节点")
        self.graph_branch_combo = QComboBox()
        self.graph_branch_combo.addItems(["A 支路", "B 支路"])
        self.graph_add_btn.clicked.connect(
            lambda: self.graph_node_added.emit(self.graph_branch_combo.currentIndex())
        )
        self.graph_remove_btn = QPushButton("删除选中")
        self.graph_remove_btn.clicked.connect(self._on_graph_remove)
        self.graph_parallel_btn = QPushButton("切换并行图")
        self.graph_parallel_btn.clicked.connect(self.graph_parallel_requested.emit)
        node_button_layout.addWidget(self.graph_add_btn)
        node_button_layout.addWidget(self.graph_branch_combo)
        node_button_layout.addWidget(self.graph_remove_btn)
        node_button_layout.addWidget(self.graph_parallel_btn)
        self.graph_exposure = _spin(-8.0, 8.0, 0.05)
        self.graph_contrast = _spin(0.01, 8.0, 0.05)
        self.graph_saturation = _spin(0.0, 8.0, 0.05)
        self.graph_mix = _spin(0.0, 1.0, 0.05)
        for field, box in (
            ("exposure_ev", self.graph_exposure),
            ("contrast", self.graph_contrast),
            ("saturation", self.graph_saturation),
        ):
            box.valueChanged.connect(lambda value, f=field: self._emit_graph_node(f, value))
        self.graph_mix.valueChanged.connect(lambda value: self._emit_graph_node("mix", value))
        node_form.addRow(self.graph_enabled)
        node_form.addRow(self.graph_list)
        node_form.addRow(node_buttons)
        node_form.addRow("曝光 (EV)", self.graph_exposure)
        node_form.addRow("对比度", self.graph_contrast)
        node_form.addRow("饱和度", self.graph_saturation)
        node_form.addRow("节点混合", self.graph_mix)
        self.graph_lut_enabled = QCheckBox("节点 LUT")
        self.graph_lut_slot = QComboBox()
        self.graph_lut_slot.addItems(["个人 LUT", "风格 LUT"])
        self.graph_lut_intensity = _spin(0.0, 1.0, 0.05)
        self.graph_lut_enabled.toggled.connect(
            lambda checked: self._emit_graph_node("lut_enabled", bool(checked))
        )
        self.graph_lut_slot.currentIndexChanged.connect(
            lambda index: self._emit_graph_node("lut_slot", int(index))
        )
        self.graph_lut_intensity.valueChanged.connect(
            lambda value: self._emit_graph_node("lut_intensity", float(value))
        )
        node_form.addRow(self.graph_lut_enabled)
        node_form.addRow("LUT 槽", self.graph_lut_slot)
        node_form.addRow("LUT 强度", self.graph_lut_intensity)
        self.graph_secondary_enabled = QCheckBox("节点二级（中心窗口）")
        self.graph_secondary_exposure = _spin(-4.0, 4.0, 0.05, 2)
        self.graph_secondary_saturation = _spin(0.0, 4.0, 0.05, 2)
        self.graph_secondary_enabled.toggled.connect(self._emit_graph_secondary_enabled)
        self.graph_secondary_exposure.valueChanged.connect(
            lambda value: self._emit_graph_secondary_adjust("exposure_ev", float(value))
        )
        self.graph_secondary_saturation.valueChanged.connect(
            lambda value: self._emit_graph_secondary_adjust("saturation", float(value))
        )
        node_form.addRow(self.graph_secondary_enabled)
        node_form.addRow("二级曝光", self.graph_secondary_exposure)
        node_form.addRow("二级饱和", self.graph_secondary_saturation)
        self.graph_secondary_edit_btn = QPushButton("编辑窗口 / mask…")
        self.graph_secondary_edit_btn.clicked.connect(
            self.graph_secondary_edit_requested.emit
        )
        node_form.addRow(self.graph_secondary_edit_btn)
        self._graph_nodes = {}
        self.tabs.addTab(node_page, "节点")

        # HDR 六区
        hdr_page = QWidget()
        hdr_form = QFormLayout(hdr_page)
        self.hdr_enabled = QCheckBox("启用 HDR 六区")
        self.hdr_protect = QCheckBox("输出保护")
        self.hdr_peak = _spin(100.0, 4000.0, 50.0, 0)
        self.hdr_enabled.toggled.connect(lambda checked: self._emit_hdr("enabled", bool(checked)))
        self.hdr_protect.toggled.connect(lambda checked: self._emit_hdr("protect", bool(checked)))
        self.hdr_peak.valueChanged.connect(lambda value: self._emit_hdr("peak_nits", float(value)))
        hdr_form.addRow(self.hdr_enabled)
        hdr_form.addRow("峰值亮度 nits", self.hdr_peak)
        hdr_form.addRow(self.hdr_protect)
        self.hdr_zone_spins = []
        for index, label in enumerate(("Black", "Dark", "Shadow", "Light", "Highlight", "Specular")):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            exposure = _spin(-4.0, 4.0, 0.05, 2)
            saturation = _spin(0.0, 4.0, 0.05, 2)
            row_layout.addWidget(QLabel("EV"))
            row_layout.addWidget(exposure, 1)
            row_layout.addWidget(QLabel("Sat"))
            row_layout.addWidget(saturation, 1)
            exposure.valueChanged.connect(
                lambda value, i=index: self._emit_hdr_zone(i, "exposure", float(value))
            )
            saturation.valueChanged.connect(
                lambda value, i=index: self._emit_hdr_zone(i, "saturation", float(value))
            )
            hdr_form.addRow(label, row)
            self.hdr_zone_spins.append({"exposure": exposure, "saturation": saturation})
        self.tabs.addTab(hdr_page, "HDR")

        # Hue 曲线
        huecurve_page = QWidget()
        huecurve_form = QFormLayout(huecurve_page)
        self.hue_curve_enabled = QCheckBox("启用 Hue 曲线")
        self.hue_curve_enabled.toggled.connect(self._emit_hue_curve_enabled)
        huecurve_form.addRow(self.hue_curve_enabled)
        self.hue_curve_spins = []
        for index, angle in enumerate((0, 90, 180, 270, 360)):
            spin = _spin(-180.0, 180.0, 1.0, 0)
            spin.setSuffix("°")
            spin.valueChanged.connect(
                lambda value, i=index: self._emit_hue_curve_shift(i, float(value))
            )
            huecurve_form.addRow(f"{angle}° 偏移", spin)
            self.hue_curve_spins.append(spin)
        self.tabs.addTab(huecurve_page, "Hue 曲线")

        # Chroma-Luma 4×4
        chroma_page = QWidget()
        chroma_form = QFormLayout(chroma_page)
        self.chroma_luma_enabled = QCheckBox("启用 Chroma-Luma")
        self.chroma_luma_enabled.toggled.connect(self._emit_chroma_luma_enabled)
        self.chroma_component = QComboBox()
        self.chroma_component.addItems(["Cb", "Cr", "Luma"])
        self.chroma_component.currentIndexChanged.connect(self._load_chroma_component)
        self._chroma_values = {
            "cb": [0.0] * 16,
            "cr": [0.0] * 16,
            "luma": [0.0] * 16,
        }
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        self.chroma_spins = []
        for index in range(16):
            spin = _spin(-0.25, 0.25, 0.005, 3)
            spin.valueChanged.connect(
                lambda value, i=index: self._emit_chroma_value(i, float(value))
            )
            grid.addWidget(spin, index // 4, index % 4)
            self.chroma_spins.append(spin)
        chroma_form.addRow(self.chroma_luma_enabled)
        chroma_form.addRow("分量", self.chroma_component)
        chroma_form.addRow(grid_widget)
        self.tabs.addTab(chroma_page, "Chroma-Luma")

        # ColorWarper
        warper_page = QWidget()
        warper_form = QFormLayout(warper_page)
        self.warper_enabled = QCheckBox("启用 ColorWarper")
        self.warper_enabled.toggled.connect(self._emit_warper_enabled)
        self.warper_amount = _spin(0.0, 1.0, 0.05)
        self.warper_amount.valueChanged.connect(self._emit_warper_amount)
        self.warper_ring = QComboBox()
        self.warper_ring.addItems(["低饱和环", "中饱和环", "高饱和环"])
        self.warper_ring.setToolTip("低/中/高饱和环分别覆盖约 0–0.4 / 0.4–0.7 / 0.7–1.0 的饱和度")
        self.warper_anchor = QComboBox()
        for index, hue in enumerate((0, 60, 120, 180, 240, 300)):
            self.warper_anchor.addItem(f"{hue}° 锚点")
        self.warper_shift = _spin(-60.0, 60.0, 1.0, 1)
        self.warper_scale = _spin(0.0, 2.0, 0.05, 2)
        self.warper_shift.valueChanged.connect(
            lambda value: self._emit_warper_anchor("hue_shift", float(value))
        )
        self.warper_scale.valueChanged.connect(
            lambda value: self._emit_warper_anchor("sat_scale", float(value))
        )
        self.warper_ring.currentIndexChanged.connect(self._load_warper_anchor)
        self.warper_anchor.currentIndexChanged.connect(self._load_warper_anchor)
        warper_form.addRow(self.warper_enabled)
        warper_form.addRow("混合", self.warper_amount)
        warper_form.addRow("环", self.warper_ring)
        warper_form.addRow("色相锚点", self.warper_anchor)
        warper_form.addRow("色相偏移°", self.warper_shift)
        warper_form.addRow("饱和缩放", self.warper_scale)
        self._warper = None
        self.tabs.addTab(warper_page, "ColorWarper")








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
        self.style_lut_enabled = QCheckBox("启用风格 LUT")
        self.style_lut_enabled.setObjectName("chkStyleLutEnabled")
        self.style_lut_intensity = _spin(0.0, 1.0, 0.05)
        self.style_lut_intensity.setObjectName("spinStyleLutIntensity")
        self.style_lut_enabled.toggled.connect(self._emit_style_lut)
        self.style_lut_intensity.valueChanged.connect(self._emit_style_lut)
        lut_form.addRow(self.style_lut_enabled)
        lut_form.addRow("风格强度", self.style_lut_intensity)
        self.lut_domain_min = QLineEdit("0,0,0")
        self.lut_domain_max = QLineEdit("1,1,1")
        self.style_domain_min = QLineEdit("0,0,0")
        self.style_domain_max = QLineEdit("1,1,1")
        domain_row = QWidget()
        domain_layout = QHBoxLayout(domain_row)
        domain_layout.setContentsMargins(0, 0, 0, 0)
        domain_layout.addWidget(self.lut_domain_min)
        domain_layout.addWidget(self.lut_domain_max)
        style_domain_row = QWidget()
        style_domain_layout = QHBoxLayout(style_domain_row)
        style_domain_layout.setContentsMargins(0, 0, 0, 0)
        style_domain_layout.addWidget(self.style_domain_min)
        style_domain_layout.addWidget(self.style_domain_max)
        lut_form.addRow("个人域 min/max", domain_row)
        lut_form.addRow("风格域 min/max", style_domain_row)
        for widget in (self.lut_domain_min, self.lut_domain_max, self.style_domain_min, self.style_domain_max):
            widget.editingFinished.connect(self._emit_lut_domain)
            widget.setToolTip("逗号分隔的 3 个 0..1 数值")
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

    def _parse_domain(self, widget, fallback):
        try:
            values = [float(item.strip()) for item in widget.text().split(",")]
        except ValueError:
            widget.setText(",".join(f"{value:g}" for value in fallback))
            return fallback
        if len(values) != 3:
            widget.setText(",".join(f"{value:g}" for value in fallback))
            return fallback
        return values

    def _emit_lut_domain(self) -> None:
        if self._syncing:
            return
        personal = (
            self._parse_domain(self.lut_domain_min, [0.0, 0.0, 0.0]),
            self._parse_domain(self.lut_domain_max, [1.0, 1.0, 1.0]),
        )
        style = (
            self._parse_domain(self.style_domain_min, [0.0, 0.0, 0.0]),
            self._parse_domain(self.style_domain_max, [1.0, 1.0, 1.0]),
        )
        self.lut_domain_changed.emit("personal", {"min": personal[0], "max": personal[1]})
        self.lut_domain_changed.emit("style", {"min": style[0], "max": style[1]})

    def _emit_style_lut(self, _value=None) -> None:
        if self._syncing:
            return
        self.style_lut_changed.emit(
            self.style_lut_enabled.isChecked(), float(self.style_lut_intensity.value())
        )

    def _emit_lut(self, _checked: bool = False) -> None:
        if self._syncing:
            return
        self.lut_changed.emit(self.lut_enabled.isChecked(), float(self.lut_intensity.value()))






    def _load_warper_anchor(self, _index: int = 0) -> None:
        if self._syncing or not self._warper:
            return
        ring = self._warper["rings"][self.warper_ring.currentIndex()]
        anchor = self.warper_anchor.currentIndex()
        previous = self._syncing
        self._syncing = True
        try:
            self.warper_shift.setValue(float(ring["hue_shift"][anchor]))
            self.warper_scale.setValue(float(ring["sat_scale"][anchor]))
        finally:
            self._syncing = previous

    def _emit_warper_anchor(self, field: str, value: float) -> None:
        if self._syncing or not self._warper:
            return
        ring = self.warper_ring.currentIndex()
        anchor = self.warper_anchor.currentIndex()
        self._warper["rings"][ring][field][anchor] = value
        self.warper_anchor_changed.emit(ring, anchor, field, value)

    def _chroma_key(self) -> str:
        return ("cb", "cr", "luma")[self.chroma_component.currentIndex()]

    def _load_chroma_component(self, _index: int = 0) -> None:
        if self._syncing:
            return
        previous = self._syncing
        self._syncing = True
        try:
            values = self._chroma_values[self._chroma_key()]
            for index, spin in enumerate(self.chroma_spins):
                spin.setValue(float(values[index]))
        finally:
            self._syncing = previous

    def _emit_chroma_value(self, index: int, value: float) -> None:
        if self._syncing:
            return
        self._chroma_values[self._chroma_key()][index] = value
        self.chroma_luma_value_changed.emit(self._chroma_key(), index, value)



    def _emit_hue_curve_shift(self, index: int, value: float) -> None:
        if not self._syncing:
            self.hue_curve_shift_changed.emit(int(index), float(value))

    def _emit_hue_sector_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.hue_sector_enabled_changed.emit(bool(enabled))

    def _emit_graph_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.graph_enabled_changed.emit(bool(enabled))

    def _emit_graph_secondary_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.graph_node_secondary_toggled.emit(bool(enabled))

    def _emit_graph_secondary_adjust(self, field: str, value: float) -> None:
        if not self._syncing:
            self.graph_node_secondary_adjust.emit(field, float(value))

    def _emit_hue_curve_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.hue_curve_enabled_changed.emit(bool(enabled))

    def _emit_chroma_luma_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.chroma_luma_enabled_changed.emit(bool(enabled))

    def _emit_warper_enabled(self, enabled: bool) -> None:
        if not self._syncing:
            self.warper_enabled_changed.emit(bool(enabled))

    def _emit_warper_amount(self, amount: float) -> None:
        if not self._syncing:
            self.warper_amount_changed.emit(float(amount))

    def _emit_hdr_zone(self, index: int, field: str, value: float) -> None:
        if not self._syncing:
            self.hdr_zone_changed.emit(int(index), field, float(value))

    def _emit_hdr(self, field: str, value) -> None:
        if not self._syncing:
            self.hdr_changed.emit(field, value)

    def _on_graph_node_selected(self, row: int) -> None:
        item = self.graph_list.item(row)
        if item is None:
            return
        node = self._graph_nodes.get(item.data(Qt.ItemDataRole.UserRole))
        if node is None:
            return
        is_grade = node["type"] == 1
        is_mix = node["type"] == 2
        self.graph_remove_btn.setEnabled(bool(self._graph_editable) and is_grade)
        previous = self._syncing
        self._syncing = True
        try:
            self.graph_exposure.setEnabled(is_grade)
            self.graph_contrast.setEnabled(is_grade)
            self.graph_saturation.setEnabled(is_grade)
            self.graph_mix.setEnabled(is_grade or is_mix)
            self.graph_lut_enabled.setEnabled(is_grade)
            self.graph_lut_slot.setEnabled(is_grade)
            self.graph_lut_intensity.setEnabled(is_grade)
            self.graph_secondary_enabled.setEnabled(is_grade)
            self.graph_secondary_exposure.setEnabled(is_grade)
            self.graph_secondary_saturation.setEnabled(is_grade)
            self.graph_secondary_edit_btn.setEnabled(is_grade)
            if is_grade:
                self.graph_exposure.setValue(float(node["grade"].get("exposure_ev", 0.0)))
                self.graph_contrast.setValue(float(node["grade"].get("contrast", 1.0)))
                self.graph_saturation.setValue(float(node["grade"].get("saturation", 1.0)))
                lut_spec = node["grade"].get(
                    "lut", {"enabled": False, "slot": 0, "intensity": 1.0}
                )
                self.graph_lut_enabled.setChecked(bool(lut_spec["enabled"]))
                self.graph_lut_slot.setCurrentIndex(int(lut_spec["slot"]))
                self.graph_lut_intensity.setValue(float(lut_spec["intensity"]))
                layer = node["grade"].get("secondary")
                self.graph_secondary_enabled.setChecked(bool(layer and layer["enabled"]))
                self.graph_secondary_exposure.setValue(
                    float(layer["adjust"]["exposure_ev"]) if layer else 0.0
                )
                self.graph_secondary_saturation.setValue(
                    float(layer["adjust"]["saturation"]) if layer else 1.0
                )
            self.graph_mix.setValue(float(node["mix"]))
        finally:
            self._syncing = previous

    def _on_graph_remove(self) -> None:
        item = self.graph_list.currentItem()
        if item is not None:
            self.graph_node_removed.emit(int(item.data(Qt.ItemDataRole.UserRole)))

    def _emit_graph_node(self, field: str, value: float) -> None:
        if self._syncing:
            return
        item = self.graph_list.currentItem()
        if item is not None:
            if field == "lut_enabled":
                payload = bool(value)
            elif field == "lut_slot":
                payload = int(value)
            else:
                payload = float(value)
            self.graph_node_changed.emit(
                int(item.data(Qt.ItemDataRole.UserRole)), field, payload
            )

    def _on_hue_sector_selected(self, index: int) -> None:
        if self._syncing or index < 0:
            return
        self._load_hue_sector(index)

    def _load_hue_sector(self, index: int) -> None:
        previous = self._syncing
        self._syncing = True
        try:
            self.hue_shift.setValue(float(self._hue_sectors["hue_shift"][index]))
            self.hue_sat.setValue(float(self._hue_sectors["saturation"][index]))
            self.hue_luma.setValue(float(self._hue_sectors["luma"][index]))
        finally:
            self._syncing = previous

    def _emit_hue_sector(self, field: str, value: float) -> None:
        if self._syncing:
            return
        index = self.hue_sector_combo.currentIndex()
        self._hue_sectors[field][index] = float(value)
        self.hue_sector_changed.emit(field, index, float(value))

    def _emit_level(self, channel: str, field: str, value: float) -> None:
        if not self._syncing:
            self.levels_changed.emit(channel, field, float(value))

    def _emit_split(self, field: str, value) -> None:
        if not self._syncing:
            self.split_changed.emit(field, value)

    def _emit_mono(self, field: str, value) -> None:
        if not self._syncing:
            self.mono_changed.emit(field, value)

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
            for channel, boxes in self.levels_boxes.items():
                for field, box in boxes.items():
                    box.setValue(float(state["levels"][channel][field]))
            self.split_enabled.setChecked(bool(state["split_tone"]["enabled"]))
            self.split_shadow_hue.setValue(float(state["split_tone"]["shadow_hue"]))
            self.split_shadow_strength.setValue(float(state["split_tone"]["shadow_strength"]))
            self.split_highlight_hue.setValue(float(state["split_tone"]["highlight_hue"]))
            self.split_highlight_strength.setValue(float(state["split_tone"]["highlight_strength"]))
            self.split_balance.setValue(float(state["split_tone"]["balance"]))
            self.mono_enabled.setChecked(bool(state["monochrome"]["enabled"]))
            self.mono_amount.setValue(float(state["monochrome"]["amount"]))
            self._hue_sectors = dict(state["hue_sectors"])
            self._hue_sectors["hue_shift"] = list(state["hue_sectors"]["hue_shift"])
            self._hue_sectors["saturation"] = list(state["hue_sectors"]["saturation"])
            self._hue_sectors["luma"] = list(state["hue_sectors"]["luma"])
            self.hue_sectors_enabled.setChecked(bool(state["hue_sectors"]["enabled"]))
            self._load_hue_sector(self.hue_sector_combo.currentIndex())
            self.warper_enabled.setChecked(bool(state["color_warper"]["enabled"]))
            self.warper_amount.setValue(float(state["color_warper"]["amount"]))
            self._warper = state["color_warper"]
            self._load_warper_anchor()
            self.chroma_luma_enabled.setChecked(bool(state["chroma_luma"]["enabled"]))
            self._chroma_values = {
                key: list(state["chroma_luma"][key]) for key in ("cb", "cr", "luma")
            }
            self._load_chroma_component()
            self.hue_curve_enabled.setChecked(bool(state["hue_curve"]["enabled"]))
            for index, spin in enumerate(self.hue_curve_spins):
                spin.setValue(float(state["hue_curve"]["shifts"][index]))
            self.hdr_enabled.setChecked(bool(state["hdr_zones"]["enabled"]))
            self.hdr_protect.setChecked(bool(state["hdr_zones"]["protect"]))
            self.hdr_peak.setValue(float(state["hdr_zones"]["peak_nits"]))
            for index, spins in enumerate(self.hdr_zone_spins):
                spins["exposure"].setValue(float(state["hdr_zones"]["exposure"][index]))
                spins["saturation"].setValue(float(state["hdr_zones"]["saturation"][index]))
            self.graph_enabled.setChecked(bool(state["graph"]["enabled"]))
            has_mix = any(node["type"] == 2 for node in state["graph"]["nodes"])
            self._graph_editable = editable
            self.graph_add_btn.setEnabled(editable)
            self.graph_branch_combo.setVisible(has_mix)
            self.graph_parallel_btn.setEnabled(editable and not has_mix)
            self.graph_remove_btn.setEnabled(False)
            self._graph_nodes = {node["id"]: node for node in state["graph"]["nodes"]}
            self.graph_list.blockSignals(True)
            self.graph_list.clear()
            prefix = {0: "输入", 1: "", 2: "并行混合 · ", 5: "输出"}
            for node in state["graph"]["nodes"]:
                label = prefix[node["type"]] + (node["name"] if node["type"] == 1 else "")
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, node["id"])
                self.graph_list.addItem(item)
            self.graph_list.blockSignals(False)
            if self.graph_list.count() > 0:
                grade_row = next(
                    (index for index, node in enumerate(state["graph"]["nodes"]) if node["type"] == 1),
                    0,
                )
                self.graph_list.setCurrentRow(grade_row)
                self._on_graph_node_selected(grade_row)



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
            self.style_lut_enabled.setChecked(bool(state["style_lut"]["enabled"]))
            self.style_lut_intensity.setValue(float(state["style_lut"]["intensity"]))
            self.lut_domain_min.setText(",".join(f"{v:g}" for v in state["lut"]["domain_min"]))
            self.lut_domain_max.setText(",".join(f"{v:g}" for v in state["lut"]["domain_max"]))
            self.style_domain_min.setText(",".join(f"{v:g}" for v in state["style_lut"]["domain_min"]))
            self.style_domain_max.setText(",".join(f"{v:g}" for v in state["style_lut"]["domain_max"]))
            widgets = [
                self.wheels,
                self.curves,
                self.secondaries,
                self.split_enabled,
                self.split_shadow_hue,
                self.split_shadow_strength,
                self.split_highlight_hue,
                self.split_highlight_strength,
                self.split_balance,
                self.mono_enabled,
                self.mono_amount,
                self.hue_sectors_enabled,
                self.hue_sector_combo,
                self.hue_shift,
                self.hue_sat,
                self.hue_luma,
                self.graph_enabled,
                self.graph_list,
                self.graph_add_btn,
                self.graph_branch_combo,
                self.graph_remove_btn,
                self.graph_parallel_btn,
                self.graph_exposure,
                self.graph_contrast,
                self.graph_saturation,
                self.graph_mix,
                self.graph_lut_enabled,
                self.graph_lut_slot,
                self.graph_lut_intensity,
                self.graph_secondary_enabled,
                self.graph_secondary_exposure,
                self.graph_secondary_saturation,
                self.graph_secondary_edit_btn,
                self.warper_enabled,
                self.warper_amount,
                self.warper_ring,
                self.warper_anchor,
                self.warper_shift,
                self.warper_scale,
                self.chroma_luma_enabled,
                self.chroma_component,
                *self.chroma_spins,
                self.hue_curve_enabled,
                *self.hue_curve_spins,
                self.hdr_enabled,
                self.hdr_protect,
                self.hdr_peak,
                *[spin for row in self.hdr_zone_spins for spin in row.values()],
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
                self.style_lut_enabled,
                self.style_lut_intensity,
                self.lut_domain_min,
                self.lut_domain_max,
                self.style_domain_min,
                self.style_domain_max,
                self.reset_btn,
                self.commit_btn,
            ]
            for widget in widgets:
                widget.setEnabled(editable)
            self.hdr_peak.setEnabled(False)
            self.hdr_peak.setToolTip("预留参数，当前未接入渲染")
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
                f"reason={grade_vm['obs_commit_reason']}\n"
                "OBS 只能承载 3D LUT：含启用的空间窗口/节点窗口时不能推送。"
            )
            self.setVisible(editable)
        finally:
            self._syncing = False


def grade_commit_hash(grade_vm: dict) -> str:
    return str(grade_vm["content_hash"])
