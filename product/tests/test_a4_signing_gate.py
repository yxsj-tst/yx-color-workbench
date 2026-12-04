"""A4 signing vendor gate tests. No purchase, install, or OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a4.candidates import (  # noqa: E402
    CANDIDATE_IDS,
    CANDIDATES,
    OWNER_SELECTED_VENDOR_ID,
    SELECTION_CRITERIA,
)
from yx_cwb_a4.gate import (  # noqa: E402
    assert_customer_artifact_allowed,
    evaluate_customer_delivery,
    list_candidates,
    selection_status,
)
from yx_cwb_a4.protocol import ProtocolError  # noqa: E402


class CandidateCatalogTests(unittest.TestCase):
    def test_candidates_exact_ids_and_pending_selection(self):
        self.assertEqual(CANDIDATE_IDS, frozenset({"C01", "C02", "C03"}))
        self.assertEqual(len(CANDIDATES), 3)
        self.assertIsNone(OWNER_SELECTED_VENDOR_ID)
        self.assertGreaterEqual(len(SELECTION_CRITERIA), 4)
        for item in CANDIDATES:
            self.assertEqual(item["status"], "candidate")


class GateTests(unittest.TestCase):
    def test_selection_status_refuses_customer_install(self):
        status = selection_status()
        self.assertEqual(len(status["candidates"]), 3)
        self.assertFalse(status["owner_selection_complete"])
        self.assertFalse(status["customer_install_authorized"])
        self.assertFalse(status["purchase_authorized"])
        self.assertFalse(status["signing_performed"])
        self.assertEqual(list_candidates()[0]["id"], "C01")

    def test_evaluate_blocks_without_owner_selection(self):
        result = evaluate_customer_delivery(artifact_signed=False)
        self.assertFalse(result["customer_delivery_allowed"])
        self.assertFalse(result["customer_install_authorized"])
        self.assertEqual(result["reason"], "owner_selection_missing")
        signed = evaluate_customer_delivery(artifact_signed=True)
        self.assertEqual(signed["reason"], "owner_selection_missing")
        self.assertFalse(signed["customer_delivery_allowed"])

    def test_assert_raises_without_owner_selection(self):
        with self.assertRaises(ProtocolError):
            assert_customer_artifact_allowed(artifact_signed=False)
        with self.assertRaises(ProtocolError):
            assert_customer_artifact_allowed(artifact_signed=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
