"""Unit tests for stage-trace registry validation (no OBS)."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from stage_trace import (  # noqa: E402
    POLICY_ID,
    load_stage_trace_registry,
    validate_registry,
    validate_stage,
    validate_stage_edge,
)


REGISTRY_PATH = ROOT / "tests" / "reference" / "stage-trace-v0.1.json"


class StageTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_stage_trace_registry(REGISTRY_PATH)

    def test_policy_id(self):
        self.assertEqual(self.registry["policy"], POLICY_ID)

    def test_unique_stage_ids_in_fixture(self):
        ids = [stage["id"] for stage in self.registry["stages"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_legal_edge_sample(self):
        validate_stage_edge(self.registry, "range_expand", "bt709_oetf")

    def test_forbidden_scinetone_to_working_domain(self):
        with self.assertRaisesRegex(ValueError, "forbidden_stage_edge"):
            validate_stage_edge(self.registry, "scinetone_look", "working_domain_primary")

    def test_forbidden_parallel_quant_serial(self):
        with self.assertRaisesRegex(ValueError, "forbidden_stage_edge"):
            validate_stage_edge(self.registry, "sdr_quant_limited", "sdr_ycbcr_limited")

    def test_undeclared_edge_rejected(self):
        with self.assertRaisesRegex(ValueError, "undeclared_stage_edge"):
            validate_stage_edge(self.registry, "bt709_oetf", "sdr_quant_limited")

    def test_unknown_stage_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown_stage_to:missing_stage"):
            validate_stage_edge(self.registry, "range_expand", "missing_stage")

    def test_duplicate_stage_id_rejected(self):
        bad = copy.deepcopy(self.registry)
        bad["stages"].append(copy.deepcopy(bad["stages"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate_stage_id"):
            validate_registry(bad)

    def test_invalid_role_rejected(self):
        bad = copy.deepcopy(self.registry)
        bad["stages"][0]["role"] = "invalid_role"
        with self.assertRaisesRegex(ValueError, "invalid_stage_role"):
            validate_registry(bad)

    def test_invalid_status_rejected(self):
        bad = copy.deepcopy(self.registry)
        bad["stages"][0]["status"] = "active_hardware"
        with self.assertRaisesRegex(ValueError, "invalid_stage_status"):
            validate_registry(bad)

    def test_edge_unknown_from_in_registry_edges(self):
        bad = copy.deepcopy(self.registry)
        bad["edges"].append({"from": "no_such_stage", "to": "range_expand"})
        with self.assertRaisesRegex(ValueError, "unknown_stage_from"):
            validate_registry(bad)

    def test_stage_missing_field(self):
        with self.assertRaisesRegex(ValueError, "missing_stage_fields"):
            validate_stage({"id": "x", "policy": "p/v0", "role": "other"})

    def test_registry_json_roundtrip(self):
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        validate_registry(data)


if __name__ == "__main__":
    unittest.main()