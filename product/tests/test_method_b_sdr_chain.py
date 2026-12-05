"""Unit tests for Method B → limited RGB executable CPU chain (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from method_b_sdr_chain import POLICY_ID, run_method_b_sdr_chain_v01  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_method_b_sdr_chain",
        ROOT / "tools" / "verify_method_b_sdr_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class MethodBSdrChainTests(unittest.TestCase):
    def test_reference_white_vector_end_to_end(self):
        result = run_method_b_sdr_chain_v01([0.75, 0.75, 0.75])
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["limited_rgb_codes"], [204, 204, 204])
        self.assertFalse(result["clipped_flag"])

    def test_propagates_clipped_flag_from_quant(self):
        result = run_method_b_sdr_chain_v01([1.0, 1.0, 1.0])
        self.assertEqual(result["limited_rgb_codes"], [235, 235, 235])
        self.assertFalse(result["clipped_flag"])

    def test_parallel_ycbcr_not_serial(self):
        result = run_method_b_sdr_chain_v01(
            [0.5, 0.75, 1.0],
            include_parallel_ycbcr=True,
        )
        parallel = result["parallel_output"]["sdr-output-ycbcr-limited/v0.1"]
        self.assertEqual(parallel["limited_ycbcr_codes"], [204, 145, 118])
        self.assertEqual(
            result["parallel_output"]["role"],
            "parallel_output_not_serial_after_rgb_quant",
        )

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/method-b-sdr-chain-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_chain_vector(vector, tolerance))
        verifier.verify_invalid_vectors(data.get("invalid_hlg_vectors", []))
        self.assertLessEqual(worst, tolerance)

    def test_invalid_hlg_rejected(self):
        verifier = _load_verifier()
        with self.assertRaises(AssertionError):
            verifier.verify_invalid_vectors(
                [
                    {
                        "id": "should_fail_open",
                        "hlg_rgb": [0.5, 0.5, 0.5],
                        "expected_error": "invalid_hlg_signal",
                    }
                ]
            )


if __name__ == "__main__":
    unittest.main()