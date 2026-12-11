"""本地静帧调色预览：原图/调色、分屏、示波器、LUT、吸管与窗口框选。"""

from __future__ import annotations

import colorsys
import json
import shutil
import tempfile
import time
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from yx_cwb_s2.grade_plan import GradePlan, compile_grade_plan

from .grade_lut import DEFAULT_GRID, bake_grade_lut, read_cube, write_cube
from .obs_push import ObsPushError, detect_obs_port, probe_obs, push_lut_to_obs
from .grade_render import (
    array_to_qimage,
    luma_histogram,
    preview_scale,
    qimage_to_array,
    render_qimage,
    secondary_mask,
)
from .scopes import (
    false_color_image,
    parade_image,
    vectorscope_image,
    waveform_image,
)


class HistogramView(QWidget):
    """Luminance histogram scope for the current preview frame."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gradeHistogram")
        self._values = None

    def values(self):
        return self._values

    def set_values(self, values) -> None:
        self._values = values
        self.update()

    def reset(self) -> None:
        self._values = None
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#121316"))
        if self._values is None or len(self._values) == 0:
            painter.setPen(QColor("#5d636b"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "亮度直方图")
            painter.end()
            return
        width = self.width()
        height = self.height()
        bar_width = width / len(self._values)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#5aa0ff"))
        for index, value in enumerate(self._values):
            bar_height = max(0.0, float(value)) * (height - 4)
            painter.drawRect(
                QRectF(index * bar_width, height - bar_height, max(1.0, bar_width), bar_height)
            )
        painter.end()


class BatchWorker(QThread):
    progress = Signal(int, int)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, preview, files: list[Path], output_dir: Path, parent=None) -> None:
        super().__init__(parent)
        self._preview = preview
        self._files = files
        self._output_dir = output_dir

    def run(self) -> None:  # noqa: D102 - QThread override
        try:
            written = self._preview.batch_render(
                self._files, self._output_dir, on_progress=self.progress.emit
            )
            self.completed.emit(written)
        except Exception as error:
            self.failed.emit(str(error))


class ObsListWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, params: dict, parent=None) -> None:
        super().__init__(parent)
        self._params = params

    def run(self) -> None:  # noqa: D102 - QThread override
        try:
            params = dict(self._params)
            auto = bool(params.pop("auto", False))
            if auto:
                found = detect_obs_port(
                    host=params["host"], password=params["password"], timeout=1.5
                )
                result = found["probe"]
                if result is None:
                    raise ObsPushError(
                        found.get("error")
                        or f"检测到 OBS（端口 {found['port']}），请填写 WebSocket 密码"
                    )
                result["detected_port"] = found["port"]
            else:
                result = probe_obs(**params)
                result["detected_port"] = int(params["port"])
            self.completed.emit(result)
        except Exception as error:
            self.failed.emit(str(error))


class ObsPushWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, preview, params: dict, parent=None) -> None:
        super().__init__(parent)
        self._preview = preview
        self._params = params

    def run(self) -> None:  # noqa: D102 - QThread override
        try:
            self.completed.emit(self._preview.push_to_obs(**self._params))
        except Exception as error:
            self.failed.emit(str(error))


class GradeImagePreview(QWidget):
    """加载一张图片，显示原图或调色结果，并导出调色 PNG/.cube。"""

    status_changed = Signal(str)
    lut_loaded = Signal(str, str, int)
    style_lut_loaded = Signal(str, str, int)
    picked_hsl = Signal(float, float, float)
    window_dragged = Signal(float, float, float, float)

    MAX_PREVIEW_EDGE = 720

    def __init__(self, parent: QWidget | None = None, settings: QSettings | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gradeImagePreview")
        self._settings = (
            settings
            if settings is not None
            else QSettings("YXColorWorkbench", "GradePreview")
        )
        self._source: QImage | None = None
        self._state: dict | None = None
        self._plan: GradePlan | None = None
        self._mode = "raw"
        self._shown: QImage | None = None
        self._shown_array = None
        self._last_render_ms = 0.0
        self._lut_data = None
        self._style_lut_data = None
        self._pick_mode = False
        self._mask_view = False
        self._node_mask_layer = None
        self._window_edit = False
        self._drag_start = None
        self._drag_current = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        image_column = QVBoxLayout()
        image_column.setSpacing(6)
        self.image_label = QLabel("加载一张图片开始调色\n（不连接 OBS / 相机）")
        self.image_label.setObjectName("gradePreviewImage")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(480, 290)
        self.image_label.setScaledContents(False)
        image_column.addWidget(self.image_label, 1)

        scope_row = QHBoxLayout()
        scope_row.addWidget(QLabel("示波器"))
        self.scope_mode = QComboBox()
        self.scope_mode.setObjectName("scopeMode")
        self.scope_mode.addItem("直方图", "histogram")
        self.scope_mode.addItem("波形", "waveform")
        self.scope_mode.addItem("矢量", "vectorscope")
        self.scope_mode.addItem("RGB 波形", "parade")
        self.scope_mode.addItem("伪色", "falsecolor")
        self.scope_mode.currentIndexChanged.connect(self._update_scope)
        self.split_compare = QCheckBox("分屏对比")
        self.split_compare.setObjectName("chkSplitCompare")
        self.split_compare.setToolTip("左半边原图、右半边调色")
        self.split_compare.toggled.connect(self._schedule)
        scope_row.addWidget(self.scope_mode)
        scope_row.addWidget(self.split_compare)
        scope_row.addStretch(1)
        image_column.addLayout(scope_row)

        self.scope_stack = QStackedWidget()
        self.scope_stack.setObjectName("scopeStack")
        self.scope_stack.setMinimumHeight(84)
        self.scope_stack.setMaximumHeight(110)
        self.histogram = HistogramView()
        self.waveform_view = QLabel("波形")
        self.waveform_view.setObjectName("waveformView")
        self.waveform_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.parade_view = QLabel("RGB 波形")
        self.parade_view.setObjectName("paradeView")
        self.parade_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.false_view = QLabel("伪色")
        self.false_view.setObjectName("falseColorView")
        self.false_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vector_view = QLabel("矢量")
        self.vector_view.setObjectName("vectorscopeView")
        self.vector_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scope_stack.addWidget(self.histogram)
        self.scope_stack.addWidget(self.waveform_view)
        self.scope_stack.addWidget(self.vector_view)
        self.scope_stack.addWidget(self.parade_view)
        self.scope_stack.addWidget(self.false_view)
        image_column.addWidget(self.scope_stack)
        layout.addLayout(image_column, 3)

        controls = QVBoxLayout()
        controls.setSpacing(8)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("显示"))
        self.mode_combo = QComboBox()
        self.mode_combo.setObjectName("gradePreviewMode")
        self.mode_combo.addItem("原图", "raw")
        self.mode_combo.addItem("调色", "graded")
        self.mode_combo.currentIndexChanged.connect(self._on_mode_index)
        mode_row.addWidget(self.mode_combo)
        mode_row.addStretch(1)
        controls.addLayout(mode_row)

        self.load_btn = QPushButton("加载图片…")
        self.load_btn.setObjectName("btnGradePreviewLoad")
        self.load_btn.clicked.connect(self._on_load_clicked)
        self.export_btn = QPushButton("导出调色 PNG…")
        self.export_btn.setObjectName("btnGradePreviewExport")
        self.export_btn.clicked.connect(self._on_export_clicked)
        self.compare_btn = QPushButton("导出对比 PNG…")
        self.compare_btn.setObjectName("btnGradePreviewExportCompare")
        self.compare_btn.setToolTip("全分辨率并排导出：左原图、右调色")
        self.compare_btn.clicked.connect(self._on_export_compare_clicked)
        self.batch_btn = QPushButton("批量调色…")
        self.batch_btn.setObjectName("btnGradeBatch")
        self.batch_btn.setToolTip("把当前调色套用到多张图片并导出 PNG")
        self.batch_btn.clicked.connect(self._on_batch_clicked)
        self.import_lut_btn = QPushButton("导入 .cube…")
        self.import_lut_btn.setObjectName("btnGradePreviewImportLut")
        self.import_lut_btn.setToolTip("载入 3D .cube，并写入 grade_state 的 LUT 引用")
        self.import_lut_btn.clicked.connect(self._on_import_lut_clicked)
        self.import_style_lut_btn = QPushButton("导入风格 .cube…")
        self.import_style_lut_btn.setObjectName("btnGradePreviewImportStyleLut")
        self.import_style_lut_btn.setToolTip("载入第二个风格 LUT，与个人 LUT 串联")
        self.import_style_lut_btn.clicked.connect(self._on_import_style_lut_clicked)
        self.export_lut_btn = QPushButton("导出 .cube…")
        self.export_lut_btn.setObjectName("btnGradePreviewExportLut")
        self.export_lut_btn.setToolTip("把当前调色烘焙为 33³ .cube，供 OBS/其他工具使用")
        self.export_lut_btn.clicked.connect(self._on_export_lut_clicked)
        self.hold_btn = QPushButton("按住看原图")
        self.hold_btn.setObjectName("btnHoldCompare")
        self.hold_btn.setToolTip("按住临时显示原图，松开回到调色")
        self.hold_btn.pressed.connect(self._on_hold_pressed)
        self.hold_btn.released.connect(self._on_hold_released)
        self._hold_mode = None
        for button in (
            self.load_btn,
            self.export_btn,
            self.compare_btn,
            self.batch_btn,
            self.import_lut_btn,
            self.import_style_lut_btn,
            self.export_lut_btn,
            self.hold_btn,
        ):
            controls.addWidget(button)

        self.obs_group = QGroupBox("推送到 OBS")
        obs_form = QFormLayout(self.obs_group)
        address_row = QWidget()
        address_layout = QHBoxLayout(address_row)
        address_layout.setContentsMargins(0, 0, 0, 0)
        self.obs_host = QLineEdit("127.0.0.1")
        self.obs_host.setObjectName("obsHost")
        self.obs_port = QSpinBox()
        self.obs_port.setObjectName("obsPort")
        self.obs_port.setRange(1, 65535)
        self.obs_port.setValue(4455)
        self.obs_auto = QCheckBox("自动")
        self.obs_auto.setObjectName("chkObsAutoPort")
        self.obs_auto.setChecked(True)
        self.obs_auto.setToolTip("优先读取 OBS 配置端口，再扫描 4455–4461")
        address_layout.addWidget(self.obs_host, 2)
        address_layout.addWidget(QLabel(":"))
        address_layout.addWidget(self.obs_port, 1)
        address_layout.addWidget(self.obs_auto)
        self.obs_password = QLineEdit()
        self.obs_password.setObjectName("obsPassword")
        self.obs_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.obs_password.setPlaceholderText("WebSocket 密码（无则留空）")
        self.obs_target = QComboBox()
        self.obs_target.setObjectName("obsTarget")
        self.obs_target.addItem("（点“刷新 OBS 源”读取）", None)
        self.obs_refresh_btn = QPushButton("连接 / 刷新 OBS")
        self.obs_status = QLabel("OBS：未连接")
        self.obs_status.setObjectName("obsStatus")
        self.obs_push_btn = QPushButton("推送到 OBS")
        self.obs_push_btn.setObjectName("btnPushToObs")
        self.obs_push_btn.setToolTip(
            "烘焙当前调色为 65³ LUT，并写入 OBS 的“应用 LUT”滤镜；含启用的空间窗口时不能推送"
        )
        self.obs_push_btn.clicked.connect(self._on_obs_push_clicked)
        self.obs_auto_push = QCheckBox("自动推送")
        self.obs_auto_push.setObjectName("chkObsAutoPush")
        self.obs_auto_push.setToolTip("改参数后 350ms 自动把 33³ LUT 推给 OBS")
        self.obs_auto_push.toggled.connect(self._on_auto_push_toggled)
        obs_form.addRow("地址", address_row)
        obs_form.addRow("密码", self.obs_password)
        target_row = QWidget()
        target_layout = QHBoxLayout(target_row)
        target_layout.setContentsMargins(0, 0, 0, 0)
        target_layout.addWidget(self.obs_target, 2)
        target_layout.addWidget(self.obs_refresh_btn, 1)
        obs_form.addRow("目标", target_row)
        obs_form.addRow("状态", self.obs_status)
        auto_row = QWidget()
        auto_layout = QHBoxLayout(auto_row)
        auto_layout.setContentsMargins(0, 0, 0, 0)
        auto_layout.addWidget(self.obs_push_btn, 2)
        auto_layout.addWidget(self.obs_auto_push, 1)
        obs_form.addRow(auto_row)
        controls.addWidget(self.obs_group)
        self._obs_worker = None
        self._obs_list_worker = None
        self._batch_worker = None
        self.last_export_record = None
        self._obs_connected = False
        self._auto_push_timer = QTimer(self)
        self._auto_push_timer.setSingleShot(True)
        self._auto_push_timer.setInterval(350)
        self._auto_push_timer.timeout.connect(self._auto_push_now)
        self.obs_refresh_btn.clicked.connect(self._on_obs_refresh_clicked)
        self.obs_target.currentIndexChanged.connect(self._on_obs_target_changed)
        self._load_obs_settings()

        self.status = QLabel("尚无图片")
        self.status.setObjectName("gradePreviewStatus")
        self.status.setWordWrap(True)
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

    @property
    def grade_plan(self) -> GradePlan | None:
        return self._plan

    def shown_image(self) -> QImage | None:
        return self._shown

    @property
    def window_edit(self) -> bool:
        return self._window_edit

    def load_image(self, path: str | Path) -> bool:
        image = QImage(str(path))
        if image.isNull():
            raise ValueError(f"无法加载图片：{path}")
        self._source = image
        self._schedule()
        return True

    def clear(self) -> None:
        self._source = None
        self._shown = None
        self._shown_array = None
        self.histogram.reset()
        self.image_label.setPixmap(QPixmap())
        self.image_label.setText("加载一张图片开始调色\n（不连接 OBS / 相机）")
        self._set_status("尚无图片")

    def set_mode(self, mode: str) -> None:
        if mode not in ("raw", "graded") or mode == self._mode:
            return
        self._mode = mode
        index = self.mode_combo.findData(mode)
        if index >= 0 and index != self.mode_combo.currentIndex():
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentIndex(index)
            self.mode_combo.blockSignals(False)
        self._schedule()

    def set_grade_state(self, state: dict | None) -> None:
        if state is not None and self._state is not None and state == self._state:
            return
        if state is None:
            self._state = None
            self._plan = None
        else:
            plan = compile_grade_plan(state)
            self._state = plan.render_state
            self._plan = plan
        self._schedule()
        self._maybe_auto_push()

    def _on_hold_pressed(self) -> None:
        if self._source is None or self._mode != "graded":
            return
        self._hold_mode = "graded"
        self.set_mode("raw")

    def _on_hold_released(self) -> None:
        if self._hold_mode == "graded":
            self.set_mode("graded")
        self._hold_mode = None

    def push_to_obs(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 4455,
        password: str = "",
        source: str = "",
        filter: str = "",
        size: int = 65,
    ) -> dict:
        if self._plan is None:
            raise ValueError("还没有调色参数")
        cube = Path(tempfile.gettempdir()) / "yx-cwb-obs-push.cube"
        write_cube(
            bake_grade_lut(
                self._plan, size, lut=self._lut_data, style_lut=self._style_lut_data
            ),
            cube,
            title="YX Color Workbench OBS push",
        )
        return push_lut_to_obs(
            cube,
            host=host,
            port=int(port),
            password=password,
            source_name=source or None,
            filter_name=filter or None,
        )

    def _load_obs_settings(self) -> None:
        host = str(self._settings.value("obs/host", "127.0.0.1"))
        port = int(self._settings.value("obs/port", 4455))
        self.obs_host.setText(host)
        self.obs_port.setValue(max(1, min(65535, port)))

    def _save_obs_settings(self) -> None:
        self._settings.setValue("obs/host", self.obs_host.text().strip() or "127.0.0.1")
        self._settings.setValue("obs/port", int(self.obs_port.value()))
        target = self.obs_target.currentData()
        if target:
            self._settings.setValue("obs/source", str(target[0]))
            self._settings.setValue("obs/filter", str(target[1]))
        self._settings.sync()

    def _on_obs_target_changed(self, _index: int) -> None:
        self._save_obs_settings()

    def _restore_obs_target(self) -> None:
        saved_source = str(self._settings.value("obs/source", ""))
        saved_filter = str(self._settings.value("obs/filter", ""))
        if not saved_source:
            return
        for index in range(self.obs_target.count()):
            data = self.obs_target.itemData(index)
            if data and data[0] == saved_source and data[1] == saved_filter:
                self.obs_target.setCurrentIndex(index)
                return

    def _on_obs_refresh_clicked(self) -> None:
        params = {
            "host": self.obs_host.text().strip() or "127.0.0.1",
            "port": int(self.obs_port.value()),
            "password": self.obs_password.text(),
            "auto": self.obs_auto.isChecked(),
        }
        self.obs_refresh_btn.setEnabled(False)
        self.obs_status.setText("OBS：连接中…")
        self._set_status("正在连接 OBS…")
        worker = ObsListWorker(params, self)
        worker.completed.connect(self._on_obs_probe_loaded)
        worker.failed.connect(self._on_obs_targets_failed)
        worker.finished.connect(lambda: self.obs_refresh_btn.setEnabled(True))
        self._obs_list_worker = worker
        worker.start()

    def _on_obs_probe_loaded(self, result) -> None:
        sources = result.get("sources")
        if sources is None:
            sources = [
                {
                    "source": target.get("source", ""),
                    "kind": "",
                    "filter": target.get("filter", ""),
                    "enabled": target.get("enabled", True),
                }
                for target in result.get("targets", [])
            ]
        detected = result.get("detected_port")
        if detected:
            self.obs_port.blockSignals(True)
            self.obs_port.setValue(int(detected))
            self.obs_port.blockSignals(False)
        self._obs_connected = True
        self._on_obs_targets_loaded(sources)
        version = result.get("obs_version") or "未知版本"
        port_text = f"端口 {int(detected)} · " if detected else ""
        with_lut = sum(1 for source in sources if source.get("filter"))
        self.obs_status.setText(
            f"OBS：已连接 · {port_text}{version} · {len(sources)} 个源（{with_lut} 个已有 LUT）"
        )

    def _on_obs_targets_loaded(self, sources) -> None:
        self.obs_target.blockSignals(True)
        self.obs_target.clear()
        if sources:
            for source in sources:
                name = str(source.get("source", ""))
                filter_name = str(source.get("filter", "") or "")
                if filter_name:
                    label = f"{name} / {filter_name}"
                else:
                    label = f"{name} · 推送时新建「应用 LUT」"
                self.obs_target.addItem(label, (name, filter_name))
        else:
            self.obs_target.addItem("（OBS 里没有源）", None)
        self.obs_target.blockSignals(False)
        if sources:
            self._restore_obs_target()
            with_lut = sum(1 for source in sources if source.get("filter"))
            self._set_status(
                f"找到 {len(sources)} 个 OBS 源（{with_lut} 个已有 LUT 滤镜）"
            )
        else:
            self._set_status("OBS 里没有源")

    def _on_obs_targets_failed(self, message: str) -> None:
        self._obs_connected = False
        self.obs_status.setText(f"OBS：连接失败（{message}）")
        self._set_status(f"读取 OBS 目标失败：{message}")

    def _maybe_auto_push(self) -> None:
        if not self.obs_auto_push.isChecked() or not self._obs_connected:
            return
        if not self.obs_target.currentData():
            return
        self._auto_push_timer.start()

    def _on_auto_push_toggled(self, checked: bool) -> None:
        if checked:
            self._maybe_auto_push()

    def _auto_push_now(self) -> None:
        target = self.obs_target.currentData()
        if not target or not self._obs_connected:
            return
        params = {
            "host": self.obs_host.text().strip() or "127.0.0.1",
            "port": int(self.obs_port.value()),
            "password": self.obs_password.text(),
            "source": str(target[0]),
            "filter": str(target[1]),
            "size": 33,
        }
        self._set_status("自动推送 LUT（33³）…")
        worker = ObsPushWorker(self, params, self)
        worker.completed.connect(lambda _result: self._set_status("已自动推送 LUT（33³）"))
        worker.failed.connect(lambda message: self._set_status(f"自动推送失败：{message}"))
        self._obs_worker = worker
        worker.start()

    def _on_obs_push_clicked(self) -> None:
        if self._plan is None:
            self._set_status("还没有调色参数")
            return
        target = self.obs_target.currentData()
        if not target:
            self._set_status("先刷新并选择一个 OBS 源")
            return
        self._save_obs_settings()
        params = {
            "host": self.obs_host.text().strip() or "127.0.0.1",
            "port": int(self.obs_port.value()),
            "password": self.obs_password.text(),
            "source": str(target[0]),
            "filter": str(target[1]),
        }
        self.obs_push_btn.setEnabled(False)
        self._set_status("正在推送 LUT 到 OBS…")
        worker = ObsPushWorker(self, params, self)
        worker.completed.connect(self._on_obs_push_done)
        worker.failed.connect(self._on_obs_push_failed)
        worker.finished.connect(lambda: self.obs_push_btn.setEnabled(True))
        self._obs_worker = worker
        worker.start()

    def _on_obs_push_done(self, result) -> None:
        suffix = "（新建滤镜）" if result.get("created") else ""
        self._set_status(
            f"已推送 LUT：{result['source']} / {result['filter']}{suffix}"
        )

    def _on_obs_push_failed(self, message: str) -> None:
        self._set_status(f"推送失败：{message}")

    def set_pick_mode(self, enabled: bool) -> None:
        self._pick_mode = bool(enabled)
        self._apply_cursor()
        self._set_status("吸管：在画面上点一下取样" if self._pick_mode else "吸管关闭")

    def set_mask_view(self, enabled: bool) -> None:
        self._mask_view = bool(enabled)
        self._schedule()

    def set_node_mask_layer(self, layer) -> None:
        self._node_mask_layer = layer
        self._schedule()

    def set_window_edit(self, enabled: bool) -> None:
        self._window_edit = bool(enabled)
        self._drag_start = None
        self._drag_current = None
        self._apply_cursor()
        self._set_status(
            "框选窗口：在画面上拖出矩形" if self._window_edit else "窗口框选关闭"
        )
        self._update_pixmap()

    def _apply_cursor(self) -> None:
        cross = self._pick_mode or self._window_edit
        self.setCursor(
            Qt.CursorShape.CrossCursor if cross else Qt.CursorShape.ArrowCursor
        )

    def _on_mode_index(self, _index: int) -> None:
        mode = self.mode_combo.currentData()
        if mode in ("raw", "graded"):
            self.set_mode(str(mode))

    def _schedule(self) -> None:
        if self._source is not None:
            self._timer.start()

    def _label_to_image(self, position) -> tuple[float, float] | None:
        if self._shown is None:
            return None
        pixmap = self.image_label.pixmap()
        if pixmap is None or pixmap.isNull():
            return None
        local = self.image_label.mapFrom(self, position.toPoint())
        offset_x = (self.image_label.width() - pixmap.width()) // 2
        offset_y = (self.image_label.height() - pixmap.height()) // 2
        px = local.x() - offset_x
        py = local.y() - offset_y
        if not (0 <= px < pixmap.width() and 0 <= py < pixmap.height()):
            return None
        return (
            px / max(1, pixmap.width() - 1),
            py / max(1, pixmap.height() - 1),
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() != Qt.MouseButton.LeftButton or self._shown is None:
            return
        point = self._label_to_image(event.position())
        if point is None:
            return
        if self._window_edit:
            self._drag_start = point
            self._drag_current = point
            self._update_pixmap()
            return
        if not self._pick_mode:
            return
        sx = int(round(point[0] * (self._shown.width() - 1)))
        sy = int(round(point[1] * (self._shown.height() - 1)))
        values = qimage_to_array(self._shown)[sy, sx]
        hue, saturation, value = colorsys.rgb_to_hsv(
            float(values[0]), float(values[1]), float(values[2])
        )
        self.picked_hsl.emit(hue * 360.0, saturation, value)
        self._set_status(
            f"取样：H={hue * 360.0:.1f}° S={saturation:.3f} V={value:.3f}"
        )

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        if not self._window_edit or self._drag_start is None:
            return
        point = self._label_to_image(event.position())
        if point is not None:
            self._drag_current = point
            self._update_pixmap()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        if not self._window_edit or self._drag_start is None:
            return
        end = self._label_to_image(event.position()) or self._drag_current
        start = self._drag_start
        self._drag_start = None
        self._drag_current = None
        self._update_pixmap()
        if end is None:
            return
        left, right = sorted((start[0], end[0]))
        top, bottom = sorted((start[1], end[1]))
        if right - left <= 0.02 or bottom - top <= 0.02:
            self._set_status("窗口太小，已忽略")
            return
        self.window_dragged.emit(float(left), float(top), float(right), float(bottom))
        self._set_status(
            f"窗口：L={left:.3f} T={top:.3f} R={right:.3f} B={bottom:.3f}"
        )

    def render_now(self) -> None:
        if self._source is None:
            return
        started = time.perf_counter()
        preview = preview_scale(self._source, self.MAX_PREVIEW_EDGE)
        split = bool(self.split_compare.isChecked()) and self._mode == "graded"
        if self._mode == "graded" and self._plan is not None:
            try:
                graded = render_qimage(
                    preview, self._plan, "graded", self._lut_data, self._style_lut_data
                )
            except ValueError as error:
                self._set_status(f"调色失败：{error}")
                graded = preview
            if split:
                raw_array = qimage_to_array(preview)
                graded_array = qimage_to_array(graded).copy()
                midpoint = graded_array.shape[1] // 2
                graded_array[:, :midpoint] = raw_array[:, :midpoint]
                shown = array_to_qimage(graded_array)
            else:
                shown = graded
        else:
            shown = preview
        self._shown = shown
        self._shown_array = qimage_to_array(shown)
        mask_layers = []
        if self._node_mask_layer is not None:
            mask_layers = [self._node_mask_layer]
        elif self._state is not None:
            mask_layers = list(self._state.get("secondaries", []))
        if self._mask_view and mask_layers:
            mask = np.zeros(self._shown_array.shape[:2], dtype=np.float64)
            for layer in mask_layers:
                if layer.get("enabled"):
                    mask = np.maximum(mask, secondary_mask(layer, self._shown_array))
            overlay = np.array([1.0, 0.25, 0.25])
            display = self._shown_array * (1.0 - 0.45 * mask[..., None]) + overlay * (
                0.45 * mask[..., None]
            )
            self._shown = array_to_qimage(display)
        self._last_render_ms = (time.perf_counter() - started) * 1000.0
        self._update_scope()
        self._update_pixmap()
        source = self._source
        mode_text = "调色" if self._mode == "graded" else "原图"
        split_text = " · 分屏" if split else ""
        self._set_status(
            f"源图 {source.width()}×{source.height()} · 预览 "
            f"{shown.width()}×{shown.height()} · {mode_text}{split_text} · "
            f"{self._last_render_ms:.1f} ms"
        )

    def _update_scope(self, _index: int | None = None) -> None:
        mode = self.scope_mode.currentData()
        self.scope_stack.setCurrentIndex(
            {"histogram": 0, "waveform": 1, "vectorscope": 2, "parade": 3, "falsecolor": 4}[mode]
        )
        if self._shown_array is None:
            return
        if mode == "histogram":
            self.histogram.set_values(luma_histogram(self._shown_array))
        elif mode == "waveform":
            image = waveform_image(self._shown_array)
            self.waveform_view.setPixmap(
                QPixmap.fromImage(image).scaled(
                    self.scope_stack.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        elif mode == "parade":
            image = parade_image(self._shown_array)
            self.parade_view.setPixmap(
                QPixmap.fromImage(image).scaled(
                    self.scope_stack.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        elif mode == "falsecolor":
            image = false_color_image(self._shown_array)
            self.false_view.setPixmap(
                QPixmap.fromImage(image).scaled(
                    self.scope_stack.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            image = vectorscope_image(self._shown_array)
            self.vector_view.setPixmap(
                QPixmap.fromImage(image).scaled(
                    self.scope_stack.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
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
        if self._drag_start is not None and self._drag_current is not None:
            painter = QPainter(pixmap)
            painter.setPen(QColor("#ffd43b"))
            left, right = sorted((self._drag_start[0], self._drag_current[0]))
            top, bottom = sorted((self._drag_start[1], self._drag_current[1]))
            painter.drawRect(
                int(left * pixmap.width()),
                int(top * pixmap.height()),
                int((right - left) * pixmap.width()),
                int((bottom - top) * pixmap.height()),
            )
            painter.end()
        self.image_label.setPixmap(pixmap)
        self.image_label.setText("")

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._update_pixmap()

    def batch_render(self, files, output_dir, on_progress=None) -> list[Path]:
        if self._plan is None:
            raise ValueError("还没有调色参数")
        if len(files) > 10000:
            raise ValueError("单批最多 10000 张，整批未开始")
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
        try:
            usage = shutil.disk_usage(destination)
        except OSError as error:
            raise ValueError(f"导出目录不可用：{destination}") from error
        estimated = sum(Path(source).stat().st_size for source in files if Path(source).is_file())
        if usage.free < estimated * 2:
            raise ValueError("导出目录剩余空间不足（需约为源图两倍）")
        written: list[Path] = []
        record_items: list[dict] = []
        used_names: dict[str, int] = {}
        total = len(files)
        for index, source in enumerate(files, start=1):
            image = QImage(str(source))
            if image.isNull():
                raise ValueError(f"无法加载图片：{source}")
            graded = render_qimage(
                image, self._plan, "graded", self._lut_data, self._style_lut_data
            )
            stem = Path(source).stem
            used_names[stem] = used_names.get(stem, 0) + 1
            suffix = "" if used_names[stem] == 1 else f"-{used_names[stem]}"
            target = destination / f"{stem}-graded{suffix}.png"
            if not graded.save(str(target), "PNG"):
                raise ValueError(f"无法保存图片：{target}")
            written.append(target)
            record_items.append(
                {
                    "source": str(source),
                    "target": str(target),
                    "width": int(graded.width()),
                    "height": int(graded.height()),
                }
            )
            if on_progress is not None:
                on_progress(index, total)
        record = {
            "schema": "yx-cwb.still-export-record.v1",
            "exported_at_ms": int(time.time() * 1000),
            "count": len(written),
            "items": record_items,
        }
        record_path = destination / f"导出记录-{record['exported_at_ms']}.json"
        record_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        self.last_export_record = record_path
        return written

    def export_comparison(self, path: str | Path, gap: int = 8) -> Path:
        if self._source is None:
            raise ValueError("还没有加载图片")
        if self._plan is None:
            raise ValueError("还没有调色参数")
        raw = qimage_to_array(self._source)
        graded = qimage_to_array(
            render_qimage(
                self._source, self._plan, "graded", self._lut_data, self._style_lut_data
            )
        )
        if raw.shape[:2] != graded.shape[:2]:
            raise ValueError("原图与调色尺寸不一致")
        height, width = raw.shape[:2]
        gap_px = max(0, int(gap))
        combined = np.ones((height, width * 2 + gap_px, 3), dtype=np.float64)
        combined[:, :width] = raw
        combined[:, width + gap_px :] = graded
        target = Path(path)
        if not array_to_qimage(combined).save(str(target), "PNG"):
            raise ValueError(f"无法保存图片：{target}")
        return target

    def export_graded(self, path: str | Path) -> Path:
        if self._source is None:
            raise ValueError("还没有加载图片")
        if self._plan is None:
            raise ValueError("还没有调色参数")
        graded = render_qimage(
            self._source, self._plan, "graded", self._lut_data, self._style_lut_data
        )
        target = Path(path)
        if not graded.save(str(target), "PNG"):
            raise ValueError(f"无法保存图片：{target}")
        return target

    def export_grade_cube(self, path: str | Path, size: int = DEFAULT_GRID) -> Path:
        if self._plan is None:
            raise ValueError("还没有调色参数")
        lut = bake_grade_lut(
            self._plan, size, lut=self._lut_data, style_lut=self._style_lut_data
        )
        return write_cube(lut, path, title="YX Color Workbench grade")

    def import_cube(self, path: str | Path) -> dict:
        cube = read_cube(path)
        self._lut_data = {
            "size": int(cube["size"]),
            "data": np.asarray(cube["data"], dtype=np.float64),
        }
        self._set_status(f"已导入 LUT：{cube['name']}（{cube['size']}³）")
        self.lut_loaded.emit(str(cube["name"]), str(cube["sha256"]), int(cube["size"]))
        self._schedule()
        return cube

    def import_style_cube(self, path: str | Path) -> dict:
        cube = read_cube(path)
        self._style_lut_data = {
            "size": int(cube["size"]),
            "data": np.asarray(cube["data"], dtype=np.float64),
        }
        self._set_status(f"已导入风格 LUT：{cube['name']}（{cube['size']}³）")
        self.style_lut_loaded.emit(
            str(cube["name"]), str(cube["sha256"]), int(cube["size"])
        )
        self._schedule()
        return cube

    def _on_load_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "", "图片 (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            try:
                self.load_image(path)
            except ValueError as error:
                self._set_status(str(error))

    def _on_batch_clicked(self) -> None:
        if self._plan is None:
            self._set_status("还没有调色参数")
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择要批量调色的图片", "", "图片 (*.png *.jpg *.jpeg *.bmp)"
        )
        if not files:
            return
        output_dir = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not output_dir:
            return
        self.batch_btn.setEnabled(False)
        self._set_status(f"批量调色中 0/{len(files)}…")
        worker = BatchWorker(self, [Path(item) for item in files], Path(output_dir), self)
        worker.progress.connect(
            lambda done, total: self._set_status(f"批量调色中 {done}/{total}…")
        )
        worker.completed.connect(self._on_batch_done)
        worker.failed.connect(self._on_batch_failed)
        worker.finished.connect(lambda: self.batch_btn.setEnabled(True))
        self._batch_worker = worker
        worker.start()

    def _on_batch_done(self, written) -> None:
        record = self.last_export_record
        suffix = f"；记录 {record.name}" if record is not None else ""
        self._set_status(f"批量完成：导出 {len(written)} 张{suffix}")

    def _on_batch_failed(self, message: str) -> None:
        self._set_status(f"批量失败：{message}")

    def _on_export_compare_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出对比 PNG", "compare.png", "PNG (*.png)"
        )
        if path:
            try:
                self.export_comparison(path)
                self._set_status(f"已导出对比：{path}")
            except ValueError as error:
                self._set_status(str(error))

    def _on_export_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出调色 PNG", "grade.png", "PNG (*.png)"
        )
        if path:
            try:
                self.export_graded(path)
                self._set_status(f"已导出：{path}")
            except ValueError as error:
                self._set_status(str(error))

    def _on_import_style_lut_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入风格 .cube", "", "Cube LUT (*.cube)"
        )
        if path:
            try:
                self.import_style_cube(path)
            except ValueError as error:
                self._set_status(f"风格 LUT 导入失败：{error}")

    def _on_import_lut_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入 .cube", "", "Cube LUT (*.cube)"
        )
        if path:
            try:
                self.import_cube(path)
            except ValueError as error:
                self._set_status(f"LUT 导入失败：{error}")

    def _on_export_lut_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 .cube", "grade.cube", "Cube LUT (*.cube)"
        )
        if path:
            try:
                self.export_grade_cube(path)
                self._set_status(f"已导出 LUT：{path}")
            except ValueError as error:
                self._set_status(str(error))

    def _set_status(self, text: str) -> None:
        self.status.setText(text)
        self.status_changed.emit(text)


__all__ = ["GradeImagePreview", "HistogramView"]
