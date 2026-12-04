"""UI bridge tests. No Qt / OBS required."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s3.stages import GRADE_STAGE_ID, STAGES  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import PYSIDE6_VERSION, ProtocolError  # noqa: E402


class BridgeTests(unittest.TestCase):
    def test_view_model_regions_match_docs110(self):
        vm = WorkbenchUiBridge().view_model()
        self.assertEqual(vm["regions"], ["A_top", "B_stages", "C_preview", "D_task", "E_footer"])
        self.assertEqual(len(vm["B_stages"]["stages"]), len(STAGES))
        self.assertFalse(vm["claims"]["isolation_pass"])
        self.assertFalse(vm["claims"]["shared_texture_wired"])
        self.assertTrue(vm["claims"]["shared_texture_gate_wired"])
        self.assertFalse(vm["claims"]["shared_texture_local_dxgi"])
        self.assertTrue(vm["claims"]["preview_session_wired"])
        self.assertFalse(vm["claims"]["customer_install_authorized"])
        self.assertTrue(vm["claims"]["obs_grade_commit_wired"])
        self.assertEqual(vm["C_preview"]["source"], "s4_session")
        self.assertEqual(vm["C_preview"]["reason"], "disconnected")
        self.assertEqual(PYSIDE6_VERSION, "6.8.1")

    def test_select_stage_updates_task_panel_without_write(self):
        bridge = WorkbenchUiBridge()
        vm = bridge.select_stage(GRADE_STAGE_ID)
        self.assertEqual(vm["current_stage_id"], GRADE_STAGE_ID)
        self.assertFalse(vm["can_write_obs"]["allowed"])
        view = bridge.view_model()
        self.assertTrue(view["D_task"]["shows_grade_controls"])
        self.assertTrue(view["D_task"]["grade"]["editable"])
        self.assertFalse(view["D_task"]["grade"]["obs_committed"])
        self.assertEqual(len(view["D_task"]["grade"]["content_hash"]), 64)

    def test_write_gate_true_only_when_ready_grading(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.set_target(confirmed=True, ambiguous=False)
        bridge.set_signal_confirmed(True)
        bridge.set_has_frame(True)
        bridge.select_stage(GRADE_STAGE_ID)
        vm = bridge.view_model()
        self.assertTrue(vm["E_footer"]["can_write_obs"])
        bridge.select_stage(0)
        self.assertFalse(bridge.view_model()["E_footer"]["can_write_obs"])

    def test_invalid_preview_mode_rejected(self):
        bridge = WorkbenchUiBridge()
        with self.assertRaises(ProtocolError):
            bridge.set_preview_mode("hdr")


if __name__ == "__main__":
    unittest.main()
