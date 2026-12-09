"""UI-S2 grade control bridge tests. No OBS."""

from __future__ import annotations

import sys
import unittest
import uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA_V16,
    content_hash,
    neutral_grade_state,
    neutral_grade_state_v16,
)
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import ProtocolError  # noqa: E402
from yx_cwb_ui.runtime_path import RuntimeWritePath  # noqa: E402


class GradeBridgeTests(unittest.TestCase):
    def test_constructor_upgrades_legacy_state_to_runtime_schema(self):
        bridge = WorkbenchUiBridge(grade_state=neutral_grade_state(revision=7))
        state = bridge.grade_snapshot()["state"]
        self.assertEqual(state["schema"], SCHEMA_V16)
        self.assertEqual(state["revision"], 7)

    def test_rejects_edits_outside_grade_stage(self):
        bridge = WorkbenchUiBridge()
        with self.assertRaises(ProtocolError):
            bridge.update_primary(exposure_ev=0.5)

    def test_updates_primary_and_hash_in_grade_stage(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        before = bridge.grade_snapshot()
        after = bridge.update_primary(exposure_ev=0.25)
        self.assertEqual(after["state"]["primary"]["exposure_ev"], 0.25)
        self.assertEqual(after["state"]["revision"], before["state"]["revision"] + 1)
        self.assertNotEqual(after["content_hash"], before["content_hash"])
        self.assertEqual(after["content_hash"], content_hash(after["state"]))
        self.assertFalse(after["obs_committed"])

    def test_updates_input_output_and_cdl_vectors(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        after = bridge.update_input(gamma=1.2, gain=1.1)
        self.assertAlmostEqual(after["state"]["input"]["gamma"], 1.2)
        self.assertAlmostEqual(after["state"]["input"]["gain"], 1.1)
        after = bridge.update_output(softclip=0.1)
        self.assertAlmostEqual(after["state"]["output"]["softclip"], 0.1)
        after = bridge.update_cdl_vector("slope", 0, 1.05)
        self.assertAlmostEqual(after["state"]["cdl"]["slope"][0], 1.05)
        with self.assertRaises(ProtocolError):
            bridge.update_cdl_vector("bogus", 0, 1.0)
        with self.assertRaises(ProtocolError):
            bridge.update_input(serial_number=1)

    def test_undo_redo_roundtrip(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.update_primary(exposure_ev=0.5)
        self.assertTrue(bridge.grade_snapshot()["can_undo"])
        bridge.undo_grade()
        self.assertAlmostEqual(
            float(bridge.grade_snapshot()["state"]["primary"]["exposure_ev"]), 0.0, places=6
        )
        bridge.redo_grade()
        self.assertAlmostEqual(
            float(bridge.grade_snapshot()["state"]["primary"]["exposure_ev"]), 0.5, places=6
        )
        with self.assertRaises(ProtocolError):
            bridge.redo_grade()

    def test_export_load_state_roundtrip(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.update_primary(exposure_ev=0.4)
        bridge.update_curve("master", [[0.0, 0.0], [0.5, 0.3], [1.0, 1.0]])
        exported = bridge.export_grade_state()
        other = WorkbenchUiBridge()
        other.select_stage(GRADE_STAGE_ID)
        other.load_grade_state(exported)
        self.assertEqual(
            other.grade_snapshot()["content_hash"], bridge.grade_snapshot()["content_hash"]
        )
        self.assertEqual(other.grade_snapshot()["state"]["curve"]["master"], [[0.0, 0.0], [0.5, 0.3], [1.0, 1.0]])

    def test_load_rejects_invalid_state(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        with self.assertRaises(ProtocolError):
            bridge.load_grade_state({"schema": "nope"})

    def test_reset_returns_neutral_with_bumped_revision(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.update_primary(contrast=1.5)
        out = bridge.reset_grade()
        neutral = neutral_grade_state_v16(revision=out["state"]["revision"])
        self.assertEqual(out["state"]["primary"], neutral["primary"])
        self.assertEqual(out["content_hash"], content_hash(neutral))

    def test_commit_to_obs_accepted_through_s1_write_path(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.set_target(confirmed=True)
        bridge.set_signal_confirmed(True)
        bridge.set_has_frame(True)
        bridge.select_stage(GRADE_STAGE_ID)
        self.assertTrue(bridge.grade_snapshot()["obs_commit_allowed"])
        msg = bridge.commit_grade_to_obs()
        self.assertEqual(msg["outcome"], "accepted")
        self.assertEqual(msg["reason"], "awaiting_save_confirmation")
        snap = bridge.grade_snapshot()
        self.assertTrue(snap["obs_committed"])

    def test_commit_rejected_when_gate_blocked(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        msg = bridge.commit_grade_to_obs()
        self.assertEqual(msg["outcome"], "rejected")
        self.assertEqual(msg["reason"], "disconnected")

    def test_runtime_path_commit_skips_native_when_disconnected(self):
        binding = {
            "installation_id": str(uuid.uuid4()),
            "obs_context_id": str(uuid.uuid4()),
            "obs_source_uuid": str(uuid.uuid4()),
            "filter_instance_id": str(uuid.uuid4()),
        }
        path = RuntimeWritePath(
            pipe_name=r"\\.\pipe\test-f02",
            binding=binding,
            expected_server={
                "pid": 1,
                "creation_time": 1,
                "terminal_session": 0,
                "integrity_rid": 8192,
            },
            input_semantics_hash="d" * 64,
        )
        path.connected = True

        class FakeClient:
            hello = {"write_permit": True, "binding_generation": 0}

            def send_json(self, *_args, **_kwargs):
                raise AssertionError("native submit must not run when gate blocks")

            def close(self):
                return None

        path._client = FakeClient()
        path._hello = dict(FakeClient.hello)
        bridge = WorkbenchUiBridge(write_path=path)
        bridge.select_stage(GRADE_STAGE_ID)
        msg = bridge.commit_grade_to_obs()
        self.assertEqual(msg["outcome"], "rejected")
        self.assertEqual(msg["reason"], "disconnected")

    def test_runtime_path_submit_honors_sync_gate_when_connected(self):
        binding = {
            "installation_id": str(uuid.uuid4()),
            "obs_context_id": str(uuid.uuid4()),
            "obs_source_uuid": str(uuid.uuid4()),
            "filter_instance_id": str(uuid.uuid4()),
        }
        path = RuntimeWritePath(
            pipe_name=r"\\.\pipe\test-f02-gate",
            binding=binding,
            expected_server={
                "pid": 1,
                "creation_time": 1,
                "terminal_session": 0,
                "integrity_rid": 8192,
            },
            input_semantics_hash="e" * 64,
        )
        from yx_cwb_s1.write_gate import WriteGateInput

        path.connected = True
        path.sync_gate(
            WriteGateInput(
                connected=True,
                target_confirmed=False,
                signal_confirmed=True,
                grading_stage_active=True,
            )
        )
        out = path.submit_grade_state_hash(
            grade_state_sha256="f" * 64,
            expected_revision=0,
        )
        self.assertEqual(out["outcome"], "rejected")
        self.assertEqual(out["reason"], "target_unconfirmed")


if __name__ == "__main__":
    unittest.main()
