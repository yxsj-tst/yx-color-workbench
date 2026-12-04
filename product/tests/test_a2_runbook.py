"""A2 isolation run book tests. Never starts OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a1.catalog import FUNCTIONAL_IDS, FUNCTIONAL_ITEMS  # noqa: E402
from yx_cwb_a1.engineering import evaluate_engineering  # noqa: E402
from yx_cwb_a2.procedures import PROCEDURES, PROCEDURE_IDS  # noqa: E402
from yx_cwb_a2.protocol import ProtocolError  # noqa: E402
from yx_cwb_a2.runbook import IsolationRunBook  # noqa: E402


def _pass_evidence(item_id: str) -> dict:
    base = {
        "F01": {
            "notes": "save held",
            "obs_version": "30.0.0",
            "binding_id": "filter-1",
        },
        "F02": {
            "notes": "gate ok",
            "obs_version": "30.0.0",
            "event_log_ref": "log-1",
        },
        "F03": {
            "notes": "f04 ok",
            "preview_mode": "graded",
            "capture_id_or_reason": "no_frame",
        },
        "F04": {
            "notes": "b01-b06 ok",
            "backup_sha256": "a" * 64,
            "negative_codes": ["missing_required_resource"],
        },
        "F05": {
            "notes": "install plan ok",
            "plan_ref": "plan-1",
            "artifact_sha256_list": ["b" * 64],
        },
    }
    return dict(base[item_id])


class ProcedureCatalogTests(unittest.TestCase):
    def test_procedures_align_with_a1_functional_ids(self):
        self.assertEqual(PROCEDURE_IDS, FUNCTIONAL_IDS)
        self.assertEqual(len(PROCEDURES), 5)
        titles = {item_id: title for item_id, title in FUNCTIONAL_ITEMS}
        for item in PROCEDURES:
            self.assertTrue(item["requires_obs"])
            self.assertGreaterEqual(len(item["steps"]), 3)
            self.assertIn("notes", item["required_evidence"])
            self.assertEqual(item["title"], titles[item["id"]])


class RunBookTests(unittest.TestCase):
    def test_unauthorized_pass_rejected(self):
        book = IsolationRunBook(isolation_authorized=False)
        book.begin(release_sha="6b2dca3", obs_version="30.0.0")
        with self.assertRaises(ProtocolError):
            book.record("F01", result="pass", evidence=_pass_evidence("F01"))
        book.record("F01", result="not_run", evidence={"notes": "no isolation auth"})
        self.assertEqual(book.results["F01"]["result"], "not_run")

    def test_pass_requires_evidence_fields(self):
        book = IsolationRunBook(isolation_authorized=True)
        book.begin(release_sha="6b2dca3", obs_version="30.0.0")
        with self.assertRaises(ProtocolError):
            book.record("F01", result="pass", evidence={"notes": "incomplete"})
        # B-01: named required fields must be pinned (not only "notes alone").
        incomplete_f01 = {
            "notes": "save held",
            "obs_version": "30.0.0",
        }
        with self.assertRaises(ProtocolError):
            book.record("F01", result="pass", evidence=incomplete_f01)
        incomplete_f02 = {
            "notes": "gate ok",
            "obs_version": "30.0.0",
        }
        with self.assertRaises(ProtocolError):
            book.record("F02", result="pass", evidence=incomplete_f02)
        incomplete_f03 = {
            "notes": "f04 ok",
            "preview_mode": "graded",
        }
        with self.assertRaises(ProtocolError):
            book.record("F03", result="pass", evidence=incomplete_f03)
        # R-01: empty list evidence must be rejected.
        empty_list_f04 = {
            "notes": "b01-b06 ok",
            "backup_sha256": "a" * 64,
            "negative_codes": [],
        }
        with self.assertRaises(ProtocolError):
            book.record("F04", result="pass", evidence=empty_list_f04)
        book.record("F01", result="pass", evidence=_pass_evidence("F01"))
        self.assertEqual(book.results["F01"]["result"], "pass")

    def test_mark_all_not_run_exports_engineering_ready(self):
        book = IsolationRunBook(isolation_authorized=False)
        book.begin(release_sha="6b2dca3", obs_version="30.0.0")
        book.mark_all_not_run(reason="awaiting isolation OBS authorization")
        session = book.to_acceptance_session()
        report = evaluate_engineering(
            tracked_paths=["README.md"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="6b2dca3",
        )
        session.import_engineering_report(report)
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "engineering_ready")
        self.assertFalse(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

    def test_authorized_full_pass_can_isolation_pass(self):
        book = IsolationRunBook(isolation_authorized=True)
        book.begin(release_sha="6b2dca3", obs_version="30.0.0")
        for item_id in sorted(PROCEDURE_IDS):
            book.record(item_id, result="pass", evidence=_pass_evidence(item_id))
        session = book.to_acceptance_session()
        report = evaluate_engineering(
            tracked_paths=["README.md"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="6b2dca3",
        )
        session.import_engineering_report(report)
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "isolation_pass")
        self.assertTrue(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

    def test_export_requires_begin_and_all_items(self):
        book = IsolationRunBook(isolation_authorized=False)
        with self.assertRaises(ProtocolError):
            book.to_acceptance_session()
        book.begin(release_sha="6b2dca3", obs_version="30.0.0")
        book.record("F01", result="not_run", evidence={"notes": "partial"})
        with self.assertRaises(ProtocolError):
            book.to_acceptance_session()

    def test_export_requires_begin_even_when_results_full(self):
        # B-02: begin() gate must not be shadowed by the all-items check.
        book = IsolationRunBook(isolation_authorized=False)
        book.results = {
            item_id: {"result": "not_run", "evidence": {"notes": "x"}, "notes": "x"}
            for item_id in sorted(PROCEDURE_IDS)
        }
        with self.assertRaises(ProtocolError) as ctx:
            book.to_acceptance_session()
        self.assertIn("begin", str(ctx.exception).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
