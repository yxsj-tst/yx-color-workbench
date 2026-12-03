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

STAGE_GOLDEN = (
    (0, "接单对接", "确认负责人与调试范围", "record"),
    (1, "设备摸底", "设备与能力说明", "device"),
    (2, "相机与机位", "记录相机/构图（外部）", "record"),
    (3, "灯光布局", "灯光检查与外部待办", "lights"),
    (4, "联动复核", "相机与灯光联动", "record"),
    (5, "OBS 信号", "确认输入解释与中性起点", "signal"),
    (6, "OBS 调色", "一级校正与输出限幅", "grade"),
    (7, "伴侣协同", "直播伴侣外部复核记录", "companion"),
    (8, "验收交付", "客户验收与备份（备份 UI → P6）", "accept"),
)


class StageTableTests(unittest.TestCase):
    def test_nine_stages_full_golden(self):
        self.assertEqual(stage_ids(), tuple(range(9)))
        self.assertEqual(len(STAGES), 9)
        self.assertEqual(GRADE_STAGE_ID, 6)
        for stage, expected in zip(STAGES, STAGE_GOLDEN):
            self.assertEqual(
                (stage.id, stage.name, stage.title, stage.kind),
                expected,
            )
            self.assertEqual(get_stage(stage.id), stage)

    def test_unknown_stage_rejected(self):
        with self.assertRaises(ProtocolError):
            get_stage(99)
        with self.assertRaises(ProtocolError):
            get_stage("6")  # type: ignore[arg-type]


