"""S4P producer publish protocol tests. No DXGI/OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s4 import FORMAT_BGRA8_UNORM, make_live_header  # noqa: E402
from yx_cwb_s4p import (  # noqa: E402
    MAPPING_NAME,
    MAPPING_SIZE,
    ProtocolError,
    SOURCE_CROSSPROC,
    decode_publish,
    encode_publish,
    publish_snapshot,
)


class PublishProtocolTests(unittest.TestCase):
    def test_round_trip_publish_blob(self):
        header = make_live_header(
            heartbeat_tick_ms=100,
            width=64,
            height=36,
            gpu_handle_key=0x1234,
            format_code=FORMAT_BGRA8_UNORM,
        )
        blob = encode_publish(header)
        self.assertEqual(len(blob), MAPPING_SIZE)
        back = decode_publish(blob)
        self.assertEqual(back.gpu_handle_key, 0x1234)
        self.assertEqual(back.width, 64)

    def test_rejects_zero_handle(self):
        header = make_live_header(
            heartbeat_tick_ms=1,
            width=8,
            height=8,
            gpu_handle_key=0,
        )
        with self.assertRaises(ProtocolError):
            encode_publish(header)

    def test_publish_snapshot_fields(self):
        header = make_live_header(
            heartbeat_tick_ms=5,
            width=16,
            height=9,
            gpu_handle_key=99,
            format_code=FORMAT_BGRA8_UNORM,
        )
        snap = publish_snapshot(header, source=SOURCE_CROSSPROC)
        self.assertEqual(snap["mapping_name"], MAPPING_NAME)
        self.assertEqual(snap["source"], SOURCE_CROSSPROC)
        self.assertEqual(snap["gpu_handle_key"], 99)
        self.assertEqual(len(snap["blob_sha16"]), 16)


if __name__ == "__main__":
    unittest.main()
