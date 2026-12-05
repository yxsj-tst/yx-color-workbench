"""P2-CASE-SDR-NEUTRAL-01 evidence verifier tests. Never starts OBS."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "tools"))

from verify_p2_case_sdr_neutral_evidence import NEUTRAL_HASH, verify_summary  # noqa: E402


def _minimal_pass_summary() -> dict:
    return {
        "schema": "yx-cwb.p2-case-sdr-neutral-run.v0",
        "task_id": "P2-CASE-SDR-NEUTRAL-01",
        "run_id": "unittest",
        "p2_gate": False,
        "hlg_log_hardware": False,
        "sdr_obs_case_evidence": True,
        "isolation_pass": False,
        "input_profile": "rec709_sdr",
        "signal_confirmed": True,
        "neutral_grade_state_sha256": NEUTRAL_HASH,
        "expected_neutral_hash": NEUTRAL_HASH,
        "run_result": "pass",
        "synthetic_source": {
            "fixture_id": "p2-case-sdr-neutral-01-v0",
            "color_space": "sdr_rec709",
            "capture_hardware": "absent",
        },
        "device_inventory_capture_absent": True,
        "readback": {"pipe_ok": True, "scene_ok": True, "matches_commit": True},
        "commit": {"outcome": "accepted"},
        "claims": {"obs_connected_runtime": True},
    }


class P2CaseSdrNeutralEvidenceTests(unittest.TestCase):
    def test_verify_accepts_minimal_pass_shape(self):
        verify_summary(_minimal_pass_summary())

    def test_verify_rejects_p2_gate_true(self):
        bad = _minimal_pass_summary()
        bad["p2_gate"] = True
        with self.assertRaises(AssertionError):
            verify_summary(bad)

    def test_repo_author_summary_if_present(self):
        path = ROOT / "docs/engineering/evidence/P2-CASE-SDR-NEUTRAL-01-author/summary.json"
        if not path.is_file():
            self.skipTest("author summary not generated on this machine")
        verify_summary(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()