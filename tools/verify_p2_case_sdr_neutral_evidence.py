"""Verify P2-CASE-SDR-NEUTRAL-01 summary evidence (no OBS)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "product"))

from yx_cwb_s2.grade_state import content_hash, neutral_grade_state  # noqa: E402

EXPECTED_SCHEMA = "yx-cwb.p2-case-sdr-neutral-run.v0"
NEUTRAL_HASH = content_hash(neutral_grade_state())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_summary(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_summary(summary: dict) -> None:
    assert summary["schema"] == EXPECTED_SCHEMA, "schema mismatch"
    assert summary["task_id"] == "P2-CASE-SDR-NEUTRAL-01", "task_id mismatch"
    assert summary["p2_gate"] is False, "p2_gate must be false"
    assert summary["hlg_log_hardware"] is False, "hlg_log_hardware must be false"
    assert summary["sdr_obs_case_evidence"] is True, "sdr_obs_case_evidence must be true"
    assert summary["isolation_pass"] is False, "isolation_pass must be false"
    assert summary["input_profile"] == "rec709_sdr", "input.profile must be rec709_sdr"
    assert summary["signal_confirmed"] is True, "signal_confirmed must be true"
    assert summary["neutral_grade_state_sha256"] == NEUTRAL_HASH, "grade_state must be neutral factory"
    assert summary["expected_neutral_hash"] == NEUTRAL_HASH, "neutral hash reference mismatch"
    assert summary["run_result"] == "pass", "run_result must be pass"
    assert summary["synthetic_source"]["fixture_id"] == "p2-case-sdr-neutral-01-v0"
    assert summary["synthetic_source"]["color_space"] == "sdr_rec709"
    assert summary["synthetic_source"]["capture_hardware"] == "absent"
    assert summary["device_inventory_capture_absent"] is True, "device inventory must record capture absent"
    readback = summary["readback"]
    assert readback["matches_commit"] is True, "readback must match commit"
    assert readback["pipe_ok"] is True and readback["scene_ok"] is True, "pipe/scene readback required"
    assert summary["commit"]["outcome"] == "accepted", "commit must be accepted"
    assert summary["claims"].get("obs_connected_runtime") is True, "runtime connection claim required"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "summary",
        nargs="?",
        default=str(
            REPO / "docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-author/summary.json"
        ),
        help="path to summary.json",
    )
    args = parser.parse_args()
    path = Path(args.summary)
    summary = load_summary(path)
    verify_summary(summary)
    sha = digest(path)
    print(f"p2_case_sdr_neutral_evidence: verified summary={path.name}")
    print(f"p2_gate=false hlg_log_hardware=false sdr_obs_case_evidence=true isolation_pass=false")
    print(f"summary_sha256={sha}")
    print(f"neutral_grade_state_sha256={summary['neutral_grade_state_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())