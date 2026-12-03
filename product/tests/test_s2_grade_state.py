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

NEUTRAL_HASH = "38579b7f006db86e4c972a24e4504e113a868b5d367d60644329aec66713f191"


class GradeStateTests(unittest.TestCase):
    def test_neutral_validates_and_hashes_stable(self):
        state = neutral_grade_state(revision=3)
        out = validate_grade_state(state)
        self.assertEqual(out["schema"], SCHEMA)
        self.assertEqual(out["revision"], 3)
        self.assertEqual(content_hash(state), NEUTRAL_HASH)
        self.assertEqual(content_hash(neutral_grade_state(revision=9)), NEUTRAL_HASH)

    def test_hash_changes_with_content(self):
        base = content_hash(neutral_grade_state())
        for mutator in (
            lambda s: s["cdl"].__setitem__("slope", [1.1, 1.0, 1.0]),
            lambda s: s["lut"].__setitem__("enabled", True),
            lambda s: s["input"].__setitem__("profile", "unconfirmed"),
            lambda s: s["primary"].__setitem__("exposure_ev", 0.5),
        ):
            state = neutral_grade_state()
            mutator(state)
            self.assertNotEqual(content_hash(state), base)

    def test_int_float_and_neg_zero_normalize(self):
        state = neutral_grade_state()
        state["primary"]["contrast"] = 1
        state["cdl"]["offset"] = [-0.0, 0.0, 0.0]
        self.assertEqual(content_hash(state), NEUTRAL_HASH)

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

    def test_rejects_bad_ranges_and_types(self):
        cases = [
            ("primary", "contrast", 0.0),
            ("lut", "intensity", 1.5),
            ("input", "profile", "hlg_guess"),
            ("input", "profile", []),
            ("cdl", "power", [1e6, 1.0, 1.0]),
            ("input", "gain", 1e308),
            ("input", "gamma", 0.02),
            ("primary", "exposure_ev", 9.0),
            ("output", "softclip", 1.0),  # span is 1.0 ok actually - use softclip > span
        ]
        for group, field, value in cases[:-1]:
            state = neutral_grade_state()
            if group == "cdl" and field == "power":
                state["cdl"]["power"] = value
            elif group == "input" and field == "profile":
                state["input"]["profile"] = value
            elif group == "input" and field == "gamma":
                state["input"]["gamma"] = value
            elif group == "primary" and field == "exposure_ev":
                state["primary"]["exposure_ev"] = value
            else:
                state[group][field] = value
            with self.assertRaises(ProtocolError):
                validate_grade_state(state)
        state = neutral_grade_state()
        state["output"]["black"] = 0.2
        state["output"]["white"] = 0.5
        state["output"]["softclip"] = 0.4  # > span 0.3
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
