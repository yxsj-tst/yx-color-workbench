"""Verify the sanitized P2 case-machine Magewell signal summaries.

Schema history:
- v0: legacy two-frame summary (`--run author`, 2026-12-05 first run).  Kept
  for provenance only; the reported delta came from a frame the muxer never
  wrote.  Only the exact historical file is accepted, by path and SHA-256.
- v1: first six-frame summary (`--run fix2`).  Also legacy now: it recorded
  only per-channel maxima, so the per-pair liveness claim could not be checked
  from Git.  Accepted only at its exact historical path and SHA-256.
- v2: current six-frame summary.  Publishes every consecutive-pair delta, so
  the maximum fields and the identical-pair count can be re-derived offline.

The verifier is an allowlist, not a denylist: any field outside the published
schema fails, so an accidental serial number, PnP instance id, frame hash, or
future experimental field cannot slip into a committed summary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

if not __debug__:
    raise RuntimeError(
        "this verifier relies on assertions for fail-closed checks; do not run with -O"
    )

REPO = Path(__file__).resolve().parents[1]
TASK_ID = "P2-CASE-MAGEWELL-SIGNAL-01"
SCHEMA_V0 = "yx-cwb.p2-case-magewell-signal.v0"
SCHEMA_V1 = "yx-cwb.p2-case-magewell-signal.v1"
SCHEMA_V2 = "yx-cwb.p2-case-magewell-signal.v2"
EXPECTED_PRIVATE_PREFIX = "review/runtime-private/p2-case-magewell-signal-"

LEGACY_V0 = {
    "run_id": "author",
    "name": "P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json",
    "sha256": "7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1",
}
LEGACY_V1 = {
    "run_id": "fix2",
    "name": "P2-CASE-MAGEWELL-SIGNAL-01-fix2-summary.json",
    "sha256": "8d8472e457ec2636571807c15e519ced8f51cdd9e3786503366a655e8e30612e",
}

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
    "changing_frames",
}
ALLOWED_STREAM = {
    SCHEMA_V0: STREAM_COMMON | {"ydif", "udif", "vdif"},
    SCHEMA_V1: STREAM_COMMON | {"identical_consecutive_pairs", "ydif", "udif", "vdif"},
    SCHEMA_V2: STREAM_COMMON
    | {"identical_consecutive_pairs", "pair_deltas", "ydif_max", "udif_max", "vdif_max"},
}
PAIR_KEYS = {"ydif", "udif", "vdif"}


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

    assert summary["obs_started"] is False
    assert summary["camera_model_confirmed"] is False
    assert summary["picture_profile_confirmed"] is False
    assert summary["hdmi_infoframe_confirmed"] is False
    assert summary["sony_magewell_obs_chain"] == "not_run"
    assert summary["p2_gate"] is False
    assert summary["isolation_pass"] is False
    return device, stream


def _verify_legacy(stream: dict, schema: str) -> str:
    if schema == SCHEMA_V0:
        assert stream["frames_read"] == 2
    else:
        assert stream["frames_read"] == 6
        assert type(stream["identical_consecutive_pairs"]) is int
        assert 0 <= stream["identical_consecutive_pairs"] <= stream["frames_read"] - 1
        assert stream["identical_consecutive_pairs"] < stream["frames_read"] - 1
    assert all(type(stream[key]) in (int, float) for key in PAIR_KEYS)
    assert any(stream[key] > 0 for key in PAIR_KEYS)
    return schema


def _verify_pair_deltas(stream: dict) -> None:
    assert stream["frames_read"] == 6
    pairs = stream["pair_deltas"]
    assert type(pairs) is list and len(pairs) == stream["frames_read"] - 1
    for index, pair in enumerate(pairs):
        pair = _require_mapping(pair, f"pair_deltas[{index}]")
        _reject_unknown_fields(pair, PAIR_KEYS, f"pair_deltas[{index}]")
        for key in PAIR_KEYS:
            assert type(pair[key]) in (int, float) and pair[key] >= 0
    for key in PAIR_KEYS:
        assert f"{key}_max" in stream
        assert type(stream[f"{key}_max"]) in (int, float)
        assert stream[f"{key}_max"] == max(pair[key] for pair in pairs)
    identical = sum(1 for pair in pairs if all(pair[key] == 0 for key in PAIR_KEYS))
    assert stream["identical_consecutive_pairs"] == identical
    assert stream["changing_frames"] == (identical < len(pairs))


def verify_summary(summary: dict) -> str:
    """Validate one summary shape and return its schema id."""
    summary = _require_mapping(summary, "summary")
    schema = summary.get("schema")
    if schema not in ALLOWED_STREAM:
        raise AssertionError(f"unexpected schema: {schema!r}")
    _, stream = _verify_common(summary)
    _reject_unknown_fields(stream, ALLOWED_STREAM[schema], "stream")
    if schema == SCHEMA_V0:
        assert summary["run_id"] == LEGACY_V0["run_id"]
        return _verify_legacy(stream, schema)
    if schema == SCHEMA_V1:
        assert summary["run_id"] == LEGACY_V1["run_id"]
        return _verify_legacy(stream, schema)
    _verify_pair_deltas(stream)
    return schema


def verify_file(path: Path) -> tuple[dict, str, str]:
    """Validate a summary file, pinning legacy versions to their exact bytes."""
    raw = path.read_bytes()
    summary = json.loads(raw.decode("utf-8"))
    schema = verify_summary(summary)
    digest = hashlib.sha256(raw).hexdigest()
    pin = LEGACY_V0 if schema == SCHEMA_V0 else LEGACY_V1 if schema == SCHEMA_V1 else None
    if pin is not None:
        assert path.name == pin["name"], f"unrecognized legacy summary name: {path.name}"
        assert summary["run_id"] == pin["run_id"], "unrecognized legacy run id"
        assert digest == pin["sha256"], "legacy summary bytes changed"
    return summary, schema, digest


def tracked_summaries() -> list[Path]:
    pattern = f"docs/engineering/evidence/{TASK_ID}-*-summary.json"
    completed = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--", pattern],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError("git ls-files failed; pass summary paths explicitly")
    names = [name for name in completed.stdout.decode("utf-8").split("\0") if name]
    return [REPO / name for name in names]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "summaries",
        nargs="*",
        help="summary JSON paths; defaults to every tracked committed summary",
    )
    parser.add_argument(
        "--include-untracked",
        action="store_true",
        help="with no explicit paths, also verify untracked evidence files",
    )
    args = parser.parse_args()
    if args.summaries:
        paths = [Path(item) for item in args.summaries]
    else:
        paths = tracked_summaries()
        if args.include_untracked:
            tracked = set(paths)
            paths = sorted(
                tracked
                | set(
                    (REPO / "docs/engineering/evidence").glob(
                        f"{TASK_ID}-*-summary.json"
                    )
                )
            )
    if not paths:
        raise SystemExit("no summaries found")
    for path in paths:
        summary, schema, digest = verify_file(path)
        print(f"p2_case_magewell_signal_evidence: verified summary={path.name}")
        print(
            f"stream=3840x2160@{summary['stream']['fps_reported']} nv12 8-bit "
            f"tv_limited color_interpretation_confirmed=false schema={schema}"
        )
        print("obs_started=false p2_gate=false isolation_pass=false")
        print(f"summary_sha256={digest}")
        if schema in (SCHEMA_V0, SCHEMA_V1):
            print(f"legacy_summary=true superseded_by={SCHEMA_V2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
