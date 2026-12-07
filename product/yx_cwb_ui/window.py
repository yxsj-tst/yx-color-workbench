"""Qt main window for the local grading preview. Logic stays in WorkbenchUiBridge."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QMenu,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yx_cwb_s2.grade_state import upgrade_grade_state

from .bridge import WorkbenchUiBridge
from .grade_panel import GradeControlsPanel
from .grade_preview import GradeImagePreview


class WorkbenchMainWindow(QMainWindow):
    def __init__(self, bridge: WorkbenchUiBridge | None = None) -> None:
        super().__init__()
        self._bridge = bridge if bridge is not None else WorkbenchUiBridge()
        self.setObjectName("workbenchMainWindow")
        self.setWindowTitle("YX 调色工作台 — 本地预览")
        self.resize(1360, 900)
        self._build()
        self.refresh()

    @property
    def bridge(self) -> WorkbenchUiBridge:
        return self._bridge

    def _build(self) -> None:
        root = QWidget(self)
        root.setObjectName("workbenchRoot")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(16, 14, 16, 12)
        outer.setSpacing(12)

        # Header: product title + session flags + debug toggle
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        app_title = QLabel("YX 调色工作台")
        app_title.setObjectName("appTitle")
        subtitle = QLabel("本地图片调色 · 参考预览")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(app_title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch(1)

        session_box = QGroupBox("会话")
        session_box.setObjectName("sessionBox")
        session_row = QHBoxLayout(session_box)
        session_row.setContentsMargins(10, 8, 10, 8)
        self.chk_connected = QCheckBox("OBS 已连接")
        self.chk_connected.setObjectName("chkConnected")
        self.chk_target = QCheckBox("目标已确认")
        self.chk_target.setObjectName("chkTarget")
        self.chk_signal = QCheckBox("信号已确认")
        self.chk_signal.setObjectName("chkSignal")
        self.chk_ambiguous = QCheckBox("目标不明确")
        self.chk_ambiguous.setObjectName("chkAmbiguous")
        for box in (
            self.chk_connected,
            self.chk_target,
            self.chk_signal,
            self.chk_ambiguous,
        ):
            box.toggled.connect(self._on_a_toggled)
            session_row.addWidget(box)
        header.addWidget(session_box)

        self.chk_dev = QCheckBox("显示调试")
        self.chk_dev.setObjectName("chkDev")
        header.addWidget(self.chk_dev)
        outer.addLayout(header)

        self.a_summary = QLabel()
        self.a_summary.setObjectName("regionASummary")
        self.a_summary.setWordWrap(True)
        self.a_summary.setTextFormat(Qt.TextFormat.RichText)
        outer.addWidget(self.a_summary)

        main = QHBoxLayout()
        main.setSpacing(12)

        # Left: SOP stages
        stages_box = QGroupBox("流程")
        stages_layout = QVBoxLayout(stages_box)
        self.stage_list = QListWidget()
        self.stage_list.setObjectName("stageList")
        self.stage_list.currentRowChanged.connect(self._on_stage_row)
        stages_layout.addWidget(self.stage_list)
        stages_box.setMinimumWidth(190)
        stages_box.setMaximumWidth(230)
        main.addWidget(stages_box)

        # Center: still-image preview
        preview_box = QGroupBox("画面预览")
        preview_layout = QVBoxLayout(preview_box)
        self.preview_hint = QLabel("本地 CPU 参考预览；不连接 OBS、不采集相机")
        self.preview_hint.setObjectName("previewHint")
        preview_layout.addWidget(self.preview_hint)

        self.grade_preview = GradeImagePreview()
        self.grade_preview.lut_loaded.connect(self._on_lut_loaded)
        self.grade_preview.style_lut_loaded.connect(self._on_style_lut_loaded)
        self.grade_preview.picked_hsl.connect(self._on_picked_hsl)
        self._secondary_target = None
        self.grade_preview.window_dragged.connect(self._on_window_dragged)
        self.preview_mode = self.grade_preview.mode_combo
        self.preview_mode.currentIndexChanged.connect(self._on_preview_mode_index)
        preview_layout.addWidget(self.grade_preview, 1)
        main.addWidget(preview_box, 3)

        # Right: grade controls
        grade_box = QGroupBox("调色")
        grade_layout = QVBoxLayout(grade_box)
        self.task_title = QLabel()
        self.task_title.setObjectName("taskTitle")
        self.task_body = QLabel()
        self.task_body.setObjectName("taskBody")
        self.task_body.setWordWrap(True)
        self.grade_panel = GradeControlsPanel()
        self.grade_panel.primary_changed.connect(self._on_primary)
        self.grade_panel.cdl_saturation_changed.connect(self._on_cdl_sat)
        self.grade_panel.cdl_vector_changed.connect(self._on_cdl_vector)
        self.grade_panel.wheel_changed.connect(self._on_wheel)
        self.grade_panel.primary_wheel_changed.connect(self._on_primary_wheel)
        self.grade_panel.curve_changed.connect(self._on_curve)
        self.grade_panel.levels_changed.connect(self._on_levels)
        self.grade_panel.split_changed.connect(self._on_split)
        self.grade_panel.mono_changed.connect(self._on_mono)
        self.grade_panel.hue_sector_enabled_changed.connect(self._on_hue_sector_enabled)
        self.grade_panel.hue_sector_changed.connect(self._on_hue_sector)
        self.grade_panel.style_lut_changed.connect(self._on_style_lut)
        self.grade_panel.lut_domain_changed.connect(self._on_lut_domain)
        self.grade_panel.graph_enabled_changed.connect(self._on_graph_enabled)
        self.grade_panel.graph_node_added.connect(self._on_graph_node_added)
        self.grade_panel.graph_node_removed.connect(self._on_graph_node_removed)
        self.grade_panel.graph_node_changed.connect(self._on_graph_node_changed)
        self.grade_panel.graph_parallel_requested.connect(self._on_graph_parallel)
        self.grade_panel.hdr_changed.connect(self._on_hdr)
        self.grade_panel.hdr_zone_changed.connect(self._on_hdr_zone)
        self.grade_panel.hue_curve_enabled_changed.connect(self._on_hue_curve_enabled)
        self.grade_panel.hue_curve_shift_changed.connect(self._on_hue_curve_shift)
        self.grade_panel.chroma_luma_enabled_changed.connect(self._on_chroma_luma_enabled)
        self.grade_panel.chroma_luma_value_changed.connect(self._on_chroma_luma_value)
        self.grade_panel.warper_enabled_changed.connect(self._on_warper_enabled)
        self.grade_panel.warper_amount_changed.connect(self._on_warper_amount)
        self.grade_panel.warper_anchor_changed.connect(self._on_warper_anchor)
        self.grade_panel.graph_node_secondary_toggled.connect(self._on_graph_secondary_toggled)
        self.grade_panel.graph_node_secondary_adjust.connect(self._on_graph_secondary_adjust)
        self.grade_panel.graph_secondary_edit_requested.connect(self._on_graph_secondary_edit)
        self.grade_panel.secondary_changed.connect(self._on_secondary)
        self.grade_panel.eyedropper_toggled.connect(self.grade_preview.set_pick_mode)
        self.grade_panel.mask_toggled.connect(self.grade_preview.set_mask_view)
        self.grade_panel.window_edit_toggled.connect(self.grade_preview.set_window_edit)
        self.grade_panel.input_changed.connect(self._on_input)
        self.grade_panel.input_profile_changed.connect(self._on_input_profile)
        self.grade_panel.input_range_changed.connect(self._on_input_range)
        self.grade_panel.output_changed.connect(self._on_output)
        self.grade_panel.lut_changed.connect(self._on_lut)
        self.grade_panel.reset_requested.connect(self._on_grade_reset)
        self.grade_panel.commit_requested.connect(self._on_grade_commit)
        grade_layout.addWidget(self.task_title)
        grade_layout.addWidget(self.task_body)
        grade_layout.addWidget(self.grade_panel)
        grade_layout.addStretch(1)
        grade_box.setMinimumWidth(320)
        grade_box.setMaximumWidth(420)
        main.addWidget(grade_box)

        outer.addLayout(main, 1)

        # Debug group: S4 session / texture diagnostics, hidden by default
        self.debug_group = QGroupBox("调试 / 诊断")
        self.debug_group.setObjectName("debugGroup")
        debug_layout = QVBoxLayout(self.debug_group)
        self.preview_label = QLabel()
        self.preview_label.setObjectName("previewLabel")
        self.preview_label.setWordWrap(True)
        self.preview_image = QLabel()
        self.preview_image.setObjectName("previewImage")
        self.preview_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image.setMinimumHeight(72)
        self.btn_open_session = QPushButton("打开 S4 会话")
        self.btn_open_session.setObjectName("btnOpenPreviewSession")
        self.btn_open_session.clicked.connect(self._on_open_session)
        self.btn_reconnect_session = QPushButton("重连")
        self.btn_reconnect_session.setObjectName("btnReconnectPreviewSession")
        self.btn_reconnect_session.clicked.connect(self._on_reconnect_session)
        self.btn_tick_heartbeat = QPushButton("心跳")
        self.btn_tick_heartbeat.setObjectName("btnTickPreviewHeartbeat")
        self.btn_tick_heartbeat.clicked.connect(self._on_tick_heartbeat)
        self.btn_close_session = QPushButton("关闭会话")
        self.btn_close_session.setObjectName("btnClosePreviewSession")
        self.btn_close_session.clicked.connect(self._on_close_session)
        self.btn_local_dxgi = QPushButton("本机 DXGI 探针")
        self.btn_local_dxgi.setObjectName("btnLocalDxgiProbe")
        self.btn_local_dxgi.clicked.connect(self._on_local_dxgi)
        self.btn_crossproc = QPushButton("跨进程 DXGI")
        self.btn_crossproc.setObjectName("btnCrossprocDxgi")
        self.btn_crossproc.clicked.connect(self._on_crossproc)
        self.btn_obs_map = QPushButton("读取 OBS 映射")
        self.btn_obs_map.setObjectName("btnConsumeObsMapping")
        self.btn_obs_map.clicked.connect(self._on_obs_mapping)
        self.btn_mock_texture = QPushButton("绑定模拟纹理")
        self.btn_mock_texture.setObjectName("btnBindMockTexture")
        self.btn_mock_texture.clicked.connect(self._on_mock_texture)
        self.chk_frame = QCheckBox("有画面帧（壳标志）")
        self.chk_frame.setObjectName("chkFrame")
        self.chk_frame.toggled.connect(self._on_frame_toggled)

        session_actions = QHBoxLayout()
        for button in (
            self.btn_open_session,
            self.btn_reconnect_session,
            self.btn_tick_heartbeat,
            self.btn_close_session,
        ):
            session_actions.addWidget(button)
        texture_actions = QHBoxLayout()
        for button in (
            self.btn_local_dxgi,
            self.btn_crossproc,
            self.btn_obs_map,
            self.btn_mock_texture,
        ):
            texture_actions.addWidget(button)
        debug_layout.addWidget(self.preview_label)
        debug_layout.addWidget(self.preview_image)
        debug_layout.addLayout(session_actions)
        debug_layout.addLayout(texture_actions)
        debug_layout.addWidget(self.chk_frame)

        self.footer = QLabel()
        self.footer.setObjectName("regionEFooter")
        self.footer.setWordWrap(True)
        self.claims = QLabel()
        self.claims.setObjectName("claimsLabel")
        self.claims.setWordWrap(True)
        debug_layout.addWidget(self.footer)
        debug_layout.addWidget(self.claims)
        self.debug_group.setVisible(False)
        self.chk_dev.toggled.connect(self.debug_group.setVisible)
        outer.addWidget(self.debug_group)

        # Status bar
        status_row = QHBoxLayout()
        self.status_hint = QLabel("就绪")
        self.status_hint.setObjectName("statusHint")
        self.btn_undo = QPushButton("撤销")
        self.btn_undo.setObjectName("btnUndo")
        self.btn_undo.clicked.connect(self._on_undo)
        self.btn_redo = QPushButton("重做")
        self.btn_redo.setObjectName("btnRedo")
        self.btn_redo.clicked.connect(self._on_redo)
        self.btn_save_preset = QPushButton("保存预设…")
        self.btn_save_preset.setObjectName("btnSavePreset")
        self.btn_save_preset.clicked.connect(self._on_save_preset)
        self.btn_load_preset = QPushButton("载入预设…")
        self.btn_load_preset.setObjectName("btnLoadPreset")
        self.btn_load_preset.clicked.connect(self._on_load_preset)
        reload_btn = QPushButton("刷新")
        reload_btn.setObjectName("btnRefresh")
        reload_btn.clicked.connect(self.refresh)
        status_row.addWidget(self.status_hint, 1)
        for button in (
            self.btn_undo,
            self.btn_redo,
            self.btn_save_preset,
            self.btn_load_preset,
            reload_btn,
        ):
            status_row.addWidget(button)
        outer.addLayout(status_row)
        QShortcut(QKeySequence.StandardKey.Undo, self, activated=self._on_undo)
        QShortcut(QKeySequence.StandardKey.Redo, self, activated=self._on_redo)
        self._build_menu()

        self._syncing = False

    @staticmethod
    def _session_summary(top: dict) -> str:
        def chip(active: bool, colour: str, text: str) -> str:
            dot = colour if active else "#4d525a"
            return f"<span style='color:{dot}'>●</span>&nbsp;{text}"

        parts = [
            chip(top["connected"], "#69db7c", "OBS 已连接" if top["connected"] else "OBS 未连接"),
            chip(
                top["target_confirmed"],
                "#5aa0ff",
                "目标已确认" if top["target_confirmed"] else "目标未确认",
            ),
            chip(
                top["signal_confirmed"],
                "#69db7c",
                "信号已确认" if top["signal_confirmed"] else "信号未确认",
            ),
        ]
        if top["ambiguous_target"]:
            parts.append(chip(True, "#ffa94d", "目标不明确"))
        return "&nbsp;&nbsp;&nbsp;&nbsp;".join(parts)


    def _build_menu(self) -> None:
        menu = self.menuBar()

        file_menu = menu.addMenu("文件")
        load = file_menu.addAction("加载图片…")
        load.triggered.connect(self.grade_preview._on_load_clicked)
        export = file_menu.addAction("导出调色 PNG…")
        export.triggered.connect(self.grade_preview._on_export_clicked)
        compare = file_menu.addAction("导出对比 PNG…")
        compare.triggered.connect(self.grade_preview._on_export_compare_clicked)
        file_menu.addSeparator()
        quit_action = file_menu.addAction("退出")
        quit_action.triggered.connect(self.close)

        edit_menu = menu.addMenu("编辑")
        undo = edit_menu.addAction("撤销")
        undo.setShortcut(QKeySequence.StandardKey.Undo)
        undo.triggered.connect(self._on_undo)
        redo = edit_menu.addAction("重做")
        redo.setShortcut(QKeySequence.StandardKey.Redo)
        redo.triggered.connect(self._on_redo)
        edit_menu.addSeparator()
        save = edit_menu.addAction("保存预设…")
        save.triggered.connect(self._on_save_preset)
        load_preset = edit_menu.addAction("载入预设…")
        load_preset.triggered.connect(self._on_load_preset)

        view_menu = menu.addMenu("视图")
        debug = view_menu.addAction("显示调试")
        debug.setCheckable(True)
        debug.toggled.connect(self.chk_dev.setChecked)
        self.chk_dev.toggled.connect(debug.setChecked)
        split = view_menu.addAction("分屏对比")
        split.setCheckable(True)
        split.toggled.connect(self.grade_preview.split_compare.setChecked)
        self.grade_preview.split_compare.toggled.connect(split.setChecked)
        view_menu.addSeparator()
        scope_menu = view_menu.addMenu("示波器")
        for label, value in (
            ("直方图", "histogram"),
            ("波形", "waveform"),
            ("矢量", "vectorscope"),
            ("RGB 波形", "parade"),
            ("伪色", "falsecolor"),
        ):
            action = scope_menu.addAction(label)
            action.triggered.connect(
                lambda _checked=False, key=value: self.grade_preview.scope_mode.setCurrentIndex(
                    self.grade_preview.scope_mode.findData(key)
                )
            )

        grade_menu = menu.addMenu("调色")
        push = grade_menu.addAction("推送到 OBS")
        push.triggered.connect(self.grade_preview._on_obs_push_clicked)
        batch = grade_menu.addAction("批量调色…")
        batch.triggered.connect(self.grade_preview._on_batch_clicked)

        help_menu = menu.addMenu("帮助")
        about = help_menu.addAction("关于")
        about.triggered.connect(self._show_about)

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "关于",
            "YX 调色工作台 — 本地调色预览（未签收试用版）\n"
            "调色在本地 CPU 参考链上执行；OBS 推送使用内置“应用 LUT”滤镜。\n"
            "未签字、未做独立 review/QA。",
        )

    def refresh(self) -> None:
        vm = self._bridge.view_model()
        self._syncing = True
        try:
            self.setWindowTitle("YX 调色工作台 — 本地预览")
            self.a_summary.setText(self._session_summary(vm["A_top"]))
            self.chk_connected.setChecked(vm["A_top"]["connected"])
            self.chk_target.setChecked(vm["A_top"]["target_confirmed"])
            self.chk_signal.setChecked(vm["A_top"]["signal_confirmed"])
            self.chk_ambiguous.setChecked(vm["A_top"]["ambiguous_target"])

            self.stage_list.clear()
            current = vm["B_stages"]["current_stage_id"]
            current_row = 0
            for index, stage in enumerate(vm["B_stages"]["stages"]):
                item = QListWidgetItem(f"{stage['id']} · {stage['name']}")
                item.setData(Qt.ItemDataRole.UserRole, stage["id"])
                self.stage_list.addItem(item)
                if stage["id"] == current:
                    current_row = index
            self.stage_list.setCurrentRow(current_row)

            preview = vm["C_preview"]
            tex = preview["texture"]
            self.preview_label.setText(
                f"{preview['placeholder']}\n"
                f"status={preview['status']} reason={preview['reason']} "
                f"mode={preview['mode']}\n"
                f"token={preview['session_token_text']} "
                f"frame_seq={preview['frame_seq']} "
                f"{preview['width']}x{preview['height']} "
                f"alive={preview['producer_alive']}\n"
                f"tex={tex['status']}/{tex['reason']} "
                f"src={tex.get('source')} key={tex.get('handle_key')} "
                f"dxgi={tex['local_dxgi_ok']} cross={tex.get('crossproc_ok')} "
                f"obs={tex.get('obs_producer')} pixels={tex['has_pixels']}"
            )
            self._apply_preview_pixels()
            index = self.preview_mode.findData(preview["mode"])
            if index >= 0:
                self.preview_mode.setCurrentIndex(index)
            self.chk_frame.setChecked(bool(preview["has_frame"]))

            self.task_title.setText(
                f"{vm['D_task']['stage_name']} · {vm['D_task']['title']}"
            )
            if vm["D_task"]["shows_grade_controls"]:
                self.task_body.setText(
                    f"调色参数：S2 grade_state.v0（本地草稿，kind={vm['D_task']['kind']}）"
                )
            else:
                self.task_body.setText(
                    f"当前阶段不显示调色控件（kind={vm['D_task']['kind']}）"
                )
            self.grade_panel.apply_model(vm["D_task"]["grade"])
            self.grade_preview.set_grade_state(vm["D_task"]["grade"]["state"])
            self.grade_preview.set_mode(preview["mode"])

            self.footer.setText(vm["E_footer"]["summary"])
            self.claims.setText(
                "状态："
                + ", ".join(f"{key}={value}" for key, value in vm["claims"].items())
            )
            mode_text = "调色" if preview["mode"] == "graded" else "原图"
            image = self.grade_preview.source
            image_text = (
                f"{image.width()}×{image.height()}" if image is not None else "未加载图片"
            )
            self.status_hint.setText(
                f"{vm['B_stages']['stages'][current_row]['name']} · 显示{mode_text} · "
                f"{image_text} · 本地参考预览"
            )
        finally:
            self._syncing = False

    def _on_undo(self) -> None:
        try:
            self._bridge.undo_grade()
        except Exception:
            pass
        self.refresh()

    def _on_redo(self) -> None:
        try:
            self._bridge.redo_grade()
        except Exception:
            pass
        self.refresh()

    def _on_save_preset(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "保存预设", "grade.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            state = self._bridge.export_grade_state()
            Path(path).write_text(
                json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            self.status_hint.setText(f"预设已保存：{path}")
        except Exception as error:
            self.status_hint.setText(f"保存失败：{error}")

    def _on_load_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "载入预设", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            state = json.loads(Path(path).read_text(encoding="utf-8"))
            self._bridge.load_grade_state(state)
            self.status_hint.setText(f"预设已载入：{path}")
        except Exception as error:
            self.status_hint.setText(f"载入失败：{error}")
        self.refresh()

    def _on_stage_row(self, row: int) -> None:
        if self._syncing or row < 0:
            return
        item = self.stage_list.item(row)
        if item is None:
            return
        stage_id = item.data(Qt.ItemDataRole.UserRole)
        self._bridge.select_stage(int(stage_id))
        self.refresh()

    def _on_a_toggled(self, _checked: bool = False) -> None:
        if self._syncing:
            return
        connected = self.chk_connected.isChecked()
        self._bridge.set_connection(connected=connected)
        if connected:
            try:
                self._bridge.set_target(
                    confirmed=self.chk_target.isChecked(),
                    ambiguous=self.chk_ambiguous.isChecked(),
                )
                if self.chk_signal.isChecked():
                    self._bridge.set_signal_confirmed(True)
                else:
                    self._bridge.set_signal_confirmed(False)
            except Exception:
                # Fail closed: refresh from shell truth.
                pass
        self.refresh()

    def _on_preview_mode_index(self, _index: int) -> None:
        if self._syncing:
            return
        mode = self.preview_mode.currentData()
        if mode not in ("raw", "graded"):
            return
        self._bridge.set_preview_mode(str(mode))
        self.refresh()

    def _on_frame_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        try:
            self._bridge.set_has_frame(checked)
        except Exception:
            pass
        self.refresh()

    def _on_open_session(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.open_preview_session(with_frame=True)
        except Exception:
            pass
        self.refresh()

    def _on_reconnect_session(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.reconnect_preview_session(with_frame=True)
        except Exception:
            pass
        self.refresh()

    def _on_tick_heartbeat(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.tick_preview_heartbeat(bump_frame=True)
        except Exception:
            pass
        self.refresh()

    def _on_close_session(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.close_preview_session()
        except Exception:
            pass
        self.refresh()

    def _on_local_dxgi(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.run_local_dxgi_probe()
        except Exception:
            pass
        self.refresh()

    def _on_crossproc(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.run_crossproc_consume()
        except Exception:
            pass
        self.refresh()

    def _on_obs_mapping(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.run_obs_mapping_consume()
        except Exception:
            pass
        self.refresh()

    def _on_mock_texture(self) -> None:
        if self._syncing:
            return
        try:
            self._bridge.bind_mock_texture()
        except Exception:
            pass
        self.refresh()

    def _apply_preview_pixels(self) -> None:
        pixels = self._bridge.texture_pixels_bgra8()
        if pixels is None:
            self.preview_image.clear()
            self.preview_image.setText("(no local DXGI pixels)")
            return
        data, width, height = pixels
        image = QImage(data, width, height, width * 4, QImage.Format.Format_RGB32)
        # BGRA8 little-endian maps to Format_RGB32 on Windows.
        self.preview_image.setPixmap(
            QPixmap.fromImage(image.copy()).scaled(
                256,
                144,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _on_primary(self, key: str, value: float) -> None:
        try:
            self._bridge.update_primary(**{key: float(value)})
        except Exception:
            pass
        self.refresh()

    def _on_cdl_sat(self, value: float) -> None:
        try:
            self._bridge.update_cdl_saturation(float(value))
        except Exception:
            pass
        self.refresh()

    def _on_cdl_vector(self, key: str, channel: int, value: float) -> None:
        try:
            self._bridge.update_cdl_vector(str(key), int(channel), float(value))
        except Exception:
            pass
        self.refresh()

    def _on_primary_wheel(self, x: float, y: float) -> None:
        try:
            self._bridge.update_primary_wheel(x, y)
        except Exception:
            pass
        self.refresh()

    def _on_wheel(self, key: str, values) -> None:
        try:
            for channel, value in enumerate(values):
                self._bridge.update_cdl_vector(str(key), int(channel), float(value))
        except Exception:
            pass
        self.refresh()

    def _on_window_dragged(self, left: float, top: float, right: float, bottom: float) -> None:
        target = self._secondary_target or self.grade_panel.secondaries
        target.apply_window(left, top, right, bottom)
        self.refresh()

    def _on_secondary(self, layers) -> None:
        try:
            self._bridge.set_secondaries([dict(item) for item in layers])
        except Exception:
            pass
        self.refresh()

    def _on_picked_hsl(self, hue: float, saturation: float, value: float) -> None:
        target = self._secondary_target or self.grade_panel.secondaries
        target.apply_pick(hue, saturation, value)
        self.refresh()

    def _on_hue_sector_enabled(self, enabled: bool) -> None:
        try:
            self._bridge.update_hue_sectors_enabled(bool(enabled))
        except Exception:
            pass
        self.refresh()

    def _on_hue_sector(self, field: str, index: int, value: float) -> None:
        try:
            self._bridge.update_hue_sector(field, int(index), float(value))
        except Exception:
            pass
        self.refresh()

    def _on_levels(self, channel: str, field: str, value: float) -> None:
        try:
            self._bridge.update_levels(channel, field, value)
        except Exception:
            pass
        self.refresh()

    def _on_split(self, field: str, value) -> None:
        try:
            self._bridge.update_split_tone(field, value)
        except Exception:
            pass
        self.refresh()

    def _on_mono(self, field: str, value) -> None:
        try:
            self._bridge.update_monochrome(field, value)
        except Exception:
            pass
        self.refresh()

    def _on_curve(self, channel: str, points) -> None:
        try:
            self._bridge.update_curve(str(channel), [list(point) for point in points])
        except Exception:
            pass
        self.refresh()

    def _on_graph_enabled(self, enabled: bool) -> None:
        try:
            self._bridge.update_graph_enabled(bool(enabled))
        except Exception:
            pass
        self.refresh()

    def _on_graph_node_added(self, branch: int = 0) -> None:
        try:
            self._bridge.add_graph_grade_node(branch=int(branch))
        except Exception:
            pass
        self.refresh()

    def _on_graph_node_removed(self, node_id: int) -> None:
        try:
            self._bridge.remove_graph_grade_node(int(node_id))
        except Exception:
            pass
        self.refresh()

    def _on_graph_secondary_edit(self) -> None:
        item = self.grade_panel.graph_list.currentItem()
        if item is None:
            return
        node_id = int(item.data(Qt.ItemDataRole.UserRole))
        state = self._bridge.grade_snapshot()["state"]
        node = next(
            (entry for entry in state["graph"]["nodes"] if entry["id"] == node_id),
            None,
        )
        if node is None or node["type"] != 1:
            return
        layer = node["grade"].get("secondary")
        if layer is None:
            try:
                self._bridge.set_graph_node_secondary(node_id, True)
            except Exception:
                return
            self.refresh()
            state = self._bridge.grade_snapshot()["state"]
            node = next(entry for entry in state["graph"]["nodes"] if entry["id"] == node_id)
            layer = node["grade"]["secondary"]
        from .node_secondary_dialog import NodeSecondaryDialog

        dialog = NodeSecondaryDialog(layer, self)
        dialog.layer_changed.connect(
            lambda payload: self._apply_node_secondary_layer(node_id, payload)
        )
        self._secondary_target = dialog.panel
        self.grade_preview.set_node_mask_layer(layer)
        dialog.panel.eyedropper_toggled.connect(self.grade_preview.set_pick_mode)
        dialog.panel.window_edit_toggled.connect(self.grade_preview.set_window_edit)
        dialog.panel.mask_toggled.connect(self.grade_preview.set_mask_view)
        try:
            dialog.exec()
        finally:
            self._secondary_target = None
            self.grade_preview.set_node_mask_layer(None)
            self.grade_preview.set_mask_view(False)
            self.grade_preview.set_pick_mode(False)
            self.grade_preview.set_window_edit(False)

    def _apply_node_secondary_layer(self, node_id: int, layer: dict) -> None:
        try:
            self._bridge.set_graph_node_secondary_layer(node_id, layer)
        except Exception:
            pass
        self.grade_preview.set_node_mask_layer(layer)
        self.refresh()

    def _on_graph_secondary_toggled(self, enabled: bool) -> None:
        item = self.grade_panel.graph_list.currentItem()
        if item is None:
            return
        try:
            self._bridge.set_graph_node_secondary(
                int(item.data(Qt.ItemDataRole.UserRole)), bool(enabled)
            )
        except Exception:
            pass
        self.refresh()

    def _on_graph_secondary_adjust(self, field: str, value: float) -> None:
        item = self.grade_panel.graph_list.currentItem()
        if item is None:
            return
        try:
            self._bridge.update_graph_node_secondary(
                int(item.data(Qt.ItemDataRole.UserRole)), field, float(value)
            )
        except Exception:
            pass
        self.refresh()

    def _on_warper_enabled(self, enabled: bool) -> None:
        try:
            self._bridge.update_color_warper_enabled(bool(enabled))
        except Exception:
            pass
        self.refresh()

    def _on_warper_amount(self, amount: float) -> None:
        try:
            self._bridge.update_color_warper_amount(float(amount))
        except Exception:
            pass
        self.refresh()

    def _on_warper_anchor(self, ring: int, anchor: int, field: str, value: float) -> None:
        try:
            self._bridge.update_color_warper_anchor(int(ring), int(anchor), field, float(value))
        except Exception:
            pass
        self.refresh()

    def _on_chroma_luma_enabled(self, enabled: bool) -> None:
        try:
            self._bridge.update_chroma_luma_enabled(bool(enabled))
        except Exception:
            pass
        self.refresh()

    def _on_chroma_luma_value(self, component: str, index: int, value: float) -> None:
        try:
            self._bridge.update_chroma_luma_value(component, int(index), float(value))
        except Exception:
            pass
        self.refresh()

    def _on_hue_curve_enabled(self, enabled: bool) -> None:
        try:
            self._bridge.update_hue_curve_enabled(bool(enabled))
        except Exception:
            pass
        self.refresh()

    def _on_hue_curve_shift(self, index: int, value: float) -> None:
        try:
            self._bridge.update_hue_curve_shift(int(index), float(value))
        except Exception:
            pass
        self.refresh()

    def _on_hdr(self, field: str, value) -> None:
        try:
            self._bridge.update_hdr_zones(**{field: value})
        except Exception:
            pass
        self.refresh()

    def _on_hdr_zone(self, index: int, field: str, value: float) -> None:
        try:
            self._bridge.update_hdr_zone(int(index), field, float(value))
        except Exception:
            pass
        self.refresh()

    def _on_graph_parallel(self) -> None:
        try:
            self._bridge.make_parallel_graph()
        except Exception:
            pass
        self.refresh()

    def _on_graph_node_changed(self, node_id: int, field: str, value: float) -> None:
        try:
            self._bridge.update_graph_node(int(node_id), field, value)
        except Exception:
            pass
        self.refresh()

    def _on_lut_domain(self, which: str, payload: dict) -> None:
        try:
            self._bridge.update_lut_domain(which, payload["min"], payload["max"])
        except Exception:
            pass
        self.refresh()

    def _on_style_lut(self, enabled: bool, intensity: float) -> None:
        try:
            self._bridge.update_style_lut(enabled=bool(enabled), intensity=float(intensity))
        except Exception:
            pass
        self.refresh()

    def _on_style_lut_loaded(self, name: str, sha256: str, size: int) -> None:
        try:
            self._bridge.set_style_lut_reference(name=name, sha256=sha256, size=size)
        except Exception:
            pass
        self.refresh()

    def _on_lut_loaded(self, name: str, sha256: str, size: int) -> None:
        try:
            self._bridge.set_lut_reference(name=name, sha256=sha256, size=size)
        except Exception:
            pass
        self.refresh()

    def _on_input_range(self, range_value: str) -> None:
        try:
            self._bridge.update_input_range(str(range_value))
        except Exception:
            pass
        self.refresh()

    def _on_input_profile(self, profile: str) -> None:
        try:
            self._bridge.update_input_profile(str(profile))
        except Exception:
            pass
        self.refresh()

    def _on_input(self, key: str, value: float) -> None:
        try:
            self._bridge.update_input(**{key: float(value)})
        except Exception:
            pass
        self.refresh()

    def _on_output(self, key: str, value: float) -> None:
        try:
            self._bridge.update_output(**{key: float(value)})
        except Exception:
            pass
        self.refresh()

    def _on_lut(self, enabled: bool, intensity: float) -> None:
        try:
            self._bridge.update_lut(enabled=bool(enabled), intensity=float(intensity))
        except Exception:
            pass
        self.refresh()

    def _on_grade_reset(self) -> None:
        try:
            self._bridge.reset_grade()
        except Exception:
            pass
        self.refresh()

    def _on_grade_commit(self) -> None:
        try:
            self._bridge.commit_grade_to_obs()
        except Exception:
            pass
        self.refresh()
