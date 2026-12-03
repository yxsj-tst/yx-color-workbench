import copy
import unittest
import uuid
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s1.command_schemas import REQUEST_SCHEMA, RESULT_SCHEMA  # noqa: E402
from yx_cwb_s1.protocol import ProtocolError  # noqa: E402
from yx_cwb_s1 import request_codec as req  # noqa: E402
from yx_cwb_s1 import result_codec as res  # noqa: E402


def binding():
    return {
        "installation_id": str(uuid.uuid4()),
        "obs_context_id": str(uuid.uuid4()),
        "obs_source_uuid": str(uuid.uuid4()),
        "filter_instance_id": str(uuid.uuid4()),
    }


class RequestCodecTests(unittest.TestCase):
    def setUp(self):
        self.b = binding()
        self.submit = {
            "schema": REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": "cmd1",
            "requested_binding": copy.deepcopy(self.b),
            "input_semantics_hash": "a" * 64,
            "compatibility": copy.deepcopy(req.COMPATIBILITY),
            "expected_revision": 1,
            "action": "ping_binding",
            "payload": {},
        }

    def test_roundtrip_ping(self):
        raw = req.encode(self.submit)
        out = req.decode(raw)
        self.assertEqual(out["action"], "ping_binding")
        self.assertEqual(req.semantic_hash(out), req.semantic_hash(self.submit))

    def test_set_grade_state_requires_hash(self):
        msg = copy.deepcopy(self.submit)
        msg["action"] = "set_grade_state"
        msg["payload"] = {"grade_state_sha256": "b" * 64}
        req.validate(msg)
        bad = copy.deepcopy(msg)
        bad["payload"] = {}
        with self.assertRaises(ProtocolError):
            req.validate(bad)

    def test_rejects_scratch_schema(self):
        msg = copy.deepcopy(self.submit)
        msg["schema"] = "yx-color-workbench.scratch-command-request.v0-draft"
        with self.assertRaises(ProtocolError):
            req.validate(msg)

    def test_query(self):
        q = {
            "schema": REQUEST_SCHEMA,
            "operation": "query",
            "request_id": str(uuid.uuid4()),
            "command_id": "cmd1",
            "requested_binding": copy.deepcopy(self.b),
            "expected_request_hash": "c" * 64,
        }
        self.assertEqual(req.decode(req.encode(q))["operation"], "query")


class ResultCodecTests(unittest.TestCase):
    def setUp(self):
        self.b = binding()
        self.base = {
            "schema": RESULT_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": "cmd1",
            "requested_binding": copy.deepcopy(self.b),
            "request_status": "handled",
            "outcome": "accepted",
            "execution_status": "accepted",
            "persistence_status": "pending",
            "persistence_scope": "none",
            "reason": "awaiting_save_confirmation",
            "request_hash": "a" * 64,
            "result": {"revision": 2, "state_hash": "d" * 64},
            "observed": None,
            "write_gate": "blocked",
        }

    def test_roundtrip_accepted_blocked(self):
        raw = res.encode(self.base)
        out = res.decode(raw)
        self.assertEqual(out["write_gate"], "blocked")

    def test_ready_requires_write_admitted(self):
        msg = copy.deepcopy(self.base)
        msg["write_gate"] = "ready"
        msg["reason"] = "write_admitted"
        res.validate(msg)
        msg["reason"] = "awaiting_save_confirmation"
        with self.assertRaises(ProtocolError):
            res.validate(msg)

    def test_consumer_correlation(self):
        raw = res.encode(self.base)
        gate = res.ResultConsumer()
        gate.consume(
            raw,
            request_id=self.base["request_id"],
            command_id="cmd1",
            requested_binding=self.b,
            expected_request_hash="a" * 64,
        )
        self.assertEqual(gate.write_gate, "blocked")
        self.assertEqual(gate.result["revision"], 2)
        with self.assertRaises(ProtocolError):
            gate.consume(
                raw,
                request_id=str(uuid.uuid4()),
                command_id="cmd1",
                requested_binding=self.b,
            )


if __name__ == "__main__":
    unittest.main()
