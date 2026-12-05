"""P2-CASE-MAGEWELL-SIGNAL-01 parser and evidence tests; never opens hardware.

These tests pin the fail-closed contract: non-zero command exits are failures,
the statistics parser accepts exactly one sample per muxed frame, the six-frame
window tolerates repeated source frames, v0/v1 summaries are accepted only at
their exact historical bytes, the v2 summary publishes every pair delta, the
generation step runs the verifier before publishing, and the verifier refuses
to run under ``python -O``.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from run_p2_case_magewell_signal_probe import (  # noqa: E402
    _run,
    build_summary,
    collect_ffmpeg,
    collect_pnp,
    parse_ffmpeg_probe,
)
from run_p2_case_magewell_signal_probe import main as probe_main  # noqa: E402
from verify_p2_case_magewell_signal_evidence import (  # noqa: E402
    SCHEMA_V0,
    SCHEMA_V1,
    SCHEMA_V2,
    tracked_summaries,
    verify_file,
    verify_summary,
)

RUN_ID = "unittest"
PRIVATE_REF = f"review/runtime-private/p2-case-magewell-signal-{RUN_ID}"
EVIDENCE = ROOT / "docs/engineering/evidence"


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


def _stats_block(ydif: float = 0.0, udif: float = 0.0, vdif: float = 0.0, bits: int = 8) -> str:
    return (
        f"[meta] lavfi.signalstats.YDIF={ydif}\n"
        f"[meta] lavfi.signalstats.UDIF={udif}\n"
        f"[meta] lavfi.signalstats.VDIF={vdif}\n"
        f"[meta] lavfi.signalstats.YBITDEPTH={bits}\n"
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


def _raw_probe(ydif: float = 3.2, diffs=None, first_bits: int = 8) -> str:
    deltas = _duplicate_pairs(ydif) if diffs is None else diffs
    blocks = [_stats_block(bits=first_bits)]
    blocks += [_stats_block(*delta) for delta in deltas]
    frames = "".join(_frame_line(index) for index in range(len(deltas) + 1))
    return _stream_line() + "".join(blocks) + frames


def _summary(run_id: str = RUN_ID) -> dict:
    return build_summary(
        run_id,
        _device(),
        parse_ffmpeg_probe(_raw_probe()),
        f"review/runtime-private/p2-case-magewell-signal-{run_id}",
    )


class P2CaseMagewellSignalEvidenceTests(unittest.TestCase):
    def test_parser_extracts_active_limited_4k_signal(self):
        stream = parse_ffmpeg_probe(_raw_probe())
        self.assertTrue(stream["changing_frames"])
        self.assertEqual(stream["frames_read"], 6)
        self.assertEqual(stream["identical_consecutive_pairs"], 2)
        self.assertEqual(stream["frame_bytes"], 12_441_600)
        self.assertEqual(stream["range"], "tv_limited")
        self.assertEqual(stream["ydif_max"], 3.2)
        self.assertEqual(len(stream["pair_deltas"]), 5)
        self.assertEqual(stream["pair_deltas"][0], {"ydif": 3.2, "udif": 0.72, "vdif": 0.71})
        self.assertEqual(
            stream["pair_deltas"][1], {"ydif": 0.0, "udif": 0.0, "vdif": 0.0}
        )

    def test_parser_marks_static_window(self):
        stream = parse_ffmpeg_probe(_raw_probe(diffs=((0.0, 0.0, 0.0),) * 5))
        self.assertFalse(stream["changing_frames"])
        self.assertEqual(stream["identical_consecutive_pairs"], 5)
        self.assertEqual(stream["ydif_max"], 0.0)

    def test_parser_rejects_extra_filter_sample(self):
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

    def test_parser_rejects_bit_depth_change(self):
        raw = (
            _stream_line()
            + _stats_block(bits=8)
            + _stats_block(3.2, 0.72, 0.71, bits=10)
            + "".join(
                _stats_block(*delta) for delta in _duplicate_pairs()[1:]
            )
            + "".join(_frame_line(index) for index in range(6))
        )
        with self.assertRaises(RuntimeError):
            parse_ffmpeg_probe(raw)

    def test_verifier_accepts_honest_summary(self):
        self.assertEqual(verify_summary(_summary()), SCHEMA_V2)

    def test_verifier_rejects_claimed_camera_profile(self):
        summary = _summary()
        summary["picture_profile_confirmed"] = True
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_static_frames(self):
        summary = _summary()
        summary["stream"].update(
            {
                "pair_deltas": [{"ydif": 0.0, "udif": 0.0, "vdif": 0.0}] * 5,
                "ydif_max": 0.0,
                "udif_max": 0.0,
                "vdif_max": 0.0,
                "identical_consecutive_pairs": 5,
                "changing_frames": False,
            }
        )
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_inconsistent_pair_data(self):
        cases = {
            "max does not match pairs": lambda s: s["stream"].__setitem__("ydif_max", 9.9),
            "identical count does not match pairs": lambda s: s["stream"].__setitem__(
                "identical_consecutive_pairs", 3
            ),
            "pair list too short": lambda s: s["stream"].__setitem__(
                "pair_deltas", s["stream"]["pair_deltas"][:4]
            ),
            "pair has extra field": lambda s: s["stream"]["pair_deltas"][0].__setitem__(
                "pixels", "AAEC"
            ),
            "pair value negative": lambda s: s["stream"]["pair_deltas"][0].__setitem__(
                "ydif", -1.0
            ),
            "pair value bool": lambda s: s["stream"]["pair_deltas"][0].__setitem__(
                "ydif", True
            ),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name):
                summary = _summary()
                mutate(summary)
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
        summary = _summary()
        summary["stream"]["width"] = 1920
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_wrong_schema(self):
        summary = _summary()
        summary["schema"] = "yx-cwb.p2-case-magewell-signal.v9"
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_new_v0_summary(self):
        summary = _summary("future2frame")
        summary["schema"] = SCHEMA_V0
        summary["stream"]["frames_read"] = 2
        summary["stream"]["ydif"] = 3.2
        summary["stream"]["udif"] = 0.72
        summary["stream"]["vdif"] = 0.71
        for key in ("identical_consecutive_pairs", "pair_deltas",
                    "ydif_max", "udif_max", "vdif_max"):
            del summary["stream"][key]
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verifier_rejects_new_v1_summary(self):
        summary = _summary("future6frame")
        summary["schema"] = SCHEMA_V1
        summary["stream"]["ydif"] = summary["stream"]["ydif_max"]
        summary["stream"]["udif"] = summary["stream"]["udif_max"]
        summary["stream"]["vdif"] = summary["stream"]["vdif_max"]
        for key in ("pair_deltas", "ydif_max", "udif_max", "vdif_max"):
            del summary["stream"][key]
        with self.assertRaises(AssertionError):
            verify_summary(summary)

    def test_verify_file_pins_legacy_bytes(self):
        author = EVIDENCE / "P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json"
        fix2 = EVIDENCE / "P2-CASE-MAGEWELL-SIGNAL-01-fix2-summary.json"
        self.assertEqual(verify_file(author)[1], SCHEMA_V0)
        self.assertEqual(verify_file(fix2)[1], SCHEMA_V1)

    def test_verify_file_rejects_legacy_copy_under_new_name(self):
        source = EVIDENCE / "P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json"
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "P2-CASE-MAGEWELL-SIGNAL-01-copy-summary.json"
            copy.write_bytes(source.read_bytes())
            with self.assertRaises(AssertionError):
                verify_file(copy)

    def test_verify_file_rejects_modified_legacy_bytes(self):
        source = EVIDENCE / "P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json"
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / source.name
            copy.write_bytes(source.read_bytes() + b"\n")
            with self.assertRaises(AssertionError):
                verify_file(copy)

    def test_tracked_summaries_uses_git_output(self):
        completed = mock.Mock(
            returncode=0,
            stdout=(
                b"docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json\0"
                b"docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-fix2-summary.json\0"
            ),
        )
        with mock.patch(
            "verify_p2_case_magewell_signal_evidence.subprocess.run",
            return_value=completed,
        ):
            paths = tracked_summaries()
        self.assertEqual(len(paths), 2)
        self.assertEqual(paths[0].name, "P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json")

    def test_tracked_summaries_fails_closed(self):
        with mock.patch(
            "verify_p2_case_magewell_signal_evidence.subprocess.run",
            return_value=mock.Mock(returncode=128, stdout=b""),
        ):
            with self.assertRaises(RuntimeError):
                tracked_summaries()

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

    def test_collect_ffmpeg_requires_ffmpeg(self):
        with mock.patch(
            "run_p2_case_magewell_signal_probe.shutil.which", return_value=None
        ):
            with self.assertRaises(RuntimeError):
                collect_ffmpeg()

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


class P2CaseMagewellProbeMainTests(unittest.TestCase):
    def _run_main(self, argv: list[str]) -> int:
        with mock.patch.object(sys, "argv", argv):
            return probe_main()

    def test_invalid_run_id_stops_before_touching_device(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            with mock.patch(
                "run_p2_case_magewell_signal_probe.REPO", repo
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_pnp"
            ) as pnp:
                with self.assertRaises(SystemExit):
                    self._run_main(["probe", "--run", "bad-id"])
                pnp.assert_not_called()
            self.assertFalse((repo / "review/runtime-private").exists())

    def test_verifier_failure_publishes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            summary = _summary("run1")
            with mock.patch(
                "run_p2_case_magewell_signal_probe.REPO", repo
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_pnp",
                return_value=(_device(), "{}"),
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_ffmpeg",
                return_value=(parse_ffmpeg_probe(_raw_probe()), "raw"),
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.build_summary",
                return_value=summary,
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.verify_summary",
                side_effect=AssertionError("rejected"),
            ):
                with self.assertRaises(AssertionError):
                    self._run_main(["probe", "--run", "run1"])
            self.assertFalse(
                (repo / "docs/engineering/evidence" / "P2-CASE-MAGEWELL-SIGNAL-01-run1-summary.json").exists()
            )

    def test_existing_summary_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            evidence = repo / "docs/engineering/evidence"
            evidence.mkdir(parents=True)
            existing = evidence / "P2-CASE-MAGEWELL-SIGNAL-01-run1-summary.json"
            existing.write_text('{"old": true}\n', encoding="utf-8")
            with mock.patch(
                "run_p2_case_magewell_signal_probe.REPO", repo
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_pnp",
                return_value=(_device(), "{}"),
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_ffmpeg",
                return_value=(parse_ffmpeg_probe(_raw_probe()), "raw"),
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.verify_summary"
            ):
                with self.assertRaises(SystemExit):
                    self._run_main(["probe", "--run", "run1"])
            self.assertEqual(existing.read_text(encoding="utf-8"), '{"old": true}\n')

    def test_probe_publishes_v2_summary_on_success(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            with mock.patch(
                "run_p2_case_magewell_signal_probe.REPO", repo
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_pnp",
                return_value=(_device(), "{}"),
            ), mock.patch(
                "run_p2_case_magewell_signal_probe.collect_ffmpeg",
                return_value=(parse_ffmpeg_probe(_raw_probe()), "raw"),
            ):
                self.assertEqual(self._run_main(["probe", "--run", "run1"]), 0)
            out = repo / "docs/engineering/evidence" / "P2-CASE-MAGEWELL-SIGNAL-01-run1-summary.json"
            published = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(published["schema"], SCHEMA_V2)
            self.assertEqual(published["stream"]["frames_read"], 6)


class P2CaseMagewellOptimizedModeTests(unittest.TestCase):
    def test_verifier_refuses_optimized_mode(self):
        code = (
            f"import sys; sys.path.insert(0, {str(ROOT / 'tools')!r}); "
            "import verify_p2_case_magewell_signal_evidence"
        )
        completed = subprocess.run(
            [sys.executable, "-O", "-c", code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("do not run with -O", completed.stderr)


if __name__ == "__main__":
    unittest.main()
