"""P2-CASE-MAGEWELL-SIGNAL-01 parser and evidence tests; never opens hardware.

These tests pin the fail-closed contract that the first independent review and
QA rejected: non-zero command exits are failures, the statistics parser accepts
exactly one sample per muxed frame, the six-frame window tolerates the repeated
source frames the alpha 6400 produces at 59.94, the generation step runs the
verifier before publishing, and the verifier rejects any field outside the
published schema.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from run_p2_case_magewell_signal_probe import (  # noqa: E402
    _run,
    build_summary,
    collect_pnp,
    parse_ffmpeg_probe,
)
from verify_p2_case_magewell_signal_evidence import verify_summary  # noqa: E402

RUN_ID = "unittest"
PRIVATE_REF = f"review/runtime-private/p2-case-magewell-signal-{RUN_ID}"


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


def _pnp_json(vid: str = "2935", pid: str = "0015") -> str:
    return json.dumps(
        {
            "Status": "OK",
            "Class": "Camera",
            "FriendlyName": "USB Capture HDMI 4K Pro",
            "InstanceId": f"USB\\VID_{vid}&PID_{pid}\\7&1A2B3C4D&0&01",
            "DriverVersion": "10.0.26100.9711",
            "DriverProvider": "Microsoft",
            "Parent": "USB\\ROOT_HUB30\\4&2F0A1B2C&0&0",
        }
    )


def _stream_line() -> str:
    return (
        "Stream #0:0: Video: rawvideo (NV12 / 0x3231564E), "
        "nv12(tv, bt470bg/bt709/unknown), 3840x2160, 59.94 fps\n"
    )


def _stats_block(ydif: float = 0.0, udif: float = 0.0, vdif: float = 0.0) -> str:
    return (
        f"[meta] lavfi.signalstats.YDIF={ydif}\n"
        f"[meta] lavfi.signalstats.UDIF={udif}\n"
        f"[meta] lavfi.signalstats.VDIF={vdif}\n"
        "[meta] lavfi.signalstats.YBITDEPTH=8\n"
    )


def _frame_line(index: int, size: int = 12_441_600) -> str:
    return f"0,          0,          0,        1, {size}, privatehash{index}\n"


def _duplicate_pairs(ydif: float = 3.2) -> tuple[tuple[float, float, float], ...]:
    # Observed cadence: live source frame, exact repeat, live, repeat, live.
    return (
        (ydif, 0.72, 0.71),
        (0.0, 0.0, 0.0),
        (ydif, 0.72, 0.71),
        (0.0, 0.0, 0.0),
        (ydif, 0.72, 0.71),
    )


def _raw_probe(ydif: float = 3.2, diffs=None) -> str:
    deltas = _duplicate_pairs(ydif) if diffs is None else diffs
    blocks = [_stats_block()] + [_stats_block(*delta) for delta in deltas]
    frames = "".join(_frame_line(index) for index in range(len(deltas) + 1))
    return _stream_line() + "".join(blocks) + frames


def _summary() -> dict:
    return build_summary(
        RUN_ID,
        _device(),
        parse_ffmpeg_probe(_raw_probe()),
        PRIVATE_REF,
    )


class P2CaseMagewellSignalEvidenceTests(unittest.TestCase):
    def test_parser_extracts_active_limited_4k_signal(self):
        stream = parse_ffmpeg_probe(_raw_probe())
        self.assertTrue(stream["changing_frames"])
        self.assertEqual(stream["frames_read"], 6)
        self.assertEqual(stream["identical_consecutive_pairs"], 2)
        self.assertEqual(stream["frame_bytes"], 12_441_600)
        self.assertEqual(stream["range"], "tv_limited")
        self.assertEqual(stream["ydif"], 3.2)

    def test_parser_marks_static_window(self):
        stream = parse_ffmpeg_probe(
            _raw_probe(diffs=((0.0, 0.0, 0.0),) * 5)
        )
        self.assertFalse(stream["changing_frames"])
        self.assertEqual(stream["identical_consecutive_pairs"], 5)

    def test_parser_rejects_extra_filter_sample(self):
        # An extra sample can belong to a frame the muxer never wrote; using it
        # could report motion between two identical output frames.
        raw = _raw_probe() + _stats_block(9.9, 9.9, 9.9)
        with self.assertRaises(RuntimeError):
            parse_ffmpeg_probe(raw)

    def test_parser_rejects_missing_frame(self):
        raw = _raw_probe(diffs=_duplicate_pairs()[:4])
        with self.assertRaises(RuntimeError):
            parse_ffmpeg_probe(raw)

    def test_parser_rejects_first_frame_delta(self):
        raw = (
            _stream_line()
            + _stats_block(1.0)
            + "".join(_stats_block(*delta) for delta in _duplicate_pairs())
            + "".join(_frame_line(index) for index in range(6))
        )
        with self.assertRaises(RuntimeError):
            parse_ffmpeg_probe(raw)

    def test_parser_rejects_frames_of_different_size(self):
        raw = (
            _stream_line()
            + _stats_block()
            + "".join(_stats_block(*delta) for delta in _duplicate_pairs())
            + "".join(
                _frame_line(index, 12_441_600 if index == 0 else 12_441_601)
                for index in range(6)
            )
        )
        with self.assertRaises(RuntimeError):
            parse_ffmpeg_probe(raw)

    def test_verifier_accepts_honest_summary(self):
        verify_summary(_summary())

    def test_verifier_accepts_legacy_v0_shape(self):
        summary = _summary()
        summary["schema"] = "yx-cwb.p2-case-magewell-signal.v0"
        summary["stream"]["frames_read"] = 2
        del summary["stream"]["identical_consecutive_pairs"]
        self.assertEqual(
            verify_summary(summary), "yx-cwb.p2-case-magewell-signal.v0"
        )

    def test_verifier_rejects_wrong_schema(self):
        summary = _summary()
        summary["schema"] = "yx-cwb.p2-case-magewell-signal.v9"
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_claimed_camera_profile(self):
        summary = _summary()
        summary["picture_profile_confirmed"] = True
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_static_frames(self):
        summary = _summary()
        summary["stream"]["ydif"] = 0.0
        summary["stream"]["udif"] = 0.0
        summary["stream"]["vdif"] = 0.0
        summary["stream"]["changing_frames"] = False
        summary["stream"]["identical_consecutive_pairs"] = 5
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_inconsistent_duplicate_count(self):
        summary = _summary()
        summary["stream"]["identical_consecutive_pairs"] = 5
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_fields_outside_schema(self):
        cases = {
            "device serial number": lambda s: s["device"].__setitem__("serial_number", "1234"),
            "device instance id": lambda s: s["device"].__setitem__(
                "instance_id", "USB\\VID_2935&PID_0015\\SERIAL"
            ),
            "stream frame hash": lambda s: s["stream"].__setitem__(
                "frame_sha256", "0" * 64
            ),
            "top-level pixel data": lambda s: s.__setitem__("pixel_data", "AAEC"),
            "top-level extra note": lambda s: s.__setitem__("note", "experimental"),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name):
                summary = _summary()
                mutate(summary)
                with self.assertRaises(AssertionError):
                    verify_summary(summary)

    def test_verifier_rejects_run_id_ref_mismatch(self):
        summary = _summary()
        summary["private_raw_evidence_ref"] = (
            "review/runtime-private/p2-case-magewell-signal-other"
        )
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_non_constant_stream(self):
        # The probe calls this verifier before writing, so a device that
        # negotiates anything other than the recorded constants cannot publish.
        summary = _summary()
        summary["stream"]["width"] = 1920
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_collect_pnp_accepts_case_device(self):
        with mock.patch(
            "run_p2_case_magewell_signal_probe._run", return_value=_pnp_json()
        ):
            device, raw = collect_pnp()
        self.assertEqual((device["usb_vid"], device["usb_pid"]), ("2935", "0015"))
        self.assertTrue(device["usb_parent_present"])
        self.assertEqual(raw, _pnp_json())

    def test_collect_pnp_rejects_other_capture_device(self):
        with mock.patch(
            "run_p2_case_magewell_signal_probe._run",
            return_value=_pnp_json("1111", "2222"),
        ):
            with self.assertRaises(RuntimeError):
                collect_pnp()

    def test_run_fails_closed_on_nonzero_exit(self):
        failed = mock.Mock(returncode=1, stdout="boom")
        with mock.patch(
            "run_p2_case_magewell_signal_probe.subprocess.run", return_value=failed
        ):
            with self.assertRaises(RuntimeError):
                _run(["ffmpeg", "-version"])

    def test_run_returns_stdout_on_success(self):
        completed = mock.Mock(returncode=0, stdout="ok")
        with mock.patch(
            "run_p2_case_magewell_signal_probe.subprocess.run", return_value=completed
        ):
            self.assertEqual(_run(["ffmpeg", "-version"]), "ok")


if __name__ == "__main__":
    unittest.main()
