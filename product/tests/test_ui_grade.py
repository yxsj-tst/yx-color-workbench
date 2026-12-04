"""UI-S2 grade control bridge tests. No OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_state import content_hash, neutral_grade_state  # noqa: E402
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import ProtocolError  # noqa: E402


class GradeBridgeTests(unittest.TestCase):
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

    def test_reset_returns_neutral_with_bumped_revision(self):
        bridge = WorkbenchUiBridge()
        bridge.select_stage(GRADE_STAGE_ID)
        bridge.update_primary(contrast=1.5)
        out = bridge.reset_grade()
        neutral = neutral_grade_state(revision=out["state"]["revision"])
        self.assertEqual(out["state"]["primary"], neutral["primary"])
        self.assertEqual(out["content_hash"], content_hash(neutral))

    def test_commit_to_obs_always_blocked(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.set_target(confirmed=True)
        bridge.set_signal_confirmed(True)
        bridge.set_has_frame(True)
        bridge.select_stage(GRADE_STAGE_ID)
        self.assertTrue(bridge.grade_snapshot()["obs_commit_allowed"])
        with self.assertRaises(ProtocolError):
            bridge.commit_grade_to_obs()


if __name__ == "__main__":
    unittest.main()
