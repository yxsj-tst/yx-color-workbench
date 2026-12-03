import unittest
import uuid
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s1.binding import BindingError, validate_binding  # noqa: E402
from yx_cwb_s1.write_gate import WriteGateInput, evaluate_write_gate  # noqa: E402
from yx_cwb_s1.command_schemas import REQUEST_SCHEMA, RESULT_SCHEMA  # noqa: E402


def _binding():
    return {
        "installation_id": str(uuid.uuid4()),
        "obs_context_id": str(uuid.uuid4()),
        "obs_source_uuid": str(uuid.uuid4()),
        "filter_instance_id": str(uuid.uuid4()),
    }


class BindingTests(unittest.TestCase):
    def test_valid_binding(self):
        raw = _binding()
        out = validate_binding(raw)
        self.assertEqual(out, raw)

    def test_rejects_non_canonical(self):
        raw = _binding()
        raw["obs_source_uuid"] = raw["obs_source_uuid"].upper()
        with self.assertRaises(BindingError):
            validate_binding(raw)

    def test_rejects_extra_field(self):
        raw = _binding()
        raw["extra"] = str(uuid.uuid4())
        with self.assertRaises(BindingError):
            validate_binding(raw)


class WriteGateTests(unittest.TestCase):
    def test_allows_when_ready(self):
        d = evaluate_write_gate(
            WriteGateInput(
                connected=True,
                target_confirmed=True,
                signal_confirmed=True,
                grading_stage_active=True,
            )
        )
        self.assertTrue(d.allowed)
        self.assertEqual(d.reason, "ok")

    def test_blocks_disconnected(self):
        d = evaluate_write_gate(
            WriteGateInput(False, True, True, True)
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "disconnected")

    def test_blocks_unconfirmed_target(self):
        d = evaluate_write_gate(
            WriteGateInput(True, False, True, True)
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "target_unconfirmed")

    def test_blocks_unconfirmed_signal(self):
        d = evaluate_write_gate(
            WriteGateInput(True, True, False, True)
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "signal_unconfirmed")

    def test_blocks_non_grading_stage(self):
        d = evaluate_write_gate(
            WriteGateInput(True, True, True, False)
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "not_grading_stage")

    def test_blocks_ambiguous_target(self):
        d = evaluate_write_gate(
            WriteGateInput(True, True, True, True, ambiguous_target=True)
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "ambiguous_target")

    def test_rejects_non_bool_fields(self):
        with self.assertRaises(TypeError):
            WriteGateInput("no", "no", "no", "no")


class SchemaNameTests(unittest.TestCase):
    def test_product_schema_names(self):
        self.assertTrue(REQUEST_SCHEMA.startswith("yx-color-workbench.command-request."))
        self.assertTrue(RESULT_SCHEMA.startswith("yx-color-workbench.command-result."))
        self.assertNotIn("scratch", REQUEST_SCHEMA)


if __name__ == "__main__":
    unittest.main()
