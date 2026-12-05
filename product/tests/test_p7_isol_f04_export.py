"""P7-ISOL-F04 export and B01–B06 negative probes. Never starts OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "tools"))

from export_p7_isol_f04_result import build_report  # noqa: E402
from p7_isol_f04_negatives import binding_spec_from_runtime, probe_b01_b06_negative_codes  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402
from yx_cwb_s5.package import ResourceBlob, build_delivery_backup, sha256_hex  # noqa: E402


def _sample_summary(*, negative_codes: list[str]) -> dict:
    return {
        "schema": "yx-cwb.p7-isol-f04-run.v0",
        "f04_result": "pass",
        "isolation_pass": False,
        "obs_version": "30.0.0",
        "backup_sha256": "a" * 64,
        "negative_codes": negative_codes,
        "notes": "unittest synthetic summary",
    }


class NegativeProbeTests(unittest.TestCase):
    def test_b01_b06_codes_cover_required_set(self):
        binding = {
            "filter_instance_id": "filter-1",
            "obs_source_uuid": "source-1",
            "obs_context_id": "ctx-1",
            "installation_id": "install-1",
        }
        spec = binding_spec_from_runtime(binding)
        payload = b"unittest-lut"
        built = build_delivery_backup(
            product_version="0.1.0-lab.0",
            created_at_utc="2026-12-05T00:00:00Z",
            hostname_hash="abcd",
            os_name="Windows",
            obs_version="30.0.0",
            bindings=[spec],
            grades={spec.filter_instance_id: neutral_grade_state(revision=2)},
            resources=[
                ResourceBlob(
                    sha256=sha256_hex(payload),
                    role="lut",
                    license="customer-owned",
                    required=True,
                    payload=payload,
                )
            ],
        )
        codes = probe_b01_b06_negative_codes(built=built, spec=spec)
        required = {
            "missing_required_resource",
            "integrity_mismatch",
            "streaming_or_recording",
            "device_mismatch",
            "future_schema",
            "restore_point",
        }
        self.assertTrue(required <= set(codes))


class ExportTests(unittest.TestCase):
    def test_build_report_carries_prior_summaries_and_refuses_isolation_pass(self):
        summary = _sample_summary(negative_codes=["missing_required_resource", "restore_point"])
        report = build_report(
            summary,
            f01_summary={"f01_result": "pass", "obs_version": "30.0.0", "binding_id": "f1"},
            f02_summary={
                "f02_result": "pass",
                "obs_version": "30.0.0",
                "event_log_ref": "e2",
                "phases": {},
            },
            f03_summary={
                "f03_result": "pass",
                "obs_version": "30.0.0",
                "event_log_ref": "e3",
                "phases": {"observe_no_frame_reason": {"reason": "no_frame", "preview_mode": "graded"}},
            },
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="deadbeef",
        )
        self.assertFalse(report["isolation_pass"])
        self.assertFalse(report["customer_install_authorized"])
        self.assertEqual(report["runbook_results"]["F01"]["result"], "pass")
        self.assertEqual(report["runbook_results"]["F02"]["result"], "pass")
        self.assertEqual(report["runbook_results"]["F03"]["result"], "pass")
        self.assertEqual(report["runbook_results"]["F04"]["result"], "pass")
        self.assertEqual(report["runbook_results"]["F05"]["result"], "not_run")

    def test_export_rejects_empty_negative_codes(self):
        summary = _sample_summary(negative_codes=[])
        with self.assertRaises(SystemExit):
            build_report(
                summary,
                f01_summary=None,
                f02_summary=None,
                f03_summary=None,
                portable_ci_ok=True,
                windows_ci_ok=True,
                release_sha="deadbeef",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)