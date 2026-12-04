"""A3 engineering-ready export tests. Never starts OBS."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a1.catalog import FUNCTIONAL_IDS  # noqa: E402
from yx_cwb_a3.export import (  # noqa: E402
    SCHEMA,
    export_engineering_ready,
    write_engineering_ready_report,
)
from yx_cwb_a3.packages import ACCEPTANCE_PACKAGES  # noqa: E402
from yx_cwb_a3.protocol import ProtocolError  # noqa: E402


class PackageCatalogTests(unittest.TestCase):
    def test_acceptance_packages_exact_tuple(self):
        # B-01: pin exact membership so dropping yx_cwb_a2 cannot stay green.
        self.assertEqual(
            ACCEPTANCE_PACKAGES,
            ("yx_cwb_a1", "yx_cwb_a2", "yx_cwb_a3"),
        )


class ExportTests(unittest.TestCase):
    def test_healthy_repo_exports_engineering_ready(self):
        report = export_engineering_ready(
            repo_root=ROOT,
            release_sha="162ce32",
            tracked_paths=["README.md"],
            portable_ci_ok=True,
            windows_ci_ok=True,
        )
        self.assertEqual(report["schema"], SCHEMA)
        self.assertEqual(report["verdict"]["status"], "engineering_ready")
        self.assertFalse(report["isolation_authorized"])
        self.assertFalse(report["isolation_pass"])
        self.assertFalse(report["customer_install_authorized"])
        self.assertEqual(set(report["functional"]), FUNCTIONAL_IDS)
        for row in report["functional"].values():
            self.assertEqual(row["result"], "not_run")
        self.assertEqual(
            report["acceptance_packages"],
            ["yx_cwb_a1", "yx_cwb_a2", "yx_cwb_a3"],
        )
        for package in ("yx_cwb_a1", "yx_cwb_a2", "yx_cwb_a3"):
            self.assertTrue(
                any(path.startswith(f"product/{package}/") for path in report["acceptance_inventory"]),
                msg=f"missing inventory coverage for {package}",
            )

    def test_ci_fail_blocks_export(self):
        with self.assertRaises(ProtocolError):
            export_engineering_ready(
                repo_root=ROOT,
                release_sha="162ce32",
                tracked_paths=["README.md"],
                portable_ci_ok=False,
                windows_ci_ok=True,
            )

    def test_forbidden_path_blocks_export(self):
        with self.assertRaises(ProtocolError):
            export_engineering_ready(
                repo_root=ROOT,
                release_sha="162ce32",
                tracked_paths=["review/runtime-private/secret.txt"],
                portable_ci_ok=True,
                windows_ci_ok=True,
            )

    def test_missing_acceptance_package_blocks_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "product").mkdir()
            with self.assertRaises(ProtocolError):
                export_engineering_ready(
                    repo_root=root,
                    release_sha="162ce32",
                    tracked_paths=["README.md"],
                    portable_ci_ok=True,
                    windows_ci_ok=True,
                )

    def test_write_refuses_isolation_pass_flag(self):
        report = export_engineering_ready(
            repo_root=ROOT,
            release_sha="162ce32",
            tracked_paths=["README.md"],
            portable_ci_ok=True,
            windows_ci_ok=True,
        )
        bad = dict(report)
        bad["isolation_pass"] = True
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            with self.assertRaises(ProtocolError):
                write_engineering_ready_report(path, bad)

    def test_write_refuses_customer_install_flag(self):
        # R-01: pin customer-install write refusal (M6).
        report = export_engineering_ready(
            repo_root=ROOT,
            release_sha="162ce32",
            tracked_paths=["README.md"],
            portable_ci_ok=True,
            windows_ci_ok=True,
        )
        bad = dict(report)
        bad["customer_install_authorized"] = True
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad-install.json"
            with self.assertRaises(ProtocolError):
                write_engineering_ready_report(path, bad)

    def test_write_roundtrip(self):
        report = export_engineering_ready(
            repo_root=ROOT,
            release_sha="162ce32",
            tracked_paths=["README.md"],
            portable_ci_ok=True,
            windows_ci_ok=True,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ready.json"
            write_engineering_ready_report(path, report)
            loaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["verdict"]["status"], "engineering_ready")
        self.assertFalse(loaded["isolation_pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
