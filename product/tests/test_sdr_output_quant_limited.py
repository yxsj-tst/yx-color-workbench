"""Unit tests for SDR limited-range RGB quant reference (no OBS)."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from sdr_output_quant_limited import CODE_BLACK, CODE_WHITE, pack_limited_rgb, unpack_limited_rgb  # noqa: E402


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_sdr_output_quant_limited",
        ROOT / "tools" / "verify_sdr_output_quant_limited.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SdrOutputQuantLimitedTests(unittest.TestCase):
    def test_pack_unpack_black_white(self):
        self.assertEqual(pack_limited_rgb([0.0, 0.0, 0.0])[0], [16, 16, 16])
        self.assertEqual(pack_limited_rgb([1.0, 1.0, 1.0])[0], [235, 235, 235])

    def test_clip_sets_flag(self):
        codes, clipped = pack_limited_rgb([1.2, 0.5, -0.1])
        self.assertTrue(clipped)
        self.assertTrue(all(CODE_BLACK <= code <= CODE_WHITE for code in codes))

    def test_unpack_inverts_pack_for_in_gamut(self):
        signal = [0.25, 0.5, 0.75]
        codes, _ = pack_limited_rgb(signal)
        restored = unpack_limited_rgb(codes)
        codes2, _ = pack_limited_rgb(restored)
        self.assertEqual(codes, codes2)

    def test_fixed_vectors_verifier(self):
        data = json.loads(
            (ROOT / "tests/reference/sdr-output-quant-limited-v0.1.json").read_text(encoding="utf-8")
        )
        verifier = _load_verifier()
        max_rt = int(data["tolerances"]["round_trip_max_code_error"])
        for vector in data["vectors"]:
            verifier.verify_vector(vector, max_rt)


if __name__ == "__main__":
    unittest.main()