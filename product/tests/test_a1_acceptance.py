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
    FORBIDDEN_TREE_PREFIXES,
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
        self.assertEqual(
            FORBIDDEN_TREE_PREFIXES,
            (
                "review/runtime-private/",
                "review/intake/private/",
                ".ci-deps/",
                ".ci-output/",
            ),
        )


class EngineeringTests(unittest.TestCase):
    def test_forbidden_paths_detected(self):
        hits = scan_forbidden_paths(
            [
                "product/yx_cwb_s1/__init__.py",
                "product/ok.py",
                "review/runtime-private/secret.json",
                "review/runtime-private/other.bin",
                "review/runtime-private",
                r"review\intake\private\frame.png",
                ".ci-deps/other.h",
                ".ci-output/build/a.obj",
                "Review/runtime-private/secret.json",
                "review/Intake/Private/x.png",
                ".CI-DEPS/a.h",
                ".CI-OUTPUT/a.obj",
            ]
        )
        self.assertIn("review/runtime-private/secret.json", hits)
        self.assertIn("review/runtime-private/other.bin", hits)
        self.assertIn("review/runtime-private", hits)
        self.assertIn("review/intake/private/frame.png", hits)
        self.assertIn(".ci-deps/other.h", hits)
        self.assertIn(".ci-output/build/a.obj", hits)
        self.assertIn("Review/runtime-private/secret.json", hits)
        self.assertIn("review/Intake/Private/x.png", hits)
        self.assertIn(".CI-DEPS/a.h", hits)
        self.assertIn(".CI-OUTPUT/a.obj", hits)
        self.assertNotIn("product/ok.py", hits)
        self.assertNotIn("product/yx_cwb_s1/__init__.py", hits)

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
        inventory = report["items"]["E03"]["inventory"]
        for package in REQUIRED_PRODUCT_PACKAGES:
            self.assertTrue(
                any(path.startswith(f"product/{package}/") for path in inventory),
                package,
            )

    def test_evaluate_engineering_fails_ci_and_forbidden_and_missing_pkg(self):
        bad_windows = evaluate_engineering(
            tracked_paths=[],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=False,
            release_sha="bdc79b6",
        )
        self.assertEqual(bad_windows["items"]["E01"]["result"], "fail")
        self.assertFalse(bad_windows["all_pass"])

        bad_portable = evaluate_engineering(
            tracked_paths=[],
            repo_root=ROOT,
            portable_ci_ok=False,
            windows_ci_ok=True,
            release_sha="bdc79b6",
        )
        self.assertEqual(bad_portable["items"]["E01"]["result"], "fail")
        self.assertEqual(bad_portable["items"]["E01"]["reason"], "ci_not_green")
        self.assertFalse(bad_portable["all_pass"])
        self.assertFalse(bad_portable["items"]["E01"]["portable_ci_ok"])
        self.assertTrue(bad_portable["items"]["E01"]["windows_ci_ok"])

        bad_paths = evaluate_engineering(
            tracked_paths=[".ci-deps/sdk/a.h", ".ci-output/build/a.obj"],
            repo_root=ROOT,
            portable_ci_ok=True,
            windows_ci_ok=True,
            release_sha="bdc79b6",
        )
        self.assertEqual(bad_paths["items"]["E02"]["result"], "fail")
        self.assertIn(".ci-output/build/a.obj", bad_paths["items"]["E02"]["hits"])

        with self.assertRaises(ProtocolError):
            evaluate_engineering(
                tracked_paths=[],
                repo_root=ROOT,
                portable_ci_ok=True,
                windows_ci_ok=True,
                release_sha="abc",
            )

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

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            product = root / "product"
            product.mkdir()
            for package in REQUIRED_PRODUCT_PACKAGES:
                if package == "yx_cwb_s6":
                    continue
                pkg = product / package
                pkg.mkdir()
                (pkg / "__init__.py").write_text("# stub\n", encoding="utf-8")
            missing_s6 = evaluate_engineering(
                tracked_paths=[],
                repo_root=root,
                portable_ci_ok=True,
                windows_ci_ok=True,
                release_sha="deadbeef",
            )
            self.assertEqual(missing_s6["items"]["E03"]["result"], "fail")
            self.assertIn("yx_cwb_s6", missing_s6["items"]["E03"]["reason"])
            self.assertFalse(missing_s6["all_pass"])
            self.assertEqual(missing_s6["items"]["E03"]["inventory_count"], 0)


