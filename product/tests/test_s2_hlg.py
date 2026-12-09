"""HLG input: Method B baseline vs the repository reference pipeline."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.apply import apply_grade_state  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state_v2, validate_grade_state  # noqa: E402
from yx_cwb_s2.hlg import hlg_to_sdr_signal  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402

PROFILE = json.loads(
    (ROOT / "tests/reference/method-b-anchor-profile-v0.1.json").read_text(encoding="utf-8")
)
_spec = importlib.util.spec_from_file_location(
    "reference_method_b", ROOT / "tools/verify_method_b_anchor_profile.py"
)
_reference = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_reference)


class HLGTransformTests(unittest.TestCase):
    def test_matches_reference_pipeline(self):
        rng = np.random.default_rng(31)
        samples = [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.5, 0.5, 0.5], [0.75, 0.75, 0.75]]
        samples.extend(rng.uniform(0.0, 1.0, size=(16, 3)).tolist())
        for hlg in samples:
            expected = _reference.pipeline(hlg, PROFILE)["sdr_signal"]
            actual = hlg_to_sdr_signal(hlg)
            for channel in range(3):
                self.assertAlmostEqual(actual[channel], expected[channel], places=12)

    def test_black_and_white(self):
        self.assertEqual(hlg_to_sdr_signal([0.0, 0.0, 0.0]), [0.0, 0.0, 0.0])
        for value in hlg_to_sdr_signal([1.0, 1.0, 1.0]):
            self.assertAlmostEqual(value, 1.0, places=9)

    def test_neutral_gray_stays_neutral(self):
        signal = hlg_to_sdr_signal([0.5, 0.5, 0.5])
        self.assertAlmostEqual(signal[0], signal[1], places=12)
        self.assertAlmostEqual(signal[1], signal[2], places=12)

    def test_numpy_parity(self):
        rng = np.random.default_rng(32)
        pixels = rng.uniform(0.0, 1.0, size=(6, 5, 3))
        state = neutral_grade_state_v2()
        state["input"]["profile"] = "hlg_bt2100"
        state["primary"]["exposure_ev"] = 0.2
        reference = apply_grade_state(pixels.reshape(-1, 3).tolist(), state)
        fast = apply_grade_array(pixels, state)
        np.testing.assert_allclose(
            fast, np.asarray(reference).reshape(pixels.shape), rtol=0.0, atol=1e-9
        )

    def test_state_accepts_hlg_profile(self):
        state = neutral_grade_state_v2()
        state["input"]["profile"] = "hlg_bt2100"
        validated = validate_grade_state(state)
        out = apply_grade_state([[0.5, 0.5, 0.5]], validated)
        expected = hlg_to_sdr_signal([0.5, 0.5, 0.5])
        for channel in range(3):
            self.assertAlmostEqual(out[0][channel], expected[channel], places=9)


class HLGUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from yx_cwb_ui.app import create_app

        cls.app = create_app(["test_ui_hlg"])

    def test_combo_sets_profile(self):
        from yx_cwb_s3.stages import GRADE_STAGE_ID
        from yx_cwb_ui.app import create_main_window
        from yx_cwb_ui.bridge import WorkbenchUiBridge

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        combo = window.grade_panel.input_profile
        index = combo.findData("hlg_bt2100")
        self.assertGreaterEqual(index, 0)
        combo.setCurrentIndex(index)
        self.assertEqual(
            window.bridge.grade_snapshot()["state"]["input"]["profile"], "hlg_bt2100"
        )


if __name__ == "__main__":
    unittest.main()
