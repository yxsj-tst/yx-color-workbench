"""A1 isolation acceptance pack tests. Never starts OBS."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a1.catalog import (  # noqa: E402
    ENGINEERING_IDS,
    FUNCTIONAL_IDS,
    NON_ACCEPTANCE_IDS,
    REQUIRED_PRODUCT_PACKAGES,
)
from yx_cwb_a1.engineering import evaluate_engineering, scan_forbidden_paths  # noqa: E402
from yx_cwb_a1.protocol import ProtocolError  # noqa: E402
from yx_cwb_a1.session import AcceptanceSession  # noqa: E402


class CatalogTests(unittest.TestCase):
    def test_catalog_covers_section_two(self):
        self.assertEqual(len(FUNCTIONAL_IDS), 5)
        self.assertEqual(FUNCTIONAL_IDS, frozenset({"F01", "F02", "F03", "F04", "F05"}))
        self.assertEqual(ENGINEERING_IDS, frozenset({"E01", "E02", "E03"}))
        self.assertEqual(NON_ACCEPTANCE_IDS, frozenset({"N01", "N02", "N03"}))
        self.assertEqual(
            REQUIRED_PRODUCT_PACKAGES,
            ("yx_cwb_s1", "yx_cwb_s2", "yx_cwb_s3", "yx_cwb_s4", "yx_cwb_s5", "yx_cwb_s6"),
        )


class EngineeringTests(unittest.TestCase):
    def test_forbidden_paths_detected(self):
        hits = scan_forbidden_paths(
            [
                "product/yx_cwb_s1/__init__.py",
                "review/runtime-private/secret.json",
                r"review\intake\private\frame.png",
            ]
        )
        self.assertCountEqual(
            hits,
            ["review/runtime-private/secret.json", "review/intake/private/frame.png"],
        )

    def test_evaluate_engineering_pass_on_repo(self):
        report = evaluate_engineering(
            tracked_paths=["product/yx_cwb_s1/__init__.py", "README.md"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="bdc79b6",
        )
        self.assertTrue(report["all_pass"])
        self.assertEqual(report["items"]["E01"]["result"], "pass")
        self.assertEqual(report["items"]["E02"]["result"], "pass")
        self.assertEqual(report["items"]["E03"]["result"], "pass")
        self.assertGreaterEqual(report["items"]["E03"]["inventory_count"], 6)

    def test_evaluate_engineering_fails_ci_and_forbidden_and_missing_pkg(self):
        bad_ci = evaluate_engineering(
            tracked_paths=[],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=False,
            release_sha="bdc79b6",
        )
        self.assertEqual(bad_ci["items"]["E01"]["result"], "fail")
        self.assertFalse(bad_ci["all_pass"])

        bad_paths = evaluate_engineering(
            tracked_paths=[".ci-deps/sdk/a.h"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="bdc79b6",
        )
        self.assertEqual(bad_paths["items"]["E02"]["result"], "fail")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "product").mkdir()
            report = evaluate_engineering(
                tracked_paths=[],
                repo_root=root,
                portable_ci_ok=True,
                windows_ci_ok=True,
                release_sha="deadbeef",
            )
            self.assertEqual(report["items"]["E03"]["result"], "fail")
            self.assertIn("missing package", report["items"]["E03"]["reason"])


class SessionTests(unittest.TestCase):
    def _fill_engineering(self, session: AcceptanceSession) -> None:
        for item_id in sorted(ENGINEERING_IDS):
            session.record_engineering(item_id, result="pass", evidence="ok")

    def _fill_functional(self, session: AcceptanceSession, *, result: str) -> None:
        for item_id in sorted(FUNCTIONAL_IDS):
            session.record_functional(item_id, result=result, evidence="probe")

    def test_functional_pass_requires_isolation_auth(self):
        session = AcceptanceSession(isolation_authorized=False)
        with self.assertRaises(ProtocolError):
            session.record_functional("F01", result="pass", evidence="obs run")
        session.record_functional("F01", result="not_run", evidence="no auth")
        self.assertEqual(session.functional["F01"]["result"], "not_run")

        authorized = AcceptanceSession(isolation_authorized=True)
        authorized.record_functional("F01", result="pass", evidence="isolation log")
        self.assertEqual(authorized.functional["F01"]["result"], "pass")

    def test_non_acceptance_cannot_count_as_pass(self):
        session = AcceptanceSession(isolation_authorized=True)
        with self.assertRaises(ProtocolError):
            session.reject_non_acceptance_as_pass("N02")
        with self.assertRaises(ProtocolError):
            session.record_functional("N01", result="pass", evidence="bogus")

    def test_verdict_engineering_ready_without_obs(self):
        session = AcceptanceSession(isolation_authorized=False)
        self._fill_engineering(session)
        self._fill_functional(session, result="not_run")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "engineering_ready")
        self.assertFalse(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

    def test_verdict_isolation_pass_only_when_authorized_and_all_pass(self):
        session = AcceptanceSession(isolation_authorized=True)
        self._fill_engineering(session)
        self._fill_functional(session, result="pass")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "isolation_pass")
        self.assertTrue(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

        # Without auth, even if somehow only not_run filled, never isolation_pass.
        blocked = AcceptanceSession(isolation_authorized=False)
        self._fill_engineering(blocked)
        self._fill_functional(blocked, result="not_run")
        self.assertNotEqual(blocked.verdict()["status"], "isolation_pass")

    def test_verdict_fail_and_incomplete(self):
        session = AcceptanceSession(isolation_authorized=True)
        self.assertEqual(session.verdict()["status"], "incomplete")
        self._fill_engineering(session)
        session.record_functional("F01", result="fail", evidence="broke")
        for item_id in sorted(FUNCTIONAL_IDS - {"F01"}):
            session.record_functional(item_id, result="pass", evidence="ok")
        self.assertEqual(session.verdict()["status"], "fail")

    def test_import_engineering_report(self):
        session = AcceptanceSession(isolation_authorized=False)
        report = evaluate_engineering(
            tracked_paths=["README.md"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="bdc79b6",
        )
        session.import_engineering_report(report)
        self.assertEqual(set(session.engineering), ENGINEERING_IDS)
        self._fill_functional(session, result="not_run")
        self.assertEqual(session.verdict()["status"], "engineering_ready")


if __name__ == "__main__":
    unittest.main(verbosity=2)