class SessionTests(unittest.TestCase):
    def _fill_engineering(self, session: AcceptanceSession, *, result: str = "pass") -> None:
        for item_id in sorted(ENGINEERING_IDS):
            session.record_engineering(item_id, result=result, evidence="ok")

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
        for item_id in ("N01", "N02", "N03"):
            with self.assertRaises(ProtocolError):
                session.record_engineering(item_id, result="pass", evidence="bogus")

    def test_verdict_engineering_ready_without_obs(self):
        session = AcceptanceSession(isolation_authorized=False)
        self._fill_engineering(session)
        self._fill_functional(session, result="not_run")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "engineering_ready")
        self.assertFalse(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

    def test_verdict_authorized_not_run_is_not_isolation_pass(self):
        session = AcceptanceSession(isolation_authorized=True)
        self._fill_engineering(session)
        self._fill_functional(session, result="not_run")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "engineering_ready")
        self.assertFalse(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

        mixed = AcceptanceSession(isolation_authorized=True)
        self._fill_engineering(mixed)
        mixed.record_functional("F01", result="not_run", evidence="pending")
        for item_id in sorted(FUNCTIONAL_IDS - {"F01"}):
            mixed.record_functional(item_id, result="pass", evidence="ok")
        mixed_verdict = mixed.verdict()
        self.assertNotEqual(mixed_verdict["status"], "isolation_pass")
        self.assertFalse(mixed_verdict["isolation_pass"])
        self.assertFalse(mixed_verdict["customer_install_authorized"])

    def test_verdict_isolation_pass_only_when_authorized_and_all_pass(self):
        session = AcceptanceSession(isolation_authorized=True)
        self._fill_engineering(session)
        self._fill_functional(session, result="pass")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "isolation_pass")
        self.assertTrue(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

        blocked = AcceptanceSession(isolation_authorized=False)
        self._fill_engineering(blocked)
        self._fill_functional(blocked, result="not_run")
        self.assertNotEqual(blocked.verdict()["status"], "isolation_pass")

    def test_verdict_fail_and_incomplete(self):
        empty = AcceptanceSession(isolation_authorized=True)
        incomplete = empty.verdict()
        self.assertEqual(incomplete["status"], "incomplete")
        self.assertFalse(incomplete["isolation_pass"])
        self.assertFalse(incomplete["customer_install_authorized"])

        session = AcceptanceSession(isolation_authorized=True)
        self._fill_engineering(session)
        session.record_functional("F01", result="fail", evidence="broke")
        for item_id in sorted(FUNCTIONAL_IDS - {"F01"}):
            session.record_functional(item_id, result="pass", evidence="ok")
        failed = session.verdict()
        self.assertEqual(failed["status"], "fail")
        self.assertFalse(failed["isolation_pass"])
        self.assertFalse(failed["customer_install_authorized"])

    def test_engineering_fail_blocks_isolation_pass(self):
        session = AcceptanceSession(isolation_authorized=True)
        session.record_engineering("E01", result="fail", evidence="ci_not_green")
        session.record_engineering("E02", result="pass", evidence="ok")
        session.record_engineering("E03", result="pass", evidence="ok")
        self._fill_functional(session, result="pass")
        self.assertEqual(session.engineering["E01"]["result"], "fail")
        verdict = session.verdict()
        self.assertEqual(verdict["status"], "fail")
        self.assertFalse(verdict["isolation_pass"])
        self.assertFalse(verdict["customer_install_authorized"])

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
