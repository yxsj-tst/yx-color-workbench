"""S4T shared texture gate tests. No DXGI / OBS / UI."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s4.header import FORMAT_BGRA8_UNORM, FORMAT_RGBA16F_LE  # noqa: E402
from yx_cwb_s4t import (  # noqa: E402
    ProtocolError,
    SharedTextureGate,
    SOURCE_LOCAL_DXGI,
    SOURCE_MOCK,
)


class SharedTextureGateTests(unittest.TestCase):
    def test_publish_bind_live(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=7,
            session_token=100,
            width=1280,
            height=720,
            format_code=FORMAT_BGRA8_UNORM,
            source=SOURCE_MOCK,
        )
        bound = gate.bind_consumer(session_token=100, handle_key=7)
        self.assertEqual(bound["status"], "bound")
        avail = gate.availability()
        self.assertEqual(avail["status"], "live")
        self.assertEqual(avail["handle_key"], 7)
        self.assertEqual(avail["source"], SOURCE_MOCK)

    def test_unknown_handle_and_token_mismatch(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=1,
            session_token=10,
            width=64,
            height=36,
            format_code=FORMAT_RGBA16F_LE,
        )
        self.assertEqual(
            gate.bind_consumer(session_token=10, handle_key=99)["reason"],
            "unknown_handle",
        )
        self.assertEqual(
            gate.bind_consumer(session_token=11, handle_key=1)["reason"],
            "token_mismatch",
        )

    def test_retire_unbinds(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=2,
            session_token=20,
            width=8,
            height=8,
            format_code=FORMAT_BGRA8_UNORM,
            source=SOURCE_LOCAL_DXGI,
        )
        gate.bind_consumer(session_token=20, handle_key=2)
        gate.retire(2)
        self.assertEqual(gate.availability()["reason"], "unbound")
        self.assertEqual(
            gate.bind_consumer(session_token=20, handle_key=2)["reason"],
            "retired",
        )

    def test_consumer_busy_second_session(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=3,
            session_token=30,
            width=16,
            height=16,
            format_code=FORMAT_BGRA8_UNORM,
        )
        gate.publish(
            handle_key=4,
            session_token=40,
            width=16,
            height=16,
            format_code=FORMAT_BGRA8_UNORM,
        )
        gate.bind_consumer(session_token=30, handle_key=3)
        busy = gate.bind_consumer(session_token=40, handle_key=4)
        self.assertEqual(busy["reason"], "consumer_busy")

    def test_reject_duplicate_live_key_and_bad_format(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=5,
            session_token=50,
            width=4,
            height=4,
            format_code=FORMAT_BGRA8_UNORM,
        )
        with self.assertRaises(ProtocolError):
            gate.publish(
                handle_key=5,
                session_token=51,
                width=4,
                height=4,
                format_code=FORMAT_BGRA8_UNORM,
            )
        with self.assertRaises(ProtocolError):
            gate.publish(
                handle_key=6,
                session_token=52,
                width=4,
                height=4,
                format_code=99,
            )

    def test_republish_after_retire(self):
        gate = SharedTextureGate()
        gate.publish(
            handle_key=8,
            session_token=80,
            width=4,
            height=4,
            format_code=FORMAT_BGRA8_UNORM,
        )
        gate.retire(8)
        again = gate.publish(
            handle_key=8,
            session_token=81,
            width=4,
            height=4,
            format_code=FORMAT_BGRA8_UNORM,
            source=SOURCE_LOCAL_DXGI,
        )
        self.assertEqual(again.session_token, 81)
        bound = gate.bind_consumer(session_token=81, handle_key=8)
        self.assertEqual(bound["status"], "bound")


if __name__ == "__main__":
    unittest.main()
