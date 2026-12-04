"""S4 CWBP session header tests. Never starts OBS, GPU, or UI."""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s4.header import (  # noqa: E402
    DEFAULT_HEARTBEAT_TIMEOUT_MS,
    FORMAT_BGRA8_UNORM,
    FORMAT_RGBA16F_LE,
    HEADER_SIZE,
    MAGIC,
    SHORT_EDGE_MAX,
    SHORT_EDGE_MIN,
    STAGE_GRADED,
    SessionHeader,
    normalize_short_edge,
    pack_header,
    unpack_header,
    validate_header,
)
from yx_cwb_s4.protocol import ProtocolError  # noqa: E402
from yx_cwb_s4.session import (  # noqa: E402
    PreviewSessionConsumer,
    make_live_header,
    new_session_token,
    with_heartbeat,
)

_RAW = struct.Struct("<IIIIIIIIIIQQQQQQIIQQQQ")


def raw_blob(**overrides) -> bytes:
    """Build a 128-byte header without product validate/pack gates."""
    fields = dict(
        magic=MAGIC,
        version=1,
        header_size=HEADER_SIZE,
        flags=1,
        producer_pid=1,
        short_edge=720,
        width=1280,
        height=720,
        format_code=FORMAT_RGBA16F_LE,
        frame_seq=1,
        session_token=111,
        heartbeat_tick_ms=0,
        capture_id_lo=1,
        capture_id_hi=2,
        binding_generation=3,
        revision=4,
        stage=0,
        reserved0=0,
        gpu_handle_key=1,
        sync_state=1,
        reserved1=0,
        reserved2=0,
    )
    fields.update(overrides)
    return _RAW.pack(
        fields["magic"],
        fields["version"],
        fields["header_size"],
        fields["flags"],
        fields["producer_pid"],
        fields["short_edge"],
        fields["width"],
        fields["height"],
        fields["format_code"],
        fields["frame_seq"],
        fields["session_token"],
        fields["heartbeat_tick_ms"],
        fields["capture_id_lo"],
        fields["capture_id_hi"],
        fields["binding_generation"],
        fields["revision"],
        fields["stage"],
        fields["reserved0"],
        fields["gpu_handle_key"],
        fields["sync_state"],
        fields["reserved1"],
        fields["reserved2"],
    )


class HeaderCodecTests(unittest.TestCase):
    def test_round_trip_and_size(self):
        header = make_live_header(
            heartbeat_tick_ms=1000,
            stage=STAGE_GRADED,
            frame_seq=9,
            short_edge=0,
        )
        blob = pack_header(header)
        self.assertEqual(len(blob), HEADER_SIZE)
        # docs/113 constant table: MAGIC=0x43574250 little-endian wire bytes.
        self.assertEqual(blob[:4], struct.pack("<I", MAGIC))
        back = unpack_header(blob)
        self.assertEqual(back, header)
        self.assertEqual(back.magic, MAGIC)
        self.assertEqual(back.stage, STAGE_GRADED)
        self.assertEqual(back.short_edge, 0)
        # Non-zero identity fields survive the shared layout.
        rich = SessionHeader(
            **{
                **header.__dict__,
                "capture_id_lo": 11,
                "capture_id_hi": 22,
                "binding_generation": 33,
                "revision": 44,
                "sync_state": 2,
                "short_edge": 0,
            }
        )
        rich_back = unpack_header(pack_header(rich))
        self.assertEqual(rich_back.capture_id_lo, 11)
        self.assertEqual(rich_back.capture_id_hi, 22)
        self.assertEqual(rich_back.binding_generation, 33)
        self.assertEqual(rich_back.revision, 44)
        self.assertEqual(rich_back.sync_state, 2)

    def test_rejects_illegal_fields_on_pack(self):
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
            pack_header(SessionHeader(**{**good.__dict__, "flags": 2}))
        with self.assertRaises(ProtocolError):
            pack_header(SessionHeader(**{**good.__dict__, "reserved0": 1}))
        with self.assertRaises(ProtocolError):
            unpack_header(b"\x00" * 64)
        with self.assertRaises(ProtocolError):
            unpack_header(pack_header(good) + b"\x00")

    def test_unpack_and_consumer_reject_corrupt_bytes(self):
        # Craft illegal bytes without pack_header (which would refuse first).
        bad_magic = raw_blob(magic=0)
        bad_size = raw_blob(header_size=64)
        bad_version = raw_blob(version=2)
        for blob in (bad_magic, bad_size, bad_version):
            with self.assertRaises(ProtocolError):
                unpack_header(blob)

        consumer = PreviewSessionConsumer()
        consumer.open_session(raw_blob(session_token=999, heartbeat_tick_ms=0))
        for blob in (bad_magic, bad_size, bad_version):
            decision = consumer.availability(blob, now_ms=0)
            self.assertEqual(decision["status"], "unavailable")
            self.assertEqual(decision["reason"], "invalid_header")


