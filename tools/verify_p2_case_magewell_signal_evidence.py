"""Verify the sanitized P2 case-machine Magewell signal summaries.

Schema history:
- v0: legacy two-frame summary (2026-12-05 first run).  Kept for provenance
  only; the reported delta came from a frame the muxer never wrote, so it is
  superseded by v1 and is not accepted as liveness evidence.
- v1: six-frame window.  The alpha 6400 outputs 4K at 30p while DirectShow can
  negotiate 59.94, so source frames repeat in pairs and a two-frame test can
  randomly call a live signal frozen.  v1 requires six frames, one statistics
  sample per frame, and at least one differing consecutive pair.

The verifier is an allowlist, not a denylist: any field outside the published
schema fails, so an accidental serial number, PnP instance id, frame hash, or
future experimental field cannot slip into a committed summary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASK_ID = "P2-CASE-MAGEWELL-SIGNAL-01"
SCHEMA_V0 = "yx-cwb.p2-case-magewell-signal.v0"
SCHEMA_V1 = "yx-cwb.p2-case-magewell-signal.v1"
EXPECTED_PRIVATE_PREFIX = "review/runtime-private/p2-case-magewell-signal-"

ALLOWED_TOP = {
    "schema",
    "task_id",
    "run_id",
    "captured_at_utc",
    "host_role",
    "device",
    "stream",
    "private_raw_evidence_ref",
    "obs_started",
    "camera_model_confirmed",
    "picture_profile_confirmed",
    "hdmi_infoframe_confirmed",
    "sony_magewell_obs_chain",
    "p2_gate",
    "isolation_pass",
}
ALLOWED_DEVICE = {
    "status",
    "class",
    "friendly_name",
    "usb_vid",
    "usb_pid",
    "driver_provider",
    "driver_version",
    "usb_parent_present",
}
STREAM_COMMON = {
    "device_api",
    "pixel_format",
    "width",
    "height",
    "fps_requested_num",
    "fps_requested_den",
    "fps_reported",
    "range",
    "bit_depth",
    "color_metadata_verbatim",
    "color_interpretation_confirmed",
    "frames_read",
    "frame_bytes",
    "ydif",
    "udif",
    "vdif",
    "changing_frames",
}
ALLOWED_STREAM_V0 = STREAM_COMMON
ALLOWED_STREAM_V1 = STREAM_COMMON | {"identical_consecutive_pairs"}


def _require_mapping(value: object, where: str) -> dict:
    if not isinstance(value, dict):
        raise AssertionError(f"{where} must be an object")
    return value


def _reject_unknown_fields(mapping: dict, allowed: set[str], where: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise AssertionError(f"unexpected fields in {where}: {unknown}")


def _verify_common(summary: dict) -> tuple[dict, dict]:
    summary = _require_mapping(summary, "summary")
    _reject_unknown_fields(summary, ALLOWED_TOP, "summary")
    assert summary["task_id"] == TASK_ID
    assert summary["host_role"] == "case_machine"
    assert re.fullmatch(r"[A-Za-z0-9]+", summary["run_id"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", summary["captured_at_utc"])
    assert summary["private_raw_evidence_ref"] == EXPECTED_PRIVATE_PREFIX + summary["run_id"]

    device = _require_mapping(summary["device"], "device")
    _reject_unknown_fields(device, ALLOWED_DEVICE, "device")
    assert device["status"] == "OK"
    assert device["class"] == "Camera"
    assert device["friendly_name"] == "USB Capture HDMI 4K Pro"
    assert device["usb_vid"] == "2935" and device["usb_pid"] == "0015"
    assert device["usb_parent_present"] is True

    stream = _require_mapping(summary["stream"], "stream")
    assert stream["device_api"] == "directshow"
    assert stream["pixel_format"] == "nv12"
    assert (stream["width"], stream["height"]) == (3840, 2160)
    assert (stream["fps_requested_num"], stream["fps_requested_den"]) == (60000, 1001)
    assert 59.9 <= stream["fps_reported"] <= 60.0
    assert stream["range"] == "tv_limited"
    assert stream["bit_depth"] == 8
    assert stream["color_metadata_verbatim"] == "tv, bt470bg/bt709/unknown"
    assert stream["color_interpretation_confirmed"] is False
    assert stream["frame_bytes"] == 12_441_600
    assert stream["changing_frames"] is True
    assert all(isinstance(stream[key], (int, float)) for key in ("ydif", "udif", "vdif"))
    assert any(stream[key] > 0 for key in ("ydif", "udif", "vdif"))

    assert summary["obs_started"] is False
    assert summary["camera_model_confirmed"] is False
    assert summary["picture_profile_confirmed"] is False
    assert summary["hdmi_infoframe_confirmed"] is False
    assert summary["sony_magewell_obs_chain"] == "not_run"
    assert summary["p2_gate"] is False
    assert summary["isolation_pass"] is False
    return device, stream


def verify_summary(summary: dict) -> str:
    """Validate one summary and return its schema id."""
    summary = _require_mapping(summary, "summary")
    schema = summary.get("schema")
    if schema == SCHEMA_V0:
        _, stream = _verify_common(summary)
        _reject_unknown_fields(stream, ALLOWED_STREAM_V0, "stream")
        # Legacy evidence: two frames, delta attributed to an unwritten frame.
        assert stream["frames_read"] == 2
        return SCHEMA_V0
    if schema == SCHEMA_V1:
        _, stream = _verify_common(summary)
        _reject_unknown_fields(stream, ALLOWED_STREAM_V1, "stream")
        assert stream["frames_read"] == 6
        assert type(stream["identical_consecutive_pairs"]) is int
        assert 0 <= stream["identical_consecutive_pairs"] <= stream["frames_read"] - 1
        assert stream["identical_consecutive_pairs"] < stream["frames_read"] - 1
        return SCHEMA_V1
    raise AssertionError(f"unexpected schema: {schema!r}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "summaries",
        nargs="*",
        help="summary JSON paths; defaults to every committed summary for the task",
    )
    args = parser.parse_args()
    if args.summaries:
        paths = [Path(item) for item in args.summaries]
    else:
        paths = sorted(
            (REPO / "docs/engineering/evidence").glob(
                f"{TASK_ID}-*-summary.json"
            )
        )
    if not paths:
        raise SystemExit("no summaries found")
    for path in paths:
        summary = json.loads(path.read_text(encoding="utf-8"))
        schema = verify_summary(summary)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"p2_case_magewell_signal_evidence: verified summary={path.name}")
        print(
            f"stream=3840x2160@{summary['stream']['fps_reported']} nv12 8-bit "
            f"tv_limited color_interpretation_confirmed=false schema={schema}"
        )
        print("obs_started=false p2_gate=false isolation_pass=false")
        print(f"summary_sha256={digest}")
        if schema == SCHEMA_V0:
            print("legacy_two_frame_summary=true superseded_by=v1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
