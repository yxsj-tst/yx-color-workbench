"""Unit tests for Method B soft → limited RGB chain orchestrator (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from method_b_soft_sdr_chain import (  # noqa: E402
    POLICY_ID,
    run_method_b_soft_sdr_chain_v01,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_soft_sdr_chain",
        ROOT / "tools" / "verify_method_b_soft_sdr_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class MethodBSoftSdrChainTests(unittest.TestCase):
    def test_black_codes(self):
        result = run_method_b_soft_sdr_chain_v01([0.0, 0.0, 0.0])
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["limited_rgb_codes"], [16, 16, 16])
        self.assertFalse(result["clipped_flag"])

    def test_peak_white_codes(self):
        result = run_method_b_soft_sdr_chain_v01([1.0, 1.0, 1.0])
        self.assertEqual(result["limited_rgb_codes"], [235, 235, 235])

    def test_parallel_ycbcr_role(self):
        result = run_method_b_soft_sdr_chain_v01(
            [0.75, 0.75, 0.75], include_parallel_ycbcr=True
        )
        self.assertEqual(
            result["parallel_output"]["role"],
            "parallel_output_not_serial_after_rgb_quant",
        )
        self.assertIn(
            "sdr-output-ycbcr-limited/v0.1", result["parallel_output"]
        )

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (
                ROOT / "tests/reference/method-b-soft-sdr-chain-v0.1.json"
            ).read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_chain_vector(vector, tolerance))
        verifier.verify_invalid_vectors(data.get("invalid_hlg_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()
