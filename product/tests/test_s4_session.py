"""S4 CWBP session header tests. Never starts OBS, GPU, or UI."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s4.header import (  # noqa: E402
    HEADER_SIZE,
    MAGIC,
    SHORT_EDGE_MAX,
    SHORT_EDGE_MIN,
    STAGE_GRADED,
    SessionHeader,
    normalize_short_edge,
    pack_header,
    unpack_header,
)
from yx_cwb_s4.protocol import ProtocolError  # noqa: E402
from yx_cwb_s4.session import (  # noqa: E402
    PreviewSessionConsumer,
    make_live_header,
    new_session_token,
    with_heartbeat,
)


class HeaderCodecTests(unittest.TestCase):
    def test_round_trip_and_size(self):
        header = make_live_header(heartbeat_tick_ms=1000, stage=STAGE_GRADED, frame_seq=9)
        blob = pack_header(header)
        self.assertEqual(len(blob), HEADER_SIZE)
        back = unpack_header(blob)
        self.assertEqual(back, header)
        self.assertEqual(back.magic, MAGIC)
        self.assertEqual(back.stage, STAGE_GRADED)

    def test_rejects_illegal_fields(self):
        good = make_live_header(heartbeat_tick_ms=10)
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "magic": 0}))
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "version": 2}))
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "session_token": 0}))
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "format_code": 99}))
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "stage": 3}))
        with self.assertRaises(ProtocolError):
            unpack_header(b"\x00" * 64)
        with self.assertRaises(ProtocolError):
            unpack_header(pack_header(good) + b"\x00")


class AvailabilityTests(unittest.TestCase):
    def test_heartbeat_and_producer_gates(self):
        consumer = PreviewSessionConsumer(heartbeat_timeout_ms=2000)
        header = make_live_header(heartbeat_tick_ms=1000)
        consumer.open_session(header)
        self.assertEqual(consumer.availability(header, now_ms=1500)["status"], "live")

        stale = with_heartbeat(header, tick_ms=1000)
        decision = consumer.availability(stale, now_ms=4000)
        self.assertEqual(decision["status"], "unavailable")
        self.assertEqual(decision["reason"], "heartbeat_timeout")

        dead = with_heartbeat(header, tick_ms=3500, producer_alive=False)
        decision = consumer.availability(dead, now_ms=3600)
        self.assertEqual(decision["reason"], "producer_gone")

    def test_no_frame_when_geometry_or_handle_missing(self):
        consumer = PreviewSessionConsumer()
        header = make_live_header(heartbeat_tick_ms=10, width=0, height=0, gpu_handle_key=1)
        consumer.open_session(header)
        self.assertEqual(consumer.availability(header, now_ms=10)["reason"], "no_frame")

        headed = make_live_header(heartbeat_tick_ms=10, width=1280, height=720, gpu_handle_key=0)
        consumer2 = PreviewSessionConsumer()
        consumer2.open_session(headed)
        self.assertEqual(consumer2.availability(headed, now_ms=10)["reason"], "no_frame")


class TokenTests(unittest.TestCase):
    def test_reconnect_requires_new_token(self):
        consumer = PreviewSessionConsumer()
        first = make_live_header(heartbeat_tick_ms=1, session_token=111)
        consumer.open_session(first)
        with self.assertRaises(ProtocolError):
            consumer.reconnect(first)
        with self.assertRaises(ProtocolError):
            consumer.open_session(first)

        second = make_live_header(heartbeat_tick_ms=2, session_token=222)
        consumer.reconnect(second)
        self.assertEqual(consumer.active_token, 222)
        # Retired token cannot be rebound even via open_session.
        with self.assertRaises(ProtocolError):
            consumer.open_session(first)
        mismatch = make_live_header(heartbeat_tick_ms=3, session_token=111)
        self.assertEqual(consumer.availability(mismatch, now_ms=3)["reason"], "token_mismatch")

    def test_new_token_never_zero_and_avoids_forbidden(self):
        tokens = {new_session_token(forbidden=7) for _ in range(40)}
        self.assertNotIn(0, tokens)
        self.assertNotIn(7, tokens)


class ShortEdgeTests(unittest.TestCase):
    def test_short_edge_normalize(self):
        self.assertEqual(normalize_short_edge(0), 0)
        self.assertEqual(normalize_short_edge(720), 720)
        self.assertEqual(normalize_short_edge(100), SHORT_EDGE_MIN)
        self.assertEqual(normalize_short_edge(9000), SHORT_EDGE_MAX)
        header = make_live_header(heartbeat_tick_ms=1, short_edge=100)
        self.assertEqual(header.short_edge, SHORT_EDGE_MIN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
