"""P2-CASE-MAGEWELL-SIGNAL-01 parser and evidence tests; never opens hardware."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from run_p2_case_magewell_signal_probe import build_summary, parse_ffmpeg_probe  # noqa: E402
from verify_p2_case_magewell_signal_evidence import verify_summary  # noqa: E402


def _device() -> dict:
    return {
        "status": "OK",
        "class": "Camera",
        "friendly_name": "USB Capture HDMI 4K Pro",
        "usb_vid": "2935",
        "usb_pid": "0015",
        "driver_provider": "Microsoft",
        "driver_version": "10.0.26100.9711",
        "usb_parent_present": True,
    }


def _raw_probe(ydif: float = 3.2) -> str:
    return f"""Stream #0:0: Video: rawvideo (NV12 / 0x3231564E), nv12(tv, bt470bg/bt709/unknown), 3840x2160, 59.94 fps
[meta] lavfi.signalstats.YDIF=0
[meta] lavfi.signalstats.UDIF=0
[meta] lavfi.signalstats.VDIF=0
[meta] lavfi.signalstats.YBITDEPTH=8
[meta] lavfi.signalstats.YDIF={ydif}
[meta] lavfi.signalstats.UDIF=0.72
[meta] lavfi.signalstats.VDIF=0.71
[meta] lavfi.signalstats.YBITDEPTH=8
0,          0,          0,        1, 12441600, privatehash0
0,          1,          1,        1, 12441600, privatehash1
"""


class P2CaseMagewellSignalEvidenceTests(unittest.TestCase):
    def test_parser_extracts_active_limited_4k_signal(self):
        stream = parse_ffmpeg_probe(_raw_probe())
        self.assertTrue(stream["changing_frames"])
        self.assertEqual(stream["frame_bytes"], 12_441_600)
        self.assertEqual(stream["range"], "tv_limited")

    def test_parser_accepts_extra_filter_sample(self):
        raw = _raw_probe() + """[meta] lavfi.signalstats.YDIF=0
[meta] lavfi.signalstats.UDIF=0
[meta] lavfi.signalstats.VDIF=0
[meta] lavfi.signalstats.YBITDEPTH=8
"""
        stream = parse_ffmpeg_probe(raw)
        self.assertEqual(stream["ydif"], 3.2)
        self.assertTrue(stream["changing_frames"])

    def test_verifier_accepts_honest_summary(self):
        summary = build_summary(
            "unittest",
            _device(),
            parse_ffmpeg_probe(_raw_probe()),
            "review/runtime-private/p2-case-magewell-signal-unittest",
        )
        verify_summary(summary)

    def test_verifier_rejects_claimed_camera_profile(self):
        summary = build_summary(
            "unittest",
            _device(),
            parse_ffmpeg_probe(_raw_probe()),
            "review/runtime-private/p2-case-magewell-signal-unittest",
        )
        summary["picture_profile_confirmed"] = True
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_static_frames(self):
        summary = build_summary(
            "unittest",
            _device(),
            parse_ffmpeg_probe(_raw_probe(0.0)),
            "review/runtime-private/p2-case-magewell-signal-unittest",
        )
        summary["stream"]["udif"] = 0.0
        summary["stream"]["vdif"] = 0.0
        summary["stream"]["changing_frames"] = False
        with self.assertRaises(AssertionError):
            verify_summary(summary)


if __name__ == "__main__":
    unittest.main()
