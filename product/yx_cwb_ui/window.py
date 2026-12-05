"""Qt main window for docs/110 regions A–E. Logic stays in WorkbenchUiBridge."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .bridge import WorkbenchUiBridge
from .grade_panel import GradeControlsPanel
from .grade_preview import GradeImagePreview


class WorkbenchMainWindow(QMainWindow):
    def __init__(self, bridge: WorkbenchUiBridge | None = None) -> None:
        super().__init__()
        self._bridge = bridge if bridge is not None else WorkbenchUiBridge()
        self.setObjectName("workbenchMainWindow")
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

        # A — top bar
        self.a_summary = QLabel()
        self.a_summary.setObjectName("regionASummary")
        self.chk_connected = QCheckBox("OBS connected (shell flag)")
        self.chk_connected.setObjectName("chkConnected")
        self.chk_target = QCheckBox("target confirmed")
        self.chk_target.setObjectName("chkTarget")
        self.chk_signal = QCheckBox("signal confirmed")
        self.chk_signal.setObjectName("chkSignal")
        self.chk_ambiguous = QCheckBox("ambiguous target")
        self.chk_ambiguous.setObjectName("chkAmbiguous")
        for box in (
            self.chk_connected,
            self.chk_target,
            self.chk_signal,
            self.chk_ambiguous,
        ):
            box.toggled.connect(self._on_a_toggled)
        a_row = QHBoxLayout()
        a_row.addWidget(self.chk_connected)
        a_row.addWidget(self.chk_target)
        a_row.addWidget(self.chk_signal)
        a_row.addWidget(self.chk_ambiguous)
        a_box = QVBoxLayout()
        a_title = QLabel("A · session / target / signal")
        a_title.setObjectName("regionATitle")
        a_box.addWidget(a_title)
        a_box.addWidget(self.a_summary)
        a_box.addLayout(a_row)
        outer.addLayout(a_box)

        mid = QHBoxLayout()

        # B — stages
        b_box = QVBoxLayout()
        b_title = QLabel("B · SOP stages")
        b_title.setObjectName("regionBTitle")
        self.stage_list = QListWidget()
        self.stage_list.setObjectName("stageList")
        self.stage_list.currentRowChanged.connect(self._on_stage_row)
        b_box.addWidget(b_title)
        b_box.addWidget(self.stage_list)
        mid.addLayout(b_box, 1)

        # C — S4 preview session + S4T texture
        c_box = QVBoxLayout()
        c_title = QLabel("C · preview (S4 + S4T texture)")
        c_title.setObjectName("regionCTitle")
        self.preview_label = QLabel()
        self.preview_label.setObjectName("previewLabel")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image = QLabel()
        self.preview_image.setObjectName("previewImage")
        self.preview_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image.setMinimumHeight(72)
        self.preview_mode = QComboBox()
        self.preview_mode.setObjectName("previewMode")
        self.preview_mode.addItems(["raw", "graded"])
        self.preview_mode.currentTextChanged.connect(self._on_preview_mode)
        self.btn_open_session = QPushButton("Open S4 session")
        self.btn_open_session.setObjectName("btnOpenPreviewSession")
        self.btn_open_session.clicked.connect(self._on_open_session)
        self.btn_reconnect_session = QPushButton("Reconnect")
        self.btn_reconnect_session.setObjectName("btnReconnectPreviewSession")
        self.btn_reconnect_session.clicked.connect(self._on_reconnect_session)
        self.btn_tick_heartbeat = QPushButton("Heartbeat")
        self.btn_tick_heartbeat.setObjectName("btnTickPreviewHeartbeat")
        self.btn_tick_heartbeat.clicked.connect(self._on_tick_heartbeat)
        self.btn_close_session = QPushButton("Close session")
        self.btn_close_session.setObjectName("btnClosePreviewSession")
        self.btn_close_session.clicked.connect(self._on_close_session)
        self.btn_local_dxgi = QPushButton("Local DXGI probe")
        self.btn_local_dxgi.setObjectName("btnLocalDxgiProbe")
        self.btn_local_dxgi.clicked.connect(self._on_local_dxgi)
        self.btn_crossproc = QPushButton("Crossproc DXGI")
        self.btn_crossproc.setObjectName("btnCrossprocDxgi")
        self.btn_crossproc.clicked.connect(self._on_crossproc)
        self.btn_obs_map = QPushButton("Consume OBS mapping")
        self.btn_obs_map.setObjectName("btnConsumeObsMapping")
        self.btn_obs_map.clicked.connect(self._on_obs_mapping)
        self.btn_mock_texture = QPushButton("Bind mock texture")
        self.btn_mock_texture.setObjectName("btnBindMockTexture")
        self.btn_mock_texture.clicked.connect(self._on_mock_texture)
        # Legacy shell frame flag for write-gate demos that still poke has_frame.
        self.chk_frame = QCheckBox("has frame (shell flag)")
        self.chk_frame.setObjectName("chkFrame")
        self.chk_frame.toggled.connect(self._on_frame_toggled)
        c_actions = QHBoxLayout()
        c_actions.addWidget(self.btn_open_session)
        c_actions.addWidget(self.btn_reconnect_session)
        c_actions.addWidget(self.btn_tick_heartbeat)
        c_actions.addWidget(self.btn_close_session)
        c_tex = QHBoxLayout()
        c_tex.addWidget(self.btn_local_dxgi)
        c_tex.addWidget(self.btn_crossproc)
        c_tex.addWidget(self.btn_obs_map)
        c_tex.addWidget(self.btn_mock_texture)
        c_box.addWidget(c_title)
        c_box.addWidget(self.preview_label, 1)
        c_box.addWidget(self.preview_image)
        c_box.addWidget(self.preview_mode)
        c_box.addLayout(c_actions)
        c_box.addLayout(c_tex)
        c_box.addWidget(self.chk_frame)
        mid.addLayout(c_box, 2)

        # D — task panel + grade controls
        d_box = QVBoxLayout()
        d_title = QLabel("D · task panel")
        d_title.setObjectName("regionDTitle")
        self.task_title = QLabel()
        self.task_title.setObjectName("taskTitle")
        self.task_body = QLabel()
        self.task_body.setObjectName("taskBody")
        self.task_body.setWordWrap(True)
        self.grade_panel = GradeControlsPanel()
        self.grade_panel.primary_changed.connect(self._on_primary)
        self.grade_panel.cdl_saturation_changed.connect(self._on_cdl_sat)
        self.grade_panel.lut_changed.connect(self._on_lut)
        self.grade_panel.reset_requested.connect(self._on_grade_reset)
        self.grade_panel.commit_requested.connect(self._on_grade_commit)
        d_box.addWidget(d_title)
        d_box.addWidget(self.task_title)
        d_box.addWidget(self.task_body)
        d_box.addWidget(self.grade_panel)
        d_box.addStretch(1)
        mid.addLayout(d_box, 1)

        outer.addLayout(mid, 1)

        # C2 — local still-image grade preview (no OBS, no camera)
        c2_title = QLabel("C2 · local grade preview (image file; no OBS)")
        c2_title.setObjectName("regionC2Title")
        self.grade_preview = GradeImagePreview()
        self.grade_preview.mode_combo.currentTextChanged.connect(
            self.preview_mode.setCurrentText
        )
        outer.addWidget(c2_title)
        outer.addWidget(self.grade_preview, 2)

        # E — footer
        self.footer = QLabel()
        self.footer.setObjectName("regionEFooter")
        outer.addWidget(self.footer)

        self.claims = QLabel()
        self.claims.setObjectName("claimsLabel")
        outer.addWidget(self.claims)

        reload_btn = QPushButton("Refresh from shell")
        reload_btn.setObjectName("btnRefresh")
        reload_btn.clicked.connect(self.refresh)
        outer.addWidget(reload_btn)

        self._syncing = False

    def refresh(self) -> None:
        vm = self._bridge.view_model()
        self._syncing = True
        try:
            self.setWindowTitle(vm["window_title"])
            self.a_summary.setText(vm["A_top"]["summary"])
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
            self.preview_mode.setCurrentText(preview["mode"])
            self.chk_frame.setChecked(bool(preview["has_frame"]))

            self.task_title.setText(
                f"{vm['D_task']['stage_name']} · {vm['D_task']['title']}"
            )
            if vm["D_task"]["shows_grade_controls"]:
                self.task_body.setText(
                    f"kind={vm['D_task']['kind']} · S2 grade_state.v0 controls below"
                )
            else:
                self.task_body.setText(
                    f"kind={vm['D_task']['kind']}\nno grade controls in this stage"
                )
            self.grade_panel.apply_model(vm["D_task"]["grade"])
            self.grade_preview.set_grade_state(vm["D_task"]["grade"]["state"])
            self.grade_preview.set_mode(preview["mode"])
            self.footer.setText(vm["E_footer"]["summary"])
            claims = vm["claims"]
            self.claims.setText(
                "claims: "
                + ", ".join(f"{key}={value}" for key, value in claims.items())
            )
        finally:
            self._syncing = False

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

    def _on_preview_mode(self, mode: str) -> None:
        if self._syncing or mode not in ("raw", "graded"):
            return
        self._bridge.set_preview_mode(mode)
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
