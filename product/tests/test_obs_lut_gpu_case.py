"""Offline checks for the OBS GPU LUT case tool (no OBS launch)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "tools"))

import run_obs_lut_gpu_case as obs_case  # noqa: E402


class ObsLutCaseTests(unittest.TestCase):
    def test_scene_collection_applies_clut_filter(self):
        collection = obs_case.build_scene_collection(
            name="Case",
            image_path=Path("C:/tmp/source.png"),
            lut_path=Path("C:/tmp/grade.cube"),
        )
        sources = {source["name"]: source for source in collection["sources"]}
        image = sources["YX LUT Source"]
        scene = sources["YX LUT Scene"]
        self.assertEqual(image["id"], "image_source")
        self.assertEqual(image["settings"]["file"], str(Path("C:/tmp/source.png")))
        self.assertEqual(len(image["filters"]), 1)
        lut = image["filters"][0]
        self.assertEqual(lut["id"], "clut_filter")
        self.assertTrue(lut["enabled"])
        self.assertEqual(lut["settings"]["image_path"], str(Path("C:/tmp/grade.cube")))
        self.assertEqual(lut["settings"]["clut_amount"], 1.0)
        item = scene["settings"]["items"][0]
        self.assertEqual(item["source_uuid"], image["uuid"])

    def test_compare_images_metrics(self):
        expected = np.zeros((2, 2, 3))
        expected[..., 0] = 0.5
        exact = obs_case.compare_images(expected.copy(), expected)
        self.assertEqual(exact["max_diff"], 0.0)
        self.assertEqual(exact["mean_diff"], 0.0)
        shifted = expected.copy()
        shifted[0, 0, 0] += 4.0 / 255.0
        mismatch = obs_case.compare_images(shifted, expected)
        self.assertGreaterEqual(mismatch["max_diff"], 4.0)
        self.assertGreater(mismatch["pixels_over_2"], 0)

    def test_compare_rejects_shape_mismatch(self):
        with self.assertRaises(ValueError):
            obs_case.compare_images(np.zeros((2, 2, 3)), np.zeros((3, 2, 3)))

    def test_source_image_and_state(self):
        image = obs_case.build_source_image(64, 36)
        self.assertEqual(image.shape, (36, 64, 3))
        self.assertGreaterEqual(float(image.min()), 0.0)
        self.assertLessEqual(float(image.max()), 1.0)
        state = obs_case.build_grade_state()
        from yx_cwb_s2.grade_state import SCHEMA_V16, validate_grade_state

        self.assertEqual(validate_grade_state(state)["schema"], SCHEMA_V16)


if __name__ == "__main__":
    unittest.main()
