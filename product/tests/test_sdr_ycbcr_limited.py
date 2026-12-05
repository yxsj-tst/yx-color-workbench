"""Unit tests for SDR BT.709 limited-range Y′CbCr reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from sdr_ycbcr_limited import (  # noqa: E402
    CODE_C_MID,
    CODE_Y_BLACK,
    CODE_Y_WHITE,
    pack_limited_ycbcr,
    rgb_to_ycbcr_float,
    unpack_limited_ycbcr,
)


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_sdr_ycbcr_limited",
        ROOT / "tools" / "verify_sdr_ycbcr_limited.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SdrYcbcrLimitedTests(unittest.TestCase):
    def test_pack_black_white_gray(self):
        self.assertEqual(pack_limited_ycbcr([0.0, 0.0, 0.0])[0], [16, 128, 128])
        self.assertEqual(pack_limited_ycbcr([1.0, 1.0, 1.0])[0], [235, 128, 128])
        y, cb, cr = rgb_to_ycbcr_float([0.5, 0.5, 0.5])
        self.assertAlmostEqual(y, 0.5)
        self.assertAlmostEqual(cb, 0.5)
        self.assertAlmostEqual(cr, 0.5)

    def test_neutral_chroma_mid(self):
        codes, clipped = pack_limited_ycbcr([0.25, 0.25, 0.25])
        self.assertFalse(clipped)
        self.assertEqual(codes[1], CODE_C_MID)
        self.assertEqual(codes[2], CODE_C_MID)

    def test_clip_sets_flag(self):
        codes, clipped = pack_limited_ycbcr([1.2, 0.5, -0.1])
        self.assertTrue(clipped)
        self.assertTrue(CODE_Y_BLACK <= codes[0] <= CODE_Y_WHITE)

    def test_unpack_round_trip_in_gamut(self):
        signal = [0.25, 0.5, 0.75]
        codes, _ = pack_limited_ycbcr(signal)
        restored = unpack_limited_ycbcr(codes)
        codes2, _ = pack_limited_ycbcr(restored)
        self.assertEqual(codes, codes2)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/sdr-output-ycbcr-limited-v0.1.json").read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        max_rt = int(data["tolerances"]["round_trip_max_code_error"])
        for vector in data["vectors"]:
            verifier.verify_vector(vector, max_rt)


if __name__ == "__main__":
    unittest.main()