class AvailabilityTests(unittest.TestCase):
    def test_heartbeat_and_producer_gates(self):
        consumer = PreviewSessionConsumer(heartbeat_timeout_ms=2000)
        header = make_live_header(heartbeat_tick_ms=1000)
        consumer.open_session(header)
        self.assertEqual(consumer.availability(header, now_ms=1500)["status"], "live")
        # Exact timeout boundary stays live; one ms over is unavailable.
        self.assertEqual(consumer.availability(header, now_ms=3000)["status"], "live")
        self.assertEqual(
            consumer.availability(header, now_ms=3001)["reason"],
            "heartbeat_timeout",
        )

        dead = with_heartbeat(header, tick_ms=3500, producer_alive=False)
        decision = consumer.availability(dead, now_ms=3600)
        self.assertEqual(decision["reason"], "producer_gone")

    def test_default_heartbeat_timeout_is_2000ms(self):
        self.assertEqual(DEFAULT_HEARTBEAT_TIMEOUT_MS, 2000)
        consumer = PreviewSessionConsumer()  # default timeout
        header = make_live_header(heartbeat_tick_ms=0)
        consumer.open_session(header)
        self.assertEqual(consumer.availability(header, now_ms=2000)["status"], "live")
        self.assertEqual(
            consumer.availability(header, now_ms=2001)["reason"],
            "heartbeat_timeout",
        )

    def test_no_frame_when_geometry_or_handle_missing(self):
        both_zero = make_live_header(heartbeat_tick_ms=10, width=0, height=0, gpu_handle_key=1)
        width_zero = make_live_header(heartbeat_tick_ms=10, width=0, height=720, gpu_handle_key=1)
        height_zero = make_live_header(heartbeat_tick_ms=10, width=1280, height=0, gpu_handle_key=1)
        for header in (both_zero, width_zero, height_zero):
            consumer = PreviewSessionConsumer()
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
    def test_short_edge_normalize_and_header_zero_preserved(self):
        self.assertEqual(normalize_short_edge(0), 0)
        self.assertEqual(normalize_short_edge(720), 720)
        self.assertEqual(normalize_short_edge(100), SHORT_EDGE_MIN)
        self.assertEqual(normalize_short_edge(9000), SHORT_EDGE_MAX)
        clamped = make_live_header(heartbeat_tick_ms=1, short_edge=100)
        self.assertEqual(clamped.short_edge, SHORT_EDGE_MIN)
        zero = make_live_header(heartbeat_tick_ms=1, short_edge=0)
        self.assertEqual(zero.short_edge, 0)
        self.assertEqual(unpack_header(pack_header(zero)).short_edge, 0)


class BoundsTests(unittest.TestCase):
    def test_integer_bounds_and_format2(self):
        good = make_live_header(heartbeat_tick_ms=1)
        with self.assertRaises(ProtocolError):
            validate_header(SessionHeader(**{**good.__dict__, "session_token": -1}))
        with self.assertRaises(ProtocolError):
            validate_header(SessionHeader(**{**good.__dict__, "session_token": 2**64}))
        with self.assertRaises(ProtocolError):
            validate_header(SessionHeader(**{**good.__dict__, "width": 2**32}))
        fmt2 = make_live_header(heartbeat_tick_ms=1, format_code=FORMAT_BGRA8_UNORM)
        self.assertEqual(unpack_header(pack_header(fmt2)).format_code, FORMAT_BGRA8_UNORM)


if __name__ == "__main__":
    unittest.main(verbosity=2)
