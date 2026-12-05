"""Unit tests for out-of-range/v0.1 registry loader and verifier replay."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from out_of_range import (  # noqa: E402
    POLICY_ID,
    describe_out_of_range_registry,
    load_out_of_range_registry,
    validate_registry,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_out_of_range",
        ROOT / "tools" / "verify_out_of_range.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class OutOfRangeRegistryTests(unittest.TestCase):
    def test_load_registry_policy(self):
        data = load_out_of_range_registry()
        self.assertEqual(data["policy"], POLICY_ID)
        validate_registry(data)
        self.assertGreaterEqual(len(data["stages"]), 10)
        stage_ids = {entry["stage_id"] for entry in data["stages"]}
        self.assertIn("delivery_premultiply", stage_ids)
        self.assertIn("display_over", stage_ids)

    def test_describe_lists_all_stages(self):
        data = load_out_of_range_registry()
        desc = describe_out_of_range_registry(data)
        self.assertEqual(desc["policy"], POLICY_ID)
        self.assertEqual(desc["stage_count"], len(data["stages"]))

    def test_reject_probe_dispatches(self):
        verify = _load_verifier()
        probe = {
            "id": "unit_alpha_reject",
            "probe_kind": "alpha_reject",
            "alpha_in": -0.5,
            "expect": {"outcome": "reject", "error_code": "invalid_alpha"},
        }
        verify.run_probe(probe, 1e-12)

    def test_clip_probe_dispatches(self):
        verify = _load_verifier()
        probe = {
            "id": "unit_alpha_clip",
            "probe_kind": "alpha_validate",
            "alpha_in": 2.0,
            "expect": {
                "outcome": "success",
                "alpha_out": 1.0,
                "clipped_flag": True,
            },
        }
        verify.run_probe(probe, 1e-12)

    def test_honesty_flags(self):
        data = load_out_of_range_registry()
        honesty = data["honesty"]
        self.assertFalse(honesty["p2_gate"])
        self.assertFalse(honesty["hardware_chain"])
        self.assertFalse(honesty["invents_color_math"])

    def test_slog2_superrange_probe_replay(self):
        verify = _load_verifier()
        data = load_out_of_range_registry()
        stage = next(s for s in data["stages"] if s["stage_id"] == "slog2_normalize")
        probe = next(p for p in stage["probes"] if p["id"] == "linear_superrange_preserved")
        err = verify.run_probe(probe, float(data["tolerance_max_abs"]))
        self.assertLessEqual(err, float(data["tolerance_max_abs"]))

    def test_delivery_and_display_over_probes_replay(self):
        verify = _load_verifier()
        data = load_out_of_range_registry()
        for stage_id, probe_id in (
            ("delivery_premultiply", "invalid_mode_reject"),
            ("delivery_premultiply", "alpha_gt1_clip_straight"),
            ("display_over", "invalid_src_mode_reject"),
            ("display_over", "src_alpha_gt1_clip"),
        ):
            stage = next(s for s in data["stages"] if s["stage_id"] == stage_id)
            probe = next(p for p in stage["probes"] if p["id"] == probe_id)
            err = verify.run_probe(probe, float(data["tolerance_max_abs"]))
            self.assertLessEqual(err, float(data["tolerance_max_abs"]))


if __name__ == "__main__":
    unittest.main()