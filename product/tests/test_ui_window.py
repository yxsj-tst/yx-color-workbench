"""UI window smoke tests. Uses offscreen Qt; never starts OBS."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

os.environ["YX_CWB_UI_OFFSCREEN"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.app import create_app, create_main_window  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402


class WindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_window"])

    def test_window_lists_nine_stages_and_switches_panel(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        self.assertEqual(window.stage_list.count(), 9)
        window.stage_list.setCurrentRow(GRADE_STAGE_ID)
        window.refresh()
        self.assertIn("OBS 调色", window.task_title.text())
        self.assertFalse(window.grade_panel.isHidden())
        self.assertIn("S2 grade_state", window.task_body.text())
        self.assertIn("isolation_pass=False", window.claims.text())
        self.assertIn("obs_grade_commit_wired=True", window.claims.text())
        self.assertIn("preview_session_wired=True", window.claims.text())
        self.assertIn("shared_texture_wired=False", window.claims.text())
        self.assertIn("shared_texture_gate_wired=True", window.claims.text())

    def test_shell_flags_update_footer_write_gate(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.chk_connected.setChecked(True)
        window.chk_target.setChecked(True)
        window.chk_signal.setChecked(True)
        window.chk_frame.setChecked(True)
        window.stage_list.setCurrentRow(GRADE_STAGE_ID)
        window.refresh()
        self.assertIn("write_obs=True", window.footer.text())

    def test_open_s4_session_updates_preview_label(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.chk_connected.setChecked(True)
        window.btn_open_session.click()
        self.assertIn("status=live", window.preview_label.text())
        self.assertIn("S4 session + S4T gate + crossproc", window.preview_label.text())
        self.assertIn("preview=live/ok", window.footer.text())

    def test_mock_texture_button_updates_tex_status(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.chk_connected.setChecked(True)
        window.btn_open_session.click()
        window.btn_mock_texture.click()
        self.assertIn("tex=live/ok", window.preview_label.text())
        self.assertIn("src=mock", window.preview_label.text())

    def test_menu_bar_has_expected_sections(self):
        window = create_main_window(WorkbenchUiBridge())
        titles = [action.text() for action in window.menuBar().actions()]
        for expected in ("文件", "编辑", "视图", "调色", "帮助"):
            self.assertIn(expected, titles)

    def test_session_summary_is_readable_chinese(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.refresh()
        text = window.a_summary.text()
        self.assertIn("OBS", text)
        self.assertIn("目标", text)
        self.assertNotIn("connected=", text)

    def test_undo_button_restores_previous_grade(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.stage_list.setCurrentRow(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.exposure.setValue(0.5)
        window.btn_undo.click()
        self.assertAlmostEqual(
            float(bridge.grade_snapshot()["state"]["primary"]["exposure_ev"]), 0.0, places=6
        )
        window.btn_redo.click()
        self.assertAlmostEqual(
            float(bridge.grade_snapshot()["state"]["primary"]["exposure_ev"]), 0.5, places=6
        )

    def test_grade_spin_updates_hash_via_bridge(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.stage_list.setCurrentRow(GRADE_STAGE_ID)
        window.refresh()
        before = bridge.grade_snapshot()["content_hash"]
        window.grade_panel.exposure.setValue(0.5)
        after = bridge.grade_snapshot()
        self.assertEqual(after["state"]["primary"]["exposure_ev"], 0.5)
        self.assertNotEqual(after["content_hash"], before)
        self.assertIn(after["content_hash"][:12], window.footer.text())

    def test_commit_button_submits_via_s1_path(self):
        bridge = WorkbenchUiBridge()
        window = create_main_window(bridge)
        window.chk_connected.setChecked(True)
        window.chk_target.setChecked(True)
        window.chk_signal.setChecked(True)
        window.chk_frame.setChecked(True)
        window.stage_list.setCurrentRow(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.commit_btn.click()
        self.assertIn("accepted=True", window.grade_panel.obs_note.text())


if __name__ == "__main__":
    unittest.main()
