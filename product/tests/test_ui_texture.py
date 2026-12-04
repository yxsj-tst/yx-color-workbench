"""UI-S5 texture bridge tests. Gate always; DXGI only when exe present."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.protocol import ProtocolError  # noqa: E402
from yx_cwb_ui.texture_path import UiTexturePath  # noqa: E402

_PROBE = ROOT / "review" / "runtime-private" / "s4t-dxgi-shared-roundtrip.exe"


class TextureBridgeTests(unittest.TestCase):
    def test_claims_gate_wired_texture_not_obs(self):
        vm = WorkbenchUiBridge().view_model()
        self.assertTrue(vm["claims"]["shared_texture_gate_wired"])
        self.assertFalse(vm["claims"]["shared_texture_wired"])
        self.assertFalse(vm["claims"]["shared_texture_local_dxgi"])
        self.assertFalse(vm["C_preview"]["texture"]["obs_producer"])

    def test_mock_texture_requires_live_session(self):
        bridge = WorkbenchUiBridge()
        with self.assertRaises(ProtocolError):
            bridge.bind_mock_texture()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=10, with_frame=True)
        out = bridge.bind_mock_texture()
        self.assertEqual(out["status"], "live")
        self.assertEqual(out["source"], "mock")
        vm = bridge.view_model()
        self.assertEqual(vm["C_preview"]["texture"]["status"], "live")

    def test_close_session_clears_texture(self):
        bridge = WorkbenchUiBridge()
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=10, with_frame=True)
        bridge.bind_mock_texture()
        bridge.close_preview_session()
        self.assertEqual(bridge.texture_snapshot()["reason"], "unbound")

    @unittest.skipUnless(_PROBE.is_file(), "local DXGI probe exe not built")
    def test_local_dxgi_probe_binds_pixels(self):
        bridge = WorkbenchUiBridge(
            texture_path=UiTexturePath(probe_exe=_PROBE),
        )
        bridge.set_connection(connected=True)
        bridge.open_preview_session(now_ms=20, with_frame=True)
        out = bridge.run_local_dxgi_probe(width=64, height=36)
        self.assertTrue(out["local_dxgi_ok"])
        self.assertEqual(out["status"], "live")
        self.assertEqual(out["source"], "local_dxgi")
        pixels = bridge.texture_pixels_bgra8()
        self.assertIsNotNone(pixels)
        data, w, h = pixels
        self.assertEqual((w, h), (64, 36))
        self.assertEqual(len(data), 64 * 36 * 4)
        vm = bridge.view_model()
        self.assertTrue(vm["claims"]["shared_texture_local_dxgi"])
        self.assertFalse(vm["claims"]["shared_texture_wired"])


if __name__ == "__main__":
    unittest.main()