class WriteGateTests(unittest.TestCase):
    def ready_shell(self):
        return WorkbenchShell(
            stage_id=GRADE_STAGE_ID,
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            ambiguous_target=False,
            has_frame=True,
        )

    def test_allows_only_when_grading_and_ready(self):
        shell = self.ready_shell()
        decision = shell.can_write_obs()
        self.assertTrue(decision["allowed"])
        self.assertEqual(decision["reason"], "ok")
        self.assertEqual(shell.snapshot()["can_write_obs"], decision)

    def test_blocks_with_stable_reasons(self):
        cases = [
            ("target", dict(target_confirmed=False, signal_confirmed=False), "target_unconfirmed"),
            ("signal", dict(signal_confirmed=False), "signal_unconfirmed"),
            ("ambiguous", dict(ambiguous_target=True, signal_confirmed=False), "ambiguous_target"),
            ("stage", dict(stage_id=5), "not_grading_stage"),
            ("companion_as_grade_trap", dict(stage_id=7), "not_grading_stage"),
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
            self.assertEqual(shell.snapshot()["can_write_obs"], decision, name)

    def test_disconnected_constructor_rejects_confirms_and_frames(self):
        with self.assertRaises(ProtocolError):
            WorkbenchShell(connected=False, target_confirmed=True)
        with self.assertRaises(ProtocolError):
            WorkbenchShell(connected=False, signal_confirmed=True)
        with self.assertRaises(ProtocolError):
            WorkbenchShell(connected=False, has_frame=True)
        shell = WorkbenchShell(connected=False)
        self.assertEqual(shell.can_write_obs()["reason"], "disconnected")


class StageSwitchTests(unittest.TestCase):
    def test_switch_does_not_grant_write_or_mutate_connection(self):
        # Start disconnected so a mutant that forces connected=True inside
        # select_stage cannot hide behind an already-true baseline.
        shell = WorkbenchShell(stage_id=5, connected=False)
        shell.select_stage(GRADE_STAGE_ID)
        after = shell.snapshot()
        self.assertEqual(after["current_stage_id"], GRADE_STAGE_ID)
        self.assertFalse(after["connected"])
        self.assertEqual(after["can_write_obs"]["reason"], "disconnected")
        self.assertEqual(after["preview"]["reason"], "disconnected")
        self.assertEqual(after["panel"]["kind"], "grade")
        self.assertTrue(after["panel"]["shows_grade_controls"])

        # Fully confirmed grading: stage round-trip must not clear confirms.
        ready = WorkbenchShell(
            stage_id=GRADE_STAGE_ID,
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            ambiguous_target=False,
            has_frame=True,
        )
        before = ready.snapshot()
        self.assertEqual(before["can_write_obs"]["reason"], "ok")
        ready.select_stage(2)
        mid = ready.snapshot()
        self.assertEqual(mid["current_stage_id"], 2)
        self.assertEqual(mid["connected"], True)
        self.assertTrue(mid["target_confirmed"])
        self.assertTrue(mid["signal_confirmed"])
        self.assertFalse(mid["ambiguous_target"])
        self.assertEqual(mid["can_write_obs"]["reason"], "not_grading_stage")
        ready.select_stage(GRADE_STAGE_ID)
        back = ready.snapshot()
        self.assertEqual(back["current_stage_id"], GRADE_STAGE_ID)
        self.assertEqual(back["connected"], before["connected"])
        self.assertEqual(back["target_confirmed"], before["target_confirmed"])
        self.assertEqual(back["signal_confirmed"], before["signal_confirmed"])
        self.assertEqual(back["ambiguous_target"], before["ambiguous_target"])
        self.assertEqual(back["can_write_obs"], before["can_write_obs"])
        self.assertEqual(back["can_write_obs"]["reason"], "ok")
        self.assertEqual(back["preview"], ready.preview())

        # 5→6 with signal still unconfirmed must not grant write.
        pending = WorkbenchShell(
            stage_id=5,
            connected=True,
            target_confirmed=True,
            signal_confirmed=False,
            has_frame=True,
        )
        pending.select_stage(GRADE_STAGE_ID)
        snap = pending.snapshot()
        self.assertFalse(snap["signal_confirmed"])
        self.assertEqual(snap["can_write_obs"]["reason"], "signal_unconfirmed")

    def test_panel_follows_stage_kind(self):
        shell = WorkbenchShell(stage_id=3, connected=True)
        self.assertEqual(shell.snapshot()["panel"]["kind"], "lights")
        shell.select_stage(8)
        snap = shell.snapshot()
        self.assertEqual(snap["panel"]["kind"], "accept")
        self.assertEqual(snap["panel"]["backup_ui"], "p6_placeholder")
        self.assertFalse(snap["layout"]["C_preview"]["multi_node_graph"])

    def test_signal_confirm_preconditions(self):
        # M7 path: disconnected but target already confirmed must still reject.
        disconnected = WorkbenchShell(connected=False)
        disconnected.set_target(confirmed=True)
        with self.assertRaises(ProtocolError):
            disconnected.set_signal_confirmed(True)
        self.assertFalse(disconnected.snapshot()["signal_confirmed"])
        self.assertEqual(disconnected.can_write_obs()["reason"], "disconnected")

        ambiguous = WorkbenchShell(
            connected=True,
            target_confirmed=True,
            ambiguous_target=True,
        )
        with self.assertRaises(ProtocolError):
            ambiguous.set_signal_confirmed(True)

        shell = WorkbenchShell(
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            stage_id=GRADE_STAGE_ID,
        )
        shell.set_target(confirmed=True, ambiguous=True)
        snap = shell.snapshot()
        self.assertFalse(snap["signal_confirmed"])
        self.assertEqual(snap["can_write_obs"]["reason"], "ambiguous_target")

        # Clearing target also clears signal.
        shell.set_target(confirmed=False, ambiguous=False)
        self.assertFalse(shell.snapshot()["signal_confirmed"])


class PreviewTests(unittest.TestCase):
    def test_unavailable_when_disconnected_or_no_frame(self):
        shell = WorkbenchShell(connected=False, preview_mode="graded")
        preview = shell.preview()
        self.assertEqual(preview["status"], "unavailable")
        self.assertEqual(preview["reason"], "disconnected")
        self.assertEqual(preview["mode"], "graded")
        self.assertEqual(shell.snapshot()["preview"], preview)

        shell = WorkbenchShell(connected=True, has_frame=False, preview_mode="raw")
        preview = shell.preview()
        self.assertEqual(preview["status"], "unavailable")
        self.assertEqual(preview["reason"], "no_frame")
        self.assertEqual(shell.snapshot()["preview"], preview)

    def test_live_after_reconnect_requires_new_frame(self):
        shell = WorkbenchShell(
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            has_frame=True,
            preview_mode="graded",
        )
        shell.set_connection(connected=False)
        self.assertEqual(shell.preview()["reason"], "disconnected")
        shell.set_connection(connected=True)
        # Stale frame must not fake live after reconnect.
        self.assertEqual(shell.preview()["reason"], "no_frame")
        with self.assertRaises(ProtocolError):
            WorkbenchShell(connected=False).set_has_frame(True)
        shell.set_has_frame(True)
        self.assertEqual(shell.preview(), {"status": "live", "mode": "graded", "reason": "ok"})

    def test_disconnect_clears_confirmations_and_frame(self):
        shell = WorkbenchShell(
            stage_id=GRADE_STAGE_ID,
            connected=True,
            target_confirmed=True,
            signal_confirmed=True,
            has_frame=True,
        )
        shell.set_connection(connected=False)
        snap = shell.snapshot()
        self.assertFalse(snap["connected"])
        self.assertFalse(snap["target_confirmed"])
        self.assertFalse(snap["signal_confirmed"])
        self.assertEqual(snap["can_write_obs"]["reason"], "disconnected")
        self.assertEqual(snap["preview"]["reason"], "disconnected")
        # Reconnect alone does not restore write authority.
        shell.set_connection(connected=True)
        self.assertEqual(shell.can_write_obs()["reason"], "target_unconfirmed")

    def test_cannot_confirm_signal_without_target(self):
        shell = WorkbenchShell(connected=True, target_confirmed=False)
        with self.assertRaises(ProtocolError):
            shell.set_signal_confirmed(True)

    def test_bool_guards(self):
        shell = WorkbenchShell(connected=True)
        with self.assertRaises(ProtocolError):
            shell.set_connection(connected="yes")  # type: ignore[arg-type]
        with self.assertRaises(ProtocolError):
            shell.set_has_frame(1)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main(verbosity=2)
