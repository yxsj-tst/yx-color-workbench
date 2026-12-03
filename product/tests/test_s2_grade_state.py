"""S2 grade_state validation and hashing. Never starts OBS."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_state import (  # noqa: E402
    SCHEMA,
    ProtocolError,
    content_hash,
    neutral_grade_state,
    validate_grade_state,
)
from yx_cwb_s2.named_keys import FORBIDDEN_SUBSTRINGS, NAMED_KEYS  # noqa: E402


class GradeStateTests(unittest.TestCase):
    def test_neutral_validates_and_hashes_stable(self):
        state = neutral_grade_state(revision=3)
        out = validate_grade_state(state)
        self.assertEqual(out["schema"], SCHEMA)
        self.assertEqual(out["revision"], 3)
        h1 = content_hash(state)
        other = neutral_grade_state(revision=9)
        self.assertEqual(content_hash(other), h1)
        self.assertEqual(len(h1), 64)

    def test_rejects_extra_and_missing(self):
        state = neutral_grade_state()
        bad = copy.deepcopy(state)
        bad["extra"] = 1
        with self.assertRaises(ProtocolError):
            validate_grade_state(bad)
        missing = copy.deepcopy(state)
        del missing["cdl"]
        with self.assertRaises(ProtocolError):
            validate_grade_state(missing)

    def test_rejects_bad_ranges(self):
        state = neutral_grade_state()
        state["primary"]["contrast"] = 0.0
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)
        state = neutral_grade_state()
        state["lut"]["intensity"] = 1.5
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)
        state = neutral_grade_state()
        state["input"]["profile"] = "hlg_guess"
        with self.assertRaises(ProtocolError):
            validate_grade_state(state)

    def test_named_keys_are_product_owned(self):
        self.assertEqual(
            NAMED_KEYS,
            (
                "yx_cwb.enable",
                "yx_cwb.revision",
                "yx_cwb.grade_state_sha256",
                "yx_cwb.status_summary",
            ),
        )
        joined = " ".join(NAMED_KEYS).lower()
        for needle in FORBIDDEN_SUBSTRINGS:
            self.assertNotIn(needle, joined)


if __name__ == "__main__":
    unittest.main(verbosity=2)
