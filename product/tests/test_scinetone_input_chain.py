"""Unit tests for S-Cinetone look input chain orchestrator (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from scinetone_input_chain import POLICY_ID, run_scinetone_input_chain_v01  # noqa: E402
from scinetone_look import WORKING_DOMAIN_STATUS  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_scinetone_input_chain",
        ROOT / "tools" / "verify_scinetone_input_chain.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ScinetoneInputChainTests(unittest.TestCase):
    def test_narrow_white_look_terminal(self):
        result = run_scinetone_input_chain_v01([235, 235, 235], 8, "narrow")
        self.assertEqual(result["policy"], POLICY_ID)
        self.assertEqual(result["look_rgb"], [1.0, 1.0, 1.0])
        self.assertFalse(result["scene_linear_decode"])
        self.assertEqual(result["working_domain"], WORKING_DOMAIN_STATUS)

    def test_superwhite_clip_propagates(self):
        result = run_scinetone_input_chain_v01([16, 128, 255], 8, "narrow")
        self.assertTrue(result["above_nominal_white"][2])
        self.assertTrue(result["clipped_flag"])
        self.assertEqual(result["look_rgb"][2], 1.0)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/scinetone-input-chain-v0.1.json").read_text(
                encoding="utf-8"
            )
        )
        verifier = _load_verifier()
        tolerance = float(data["tolerance_max_abs"])
        worst = 0.0
        for vector in data["vectors"]:
            worst = max(worst, verifier.verify_chain_vector(vector, tolerance))
        verifier.verify_invalid_vectors(data.get("invalid_vectors", []))
        self.assertLessEqual(worst, tolerance)


if __name__ == "__main__":
    unittest.main()
