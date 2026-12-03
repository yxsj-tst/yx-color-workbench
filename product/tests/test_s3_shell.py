"""S3 workbench shell tests. Never starts OBS or UI toolkits."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s3.protocol import ProtocolError  # noqa: E402
from yx_cwb_s3.shell import WorkbenchShell  # noqa: E402
from yx_cwb_s3.stages import GRADE_STAGE_ID, STAGES, get_stage, stage_ids  # noqa: E402


class StageTableTests(unittest.TestCase):
    def test_nine_stages_stable_order(self):
        self.assertEqual(stage_ids(), tuple(range(9)))
        self.assertEqual(len(STAGES), 9)
        self.assertEqual(STAGES[0].name, "接单对接")
        self.assertEqual(STAGES[5].kind, "signal")
        self.assertEqual(STAGES[6].kind, "grade")
        self.assertEqual(STAGES[8].kind, "accept")
        self.assertEqual(GRADE_STAGE_ID, 6)
        self.assertEqual(get_stage(6).name, "OBS 调色")

    def test_unknown_stage_rejected(self):
        with self.assertRaises(ProtocolError):
            get_stage(99)
        with self.assertRaises(ProtocolError):
            get_stage("6")  # type: ignore[arg-type]


class WriteGateTests(unittest.TestCase):
    def ready_shell(self):
        shell = WorkbenchShell(
            stage_id=GRADE_STAGE_ID,
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            ambiguous_target=False,
            has_frame=True,
        )
        return shell

    def test_allows_only_when_grading_and_ready(self):
        shell = self.ready_shell()
        decision = shell.can_write_obs()
        self.assertTrue(decision["allowed"])
        self.assertEqual(decision["reason"], "ok")

    def test_blocks_with_stable_reasons(self):
        cases = [
            ("disconnected", dict(connected=False), "disconnected"),
            ("target", dict(target_confirmed=False), "target_unconfirmed"),
            ("signal", dict(signal_confirmed=False), "signal_unconfirmed"),
            ("ambiguous", dict(ambiguous_target=True, signal_confirmed=False), "ambiguous_target"),
            ("stage", dict(stage_id=5), "not_grading_stage"),
        ]
        for name, kwargs, reason in cases:
            base = dict(
                stage_id=GRADE_STAGE_ID,
                connected=True,
                target_confirmed=True,
                signal_confirmed=True,
                ambiguous_target=False,
            )
            base.update(kwargs)
            shell = WorkbenchShell(**base)
            decision = shell.can_write_obs()
            self.assertFalse(decision["allowed"], name)
            self.assertEqual(decision["reason"], reason, name)


class StageSwitchTests(unittest.TestCase):
    def test_switch_does_not_grant_write_or_confirm_signal(self):
        shell = WorkbenchShell(
            stage_id=5,
            connected=True,
            target_confirmed=True,
            signal_confirmed=False,
        )
        before = shell.snapshot()
        shell.select_stage(GRADE_STAGE_ID)
        after = shell.snapshot()
        self.assertEqual(after["current_stage_id"], GRADE_STAGE_ID)
        self.assertFalse(after["signal_confirmed"])
        self.assertEqual(after["can_write_obs"]["reason"], "signal_unconfirmed")
        self.assertEqual(after["panel"]["kind"], "grade")
        self.assertTrue(after["panel"]["shows_grade_controls"])
        self.assertEqual(before["signal_confirmed"], False)

    def test_panel_follows_stage_kind(self):
        shell = WorkbenchShell(stage_id=3)
        self.assertEqual(shell.snapshot()["panel"]["kind"], "lights")
        shell.select_stage(8)
        snap = shell.snapshot()
        self.assertEqual(snap["panel"]["kind"], "accept")
        self.assertEqual(snap["panel"]["backup_ui"], "p6_placeholder")
        self.assertFalse(snap["layout"]["C_preview"]["multi_node_graph"])


class PreviewTests(unittest.TestCase):
    def test_unavailable_when_disconnected_or_no_frame(self):
        shell = WorkbenchShell(connected=False, has_frame=True, preview_mode="graded")
        preview = shell.preview()
        self.assertEqual(preview["status"], "unavailable")
        self.assertEqual(preview["reason"], "disconnected")
        self.assertEqual(preview["mode"], "graded")

        shell = WorkbenchShell(connected=True, has_frame=False, preview_mode="raw")
        preview = shell.preview()
        self.assertEqual(preview["status"], "unavailable")
        self.assertEqual(preview["reason"], "no_frame")

    def test_live_after_reconnect_with_frame(self):
        shell = WorkbenchShell(connected=False, has_frame=False, preview_mode="raw")
        shell.set_connection(connected=True)
        shell.set_has_frame(True)
        shell.set_preview_mode("graded")
        preview = shell.preview()
        self.assertEqual(preview, {"status": "live", "mode": "graded", "reason": "ok"})

    def test_disconnect_clears_confirmations(self):
        shell = WorkbenchShell(
            stage_id=GRADE_STAGE_ID,
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
        )
        shell.set_connection(connected=False)
        snap = shell.snapshot()
        self.assertFalse(snap["connected"])
        self.assertFalse(snap["target_confirmed"])
        self.assertFalse(snap["signal_confirmed"])
        self.assertEqual(snap["can_write_obs"]["reason"], "disconnected")

    def test_cannot_confirm_signal_without_target(self):
        shell = WorkbenchShell(connected=True, target_confirmed=False)
        with self.assertRaises(ProtocolError):
            shell.set_signal_confirmed(True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
