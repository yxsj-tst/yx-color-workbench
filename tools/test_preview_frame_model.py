"""Contract tests for the F04 preview frame gate; no OBS, GPU, window or pipe is opened."""
import unittest

from preview_frame_model import Frame, PreviewGate, SCHEMA

SIGNATURE = {"width": 1920, "height": 1080, "color_space": "sdr_rec709", "source_type": "scene_item"}


def frame(seq=1, capture="cap-a", generation=7, stage="graded", produced=1000, width=1920,
          height=1080, fmt="RGBA8", signature=None, revision=3, source="uuid-source"):
    return Frame(
        schema=SCHEMA,
        capture_id=capture,
        frame_seq=seq,
        source_uuid=source,
        input_signature=dict(signature or SIGNATURE),
        stage=stage,
        revision=revision,
        binding_generation=generation,
        produced_at_ms=produced,
        width=width,
        height=height,
        format=fmt,
    )


class PreviewGateTests(unittest.TestCase):
    def setUp(self):
        self.gate = PreviewGate(stale_budget_ms=250, expected={"width": 1920, "height": 1080})
        self.gate.bind("session-1", 7, "cap-a")

    def test_unbound_consumer_gets_no_frame(self):
        gate = PreviewGate()
        verdict = gate.offer(frame(produced=1000), 1000)
        self.assertEqual(verdict, {"kind": "no_frame", "reason": "unbound", "frame_seq": None})

    def test_normal_frame_is_delivered_once(self):
        self.assertEqual(self.gate.offer(frame(seq=1), 1000)["reason"], "delivered")
        self.assertEqual(self.gate.offer(frame(seq=2), 1010)["reason"], "delivered")
        self.assertEqual(self.gate.snapshot()["delivered_frames"], 2)

    def test_stale_frame_is_rejected_without_cache(self):
        verdict = self.gate.offer(frame(seq=1, produced=1000), 1300)
        self.assertEqual(verdict, {"kind": "no_frame", "reason": "stale", "frame_seq": None})
        self.assertEqual(self.gate.offer(frame(seq=2, produced=1250), 1250)["reason"], "delivered")

    def test_frame_exactly_at_budget_is_not_stale(self):
        self.assertEqual(self.gate.offer(frame(seq=1, produced=1000), 1250)["reason"], "delivered")

    def test_duplicate_and_older_sequence_are_rejected(self):
        self.gate.offer(frame(seq=5), 1000)
        self.assertEqual(self.gate.offer(frame(seq=5), 1001)["reason"], "duplicate_or_older")
        self.assertEqual(self.gate.offer(frame(seq=4), 1002)["reason"], "duplicate_or_older")
        self.assertEqual(self.gate.snapshot()["delivered_frames"], 1)

    def test_generation_change_invalidates_until_rebind(self):
        verdict = self.gate.offer(frame(seq=1, generation=8), 1000)
        self.assertEqual(verdict["reason"], "generation_mismatch")
        self.assertTrue(self.gate.snapshot()["invalidated"])
        self.assertEqual(self.gate.offer(frame(seq=2, generation=8), 1001)["reason"], "invalidated")
        self.gate.bind("session-1", 8, "cap-a")
        self.assertEqual(self.gate.offer(frame(seq=1, generation=8), 1002)["reason"], "delivered")

    def test_lagging_old_capture_frame_is_dropped_only(self):
        old = frame(seq=9, capture="cap-old")
        self.assertEqual(self.gate.offer(old, 1000)["reason"], "capture_mismatch")
        self.assertFalse(self.gate.snapshot()["invalidated"])
        self.assertEqual(self.gate.offer(frame(seq=10, capture="cap-a"), 1001)["reason"], "delivered")

    def test_reconnect_never_reuses_old_sequence(self):
        self.gate.offer(frame(seq=42), 1000)
        self.gate.bind("session-2", 7, "cap-b")
        self.assertEqual(self.gate.offer(frame(seq=42, capture="cap-b"), 1001)["reason"], "delivered")
        self.assertEqual(self.gate.offer(frame(seq=1, capture="cap-a"), 1002)["reason"], "capture_mismatch")

    def test_shape_and_format_mismatch_are_rejected(self):
        gate = PreviewGate(expected={"width": 1920, "height": 1080, "format": "RGBA8"})
        gate.bind("s", 7, "cap-a")
        self.assertEqual(gate.offer(frame(width=1280), 1000)["reason"], "shape_mismatch")
        self.assertEqual(gate.offer(frame(height=720), 1001)["reason"], "shape_mismatch")
        self.assertEqual(gate.offer(frame(fmt="RGBA16F"), 1002)["reason"], "shape_mismatch")
        self.assertEqual(self.gate.offer(frame(fmt="RGB8"), 1003)["reason"], "shape_mismatch")

    def test_input_signature_mismatch_is_rejected(self):
        gate = PreviewGate(expected={"input_signature": SIGNATURE})
        gate.bind("s", 7, "cap-a")
        changed = dict(SIGNATURE, color_space="hlg")
        self.assertEqual(gate.offer(frame(signature=changed), 1000)["reason"], "shape_mismatch")

    def test_stage_outside_subscription_is_rejected(self):
        gate = PreviewGate()
        gate.bind("s", 7, "cap-a", stages=["raw"])
        self.assertEqual(gate.offer(frame(stage="graded"), 1000)["reason"], "stage_mismatch")
        self.assertEqual(gate.offer(frame(stage="raw"), 1001)["reason"], "delivered")

    def test_close_stops_delivery_and_issues_no_obs_write(self):
        self.gate.offer(frame(seq=1), 1000)
        self.gate.close()
        self.assertEqual(self.gate.offer(frame(seq=2), 1001)["reason"], "closed")
        self.assertEqual(self.gate.offer(None, 1002)["reason"], "closed")
        snap = self.gate.snapshot()
        self.assertEqual(snap["writes_issued"], 0)
        self.assertEqual(snap["delivered_frames"], 1)

    def test_bind_after_close_stays_closed(self):
        self.gate.close()
        self.assertEqual(self.gate.bind("session-3", 9, "cap-c")["reason"], "closed")
        self.assertFalse(self.gate.snapshot()["bound"])

    def test_missing_frame_field_is_an_error_not_a_default(self):
        with self.assertRaises(ValueError):
            Frame(capture_id="cap-a", frame_seq=1)

    def test_invalid_stale_budget_is_an_error(self):
        with self.assertRaises(ValueError):
            PreviewGate(stale_budget_ms=0)


if __name__ == "__main__":
    unittest.main()
