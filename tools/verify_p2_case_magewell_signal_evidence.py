"""Verify the sanitized P2 case-machine Magewell signal summary."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASK_ID = "P2-CASE-MAGEWELL-SIGNAL-01"
EXPECTED_SCHEMA = "yx-cwb.p2-case-magewell-signal.v0"


def verify_summary(summary: dict) -> None:
    assert summary["schema"] == EXPECTED_SCHEMA
    assert summary["task_id"] == TASK_ID
    device = summary["device"]
    assert device["status"] == "OK"
    assert device["class"] == "Camera"
    assert device["friendly_name"] == "USB Capture HDMI 4K Pro"
    assert device["usb_vid"] == "2935" and device["usb_pid"] == "0015"
    assert device["usb_parent_present"] is True
    stream = summary["stream"]
    assert stream["device_api"] == "directshow"
    assert stream["pixel_format"] == "nv12"
    assert (stream["width"], stream["height"]) == (3840, 2160)
    assert (stream["fps_requested_num"], stream["fps_requested_den"]) == (60000, 1001)
    assert 59.9 <= stream["fps_reported"] <= 60.0
    assert stream["range"] == "tv_limited"
    assert stream["bit_depth"] == 8
    assert stream["color_metadata_verbatim"] == "tv, bt470bg/bt709/unknown"
    assert stream["color_interpretation_confirmed"] is False
    assert stream["frames_read"] == 2
    assert stream["frame_bytes"] == 12_441_600
    assert stream["changing_frames"] is True
    assert any(stream[key] > 0 for key in ("ydif", "udif", "vdif"))
    assert summary["obs_started"] is False
    assert summary["camera_model_confirmed"] is False
    assert summary["picture_profile_confirmed"] is False
    assert summary["hdmi_infoframe_confirmed"] is False
    assert summary["sony_magewell_obs_chain"] == "not_run"
    assert summary["p2_gate"] is False
    assert summary["isolation_pass"] is False
    assert summary["private_raw_evidence_ref"].startswith(
        "review/runtime-private/p2-case-magewell-signal-"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "summary",
        nargs="?",
        default=str(
            REPO
            / "docs/engineering/evidence/P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json"
        ),
    )
    args = parser.parse_args()
    path = Path(args.summary)
    summary = json.loads(path.read_text(encoding="utf-8"))
    verify_summary(summary)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"p2_case_magewell_signal_evidence: verified summary={path.name}")
    print(
        f"stream=3840x2160@{summary['stream']['fps_reported']} nv12 8-bit tv_limited "
        "color_interpretation_confirmed=false"
    )
    print("obs_started=false p2_gate=false isolation_pass=false")
    print(f"summary_sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
