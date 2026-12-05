"""Verify sanitized P2 a6400 PP Off isolated OBS 30 evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def verify_summary(summary: dict) -> None:
    assert summary["schema"] == "yx-cwb.p2-case-a6400-ppoff-obs30.v0"
    assert summary["task_id"] == "P2-CASE-A6400-PPOFF-OBS30-01"
    obs = summary["obs"]
    assert obs["version"] == "30.0.0"
    assert obs["portable"] is True and obs["isolated_collection"] is True
    assert obs["source_id"] == "dshow_input"
    assert obs["source_referenced_in_log"] is True
    assert obs["source_error_count"] == 0
    assert obs["normal_close"] is True
    assert obs["close_method"] in {"CloseMainWindow", "taskkill_without_force"}
    settings = obs["saved_settings"]
    assert settings["resolution"] == "3840x2160"
    assert settings["frame_interval"] == 166833
    assert settings["video_format"] == 201
    assert obs["settings_are_requested_or_saved_not_negotiated"] is True
    assert obs["negotiated_settings_confirmed"] is True
    assert obs["negotiated_settings_from_log"] == {
        "device_name": "USB Capture HDMI 4K Pro",
        "resolution": "3840x2160",
        "fps_reported": 59.94,
        "frame_interval": 166833,
        "format": "NV12",
        "buffering": "disabled",
    }
    declared = summary["user_declaration"]
    assert declared == {
        "camera_model": "Sony alpha 6400",
        "picture_profile": "Off",
        "declaration_only": True,
    }
    for key in (
        "hdmi_infoframe_confirmed",
        "color_interpretation_confirmed",
        "recording_started",
        "streaming_started",
        "grade_write",
        "customer_obs_touched",
        "p2_gate",
        "isolation_pass",
    ):
        assert summary[key] is False, f"{key} must be false"
    assert summary["private_raw_evidence_ref"].startswith(
        "review/runtime-private/p2-case-a6400-ppoff-obs30-"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "summary",
        nargs="?",
        default=str(
            REPO
            / "docs/engineering/evidence/P2-CASE-A6400-PPOFF-OBS30-01-author3-summary.json"
        ),
    )
    path = Path(parser.parse_args().summary)
    summary = json.loads(path.read_text(encoding="utf-8"))
    verify_summary(summary)
    print(f"p2_case_a6400_ppoff_obs30_evidence: verified summary={path.name}")
    print("obs=30.0.0 portable=true dshow_source_error_count=0 normal_close=true")
    print("camera=Sony_alpha_6400 pp=Off declaration_only=true")
    print("p2_gate=false isolation_pass=false")
    print(f"summary_sha256={hashlib.sha256(path.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
