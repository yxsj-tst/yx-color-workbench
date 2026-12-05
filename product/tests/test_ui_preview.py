"""UI-S4 preview session bridge tests. No GPU / OBS / shared texture."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s4 import DEFAULT_HEARTBEAT_TIMEOUT_MS  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import ProtocolError  # noqa: E402


class PreviewSessionBridgeTests(unittest.TestCase):
    def test_open_live_session_when_connected(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        out = bridge.open_preview_session(now_ms=1000, with_frame=True)
        self.assertEqual(out["status"], "live")
        self.assertEqual(out["reason"], "ok")
        self.assertTrue(out["session_open"])
        self.assertTrue(out["has_frame"])
        self.assertIsInstance(out["session_token"], int)
        vm = bridge.view_model()
        self.assertEqual(vm["C_preview"]["status"], "live")
        self.assertEqual(vm["C_preview"]["source"], "s4_session")
        self.assertIn("S4 session + S4T gate + crossproc DXGI", vm["C_preview"]["placeholder"])
        self.assertTrue(vm["claims"]["preview_session_wired"])
        self.assertFalse(vm["claims"]["shared_texture_wired"])
        self.assertFalse(vm["claims"]["shared_texture_obs_producer"])

    def test_disconnected_overrides_s4_live(self):
        bridge = WorkbenchUiBridge()
        bridge.open_preview_session(now_ms=500, with_frame=True)
        vm = bridge.view_model()
        self.assertEqual(vm["C_preview"]["status"], "unavailable")
        self.assertEqual(vm["C_preview"]["reason"], "disconnected")
        self.assertTrue(vm["C_preview"]["session_open"])

    def test_reconnect_rejects_reuse_and_accepts_new_token(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        first = bridge.open_preview_session(now_ms=10, with_frame=True)
        token1 = first["session_token"]
        second = bridge.reconnect_preview_session(now_ms=20, with_frame=True)
        self.assertNotEqual(second["session_token"], token1)
        self.assertEqual(second["status"], "live")

    def test_heartbeat_timeout_marks_unavailable(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=100, with_frame=True)
        late = bridge.preview_snapshot(now_ms=100 + DEFAULT_HEARTBEAT_TIMEOUT_MS + 1)
        self.assertEqual(late["status"], "unavailable")
        self.assertEqual(late["reason"], "heartbeat_timeout")

    def test_tick_keeps_session_live(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        opened = bridge.open_preview_session(now_ms=100, with_frame=True)
        seq = opened["frame_seq"]
        ticked = bridge.tick_preview_heartbeat(now_ms=200, bump_frame=True)
        self.assertEqual(ticked["status"], "live")
        self.assertEqual(ticked["frame_seq"], seq + 1)

    def test_close_returns_unbound(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=50, with_frame=True)
        closed = bridge.close_preview_session()
        self.assertEqual(closed["reason"], "unbound")
        self.assertFalse(closed["session_open"])
        # Can open again after close.
        again = bridge.open_preview_session(now_ms=60, with_frame=True)
        self.assertEqual(again["status"], "live")

    def test_open_without_frame_is_unavailable_no_frame(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        out = bridge.open_preview_session(now_ms=10, with_frame=False)
        self.assertEqual(out["status"], "unavailable")
        self.assertEqual(out["reason"], "no_frame")

    def test_producer_gone(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=10, with_frame=True)
        gone = bridge.tick_preview_heartbeat(now_ms=20, producer_alive=False)
        self.assertEqual(gone["status"], "unavailable")
        self.assertEqual(gone["reason"], "producer_gone")

    def test_tick_before_open_rejected(self):
        bridge = WorkbenchUiBridge()
        with self.assertRaises(ProtocolError):
            bridge.tick_preview_heartbeat(now_ms=1)

    def test_passive_timeout_resyncs_shell_preview(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=100, with_frame=True)
        self.assertEqual(bridge.snapshot()["preview"]["status"], "live")
        late = bridge.preview_snapshot(now_ms=100 + DEFAULT_HEARTBEAT_TIMEOUT_MS + 1)
        self.assertEqual(late["reason"], "heartbeat_timeout")
        self.assertEqual(bridge.snapshot()["preview"]["status"], "unavailable")
        self.assertEqual(late["shell_preview"]["status"], "unavailable")

    def test_close_rejects_retired_token_reuse(self):
        from yx_cwb_s4 import make_live_header

        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        opened = bridge.open_preview_session(now_ms=10, with_frame=True)
        token = opened["session_token"]
        header = make_live_header(session_token=token, heartbeat_tick_ms=10)
        bridge.close_preview_session()
        with self.assertRaises(ProtocolError):
            bridge.preview_session.open(header, now_ms=20)

    def test_preview_mode_updates_open_session_stage(self):
        from yx_cwb_s4 import STAGE_GRADED, STAGE_RAW

        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=10, with_frame=True)
        self.assertEqual(bridge.preview_snapshot(now_ms=10)["stage"], STAGE_RAW)
        bridge.set_preview_mode("graded")
        snap = bridge.preview_snapshot(now_ms=10)
        self.assertEqual(snap["mode"], "graded")
        self.assertEqual(snap["stage"], STAGE_GRADED)


if __name__ == "__main__":
    unittest.main()
