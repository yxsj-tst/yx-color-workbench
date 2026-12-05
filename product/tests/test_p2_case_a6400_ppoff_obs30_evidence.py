"""Offline verifier tests for the isolated a6400 PP Off OBS 30 probe."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from run_p2_case_a6400_ppoff_obs30_probe import build_summary  # noqa: E402
from verify_p2_case_a6400_ppoff_obs30_evidence import verify_summary  # noqa: E402


def _summary() -> dict:
    settings = {
        "res_type": 1,
        "resolution": "3840x2160",
        "frame_interval": 166833,
        "video_format": 201,
        "color_space": 0,
        "color_range": 0,
        "buffering": False,
    }
    return build_summary(
        "unittest",
        settings,
        """win-dshow.dll loaded
Loaded scenes:
[DShow Device: 'P2 a6400 PP Off via Magewell'] settings updated:
    video device: USB Capture HDMI 4K Pro
    resolution: 3840x2160
    fps: 59.94 (interval: 166833)
    format: NV12
    buffering: disabled
""",
        "review/runtime-private/p2-case-a6400-ppoff-obs30-unittest",
    )


class P2CaseA6400PpOffObs30EvidenceTests(unittest.TestCase):
    def test_accepts_bounded_summary(self):
        verify_summary(_summary())

    def test_rejects_claimed_infoframe(self):
        summary = _summary()
        summary["hdmi_infoframe_confirmed"] = True
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_rejects_customer_obs(self):
        summary = _summary()
        summary["customer_obs_touched"] = True
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_rejects_dshow_error(self):
        summary = build_summary(
            "unittest",
            _summary()["obs"]["saved_settings"],
            "win-dshow.dll failed to open\nLoaded scenes:\n",
            "review/runtime-private/p2-case-a6400-ppoff-obs30-unittest",
        )
        with self.assertRaises(AssertionError):
            verify_summary(summary)


if __name__ == "__main__":
    unittest.main()
