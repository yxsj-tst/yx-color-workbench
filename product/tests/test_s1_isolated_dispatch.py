"""Product isolated dispatch tests. Never starts OBS."""

from __future__ import annotations

import copy
import sys
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s1.command_schemas import REQUEST_SCHEMA  # noqa: E402
from yx_cwb_s1.isolated_dispatch import IsolatedCommandServer  # noqa: E402
from yx_cwb_s1.protocol import ProtocolError  # noqa: E402
from yx_cwb_s1 import request_codec as request  # noqa: E402
from yx_cwb_s1 import result_codec as result  # noqa: E402
from yx_cwb_s1.write_gate import WriteGateInput  # noqa: E402


def binding():
    return {
        "installation_id": str(uuid.uuid4()),
        "obs_context_id": str(uuid.uuid4()),
        "obs_source_uuid": str(uuid.uuid4()),
        "filter_instance_id": str(uuid.uuid4()),
    }


def ready_gate():
    return WriteGateInput(
        connected=True,
        target_confirmed=True,
        signal_confirmed=True,
        grading_stage_active=True,
    )


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.binding = binding()
        self.server = IsolatedCommandServer(
            binding=self.binding,
            input_semantics_hash="a" * 64,
            grade_state_sha256="c" * 64,
            revision=2,
            write_gate=ready_gate(),
        )
        self.message = {
            "schema": REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": "edit1",
            "requested_binding": copy.deepcopy(self.binding),
            "input_semantics_hash": "a" * 64,
            "compatibility": copy.deepcopy(request.COMPATIBILITY),
            "expected_revision": 2,
            "action": "set_grade_state",
            "payload": {"grade_state_sha256": "d" * 64},
        }

    def send(self, message=None, **authority):
        message = message or self.message
        return result.decode(
            self.server.dispatch(
                request.encode(message),
                **(dict(session_can_read=True, session_can_write=True) | authority),
            )
        )

    def query(self, digest=None, command="edit1"):
        return {
            "schema": REQUEST_SCHEMA,
            "operation": "query",
            "request_id": str(uuid.uuid4()),
            "command_id": command,
            "requested_binding": copy.deepcopy(self.binding),
            "expected_request_hash": digest or request.semantic_hash(self.message),
        }

    def ping(self):
        return {
            "schema": REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": "ping1",
            "requested_binding": copy.deepcopy(self.binding),
            "input_semantics_hash": "a" * 64,
            "compatibility": copy.deepcopy(request.COMPATIBILITY),
            "expected_revision": self.server.inspect()["revision"],
            "action": "ping_binding",
            "payload": {},
        }

    def test_set_grade_state_accepted_and_client_correlation(self):
        response = self.send()
        gate = result.ResultConsumer()
        gate.consume(
            result.encode(response),
            request_id=self.message["request_id"],
            command_id="edit1",
            requested_binding=self.binding,
            expected_request_hash=request.semantic_hash(self.message),
        )
        self.assertEqual(
            (response["outcome"], response["persistence_status"], gate.write_gate),
            ("accepted", "pending", "blocked"),
        )
        self.assertEqual(self.server.inspect()["grade_state_sha256"], "d" * 64)
        self.assertEqual(self.server.inspect()["revision"], 3)

    def test_ping_reports_ready_write_gate(self):
        response = self.send(self.ping())
        self.assertEqual(response["write_gate"], "ready")
        self.assertEqual(response["reason"], "write_admitted")
        self.assertEqual(self.server.inspect()["mutation_count"], 0)

    def test_ping_reports_blocked_when_disconnected(self):
        self.server.set_write_gate(
            WriteGateInput(False, True, True, True)
        )
        response = self.send(self.ping())
        self.assertEqual(response["write_gate"], "blocked")
        self.assertEqual(response["reason"], "disconnected")
        self.assertEqual(response["outcome"], "accepted")

    def test_mutation_blocked_by_write_gate(self):
        self.server.set_write_gate(
            WriteGateInput(True, True, True, False)
        )
        before = self.server.inspect()
        response = self.send()
        self.assertEqual(response["outcome"], "rejected")
        self.assertEqual(response["reason"], "not_grading_stage")
        self.assertEqual(self.server.inspect(), before)

    def test_mutation_blocked_when_target_unconfirmed(self):
        self.server.set_write_gate(
            WriteGateInput(True, False, True, True)
        )
        before = self.server.inspect()
        response = self.send()
        self.assertEqual(response["outcome"], "rejected")
        self.assertEqual(response["reason"], "target_unconfirmed")
        self.assertEqual(self.server.inspect(), before)
        ping = self.send(self.ping())
        self.assertEqual(ping["write_gate"], "blocked")
        self.assertEqual(ping["reason"], "target_unconfirmed")

    def test_default_write_gate_is_fail_closed(self):
        server = IsolatedCommandServer(
            binding=self.binding,
            input_semantics_hash="a" * 64,
            grade_state_sha256="c" * 64,
            revision=2,
        )
        response = result.decode(
            server.dispatch(
                request.encode(self.message),
                session_can_read=True,
                session_can_write=True,
            )
        )
        self.assertEqual(response["outcome"], "rejected")
        self.assertEqual(response["reason"], "disconnected")
        self.assertEqual(server.inspect()["mutation_count"], 0)

    def test_repeated_semantics_never_reapply(self):
        original = self.send()
        retry = copy.deepcopy(self.message)
        retry["request_id"] = str(uuid.uuid4())
        repeated = self.send(retry)
        self.assertEqual(original["result"], repeated["result"])
        self.assertEqual(self.server.inspect()["mutation_count"], 1)

    def test_retry_returns_receipt_after_gate_closes(self):
        original = self.send()
        self.server.set_write_gate(
            WriteGateInput(False, True, True, True)
        )
        retry = copy.deepcopy(self.message)
        retry["request_id"] = str(uuid.uuid4())
        repeated = self.send(retry)
        self.assertEqual(repeated["outcome"], "accepted")
        self.assertEqual(repeated["result"], original["result"])
        self.assertEqual(repeated["request_hash"], original["request_hash"])
        self.assertEqual(self.server.inspect()["mutation_count"], 1)

    def test_conflict_preserves_original_receipt(self):
        accepted = self.send()
        changed = copy.deepcopy(self.message)
        changed["payload"]["grade_state_sha256"] = "e" * 64
        before = self.server.inspect()
        self.assertEqual(self.send(changed)["outcome"], "rejected")
        self.assertEqual(self.server.inspect(), before)
        self.assertEqual(self.send(self.query())["result"], accepted["result"])

    def test_query_privacy_and_no_mutation(self):
        self.send()
        before = self.server.inspect()
        for query in (self.query(), self.query("b" * 64), self.query(command="absent")):
            response = self.send(query, session_can_write=False)
            if query["expected_request_hash"] == "b" * 64:
                self.assertEqual(response["request_status"], "rejected")
                for field in ("observed", "result", "request_hash"):
                    self.assertIsNone(response[field])
            if query["command_id"] == "absent":
                self.assertEqual(response["outcome"], "unknown")
                self.assertIsNone(response["result"])
            self.assertEqual(self.server.inspect(), before)

    def test_identity_and_authority_rejected(self):
        for field in self.binding:
            message = copy.deepcopy(self.message)
            message["requested_binding"][field] = str(uuid.uuid4())
            response = self.send(message)
            self.assertEqual(response["request_status"], "rejected")
            self.assertIsNone(response["observed"])
        for authority in (dict(session_can_read=False), dict(session_can_write=False)):
            self.assertEqual(self.send(**authority)["outcome"], "rejected")
        raw = self.server.dispatch(request.encode(self.message))
        self.assertEqual(result.decode(raw)["outcome"], "rejected")
        self.assertEqual(self.server.inspect()["mutation_count"], 0)

    def test_request_json_cannot_inject_authority(self):
        for key in ("session_can_write", "session_can_read", "can_write"):
            message = copy.deepcopy(self.message)
            message[key] = True
            with self.assertRaises(ProtocolError):
                request.encode(message)
            payload = copy.deepcopy(self.message)
            payload["payload"] = dict(self.message["payload"], **{key: True})
            with self.assertRaises(ProtocolError):
                request.encode(payload)
        self.assertEqual(self.server.inspect()["mutation_count"], 0)

    def test_admission_checks_input_and_base(self):
        before = self.server.inspect()
        for field, value in (("input_semantics_hash", "b" * 64), ("expected_revision", 1)):
            message = copy.deepcopy(self.message)
            message[field] = value
            self.assertEqual(self.send(message)["outcome"], "rejected")
            self.assertEqual(self.server.inspect(), before)
        # Compatibility mismatch is rejected by the product request codec itself.
        bad = copy.deepcopy(self.message)
        bad["compatibility"] = {"parameter_schema": "future", "algorithm": "sdr-mvp-v0"}
        with self.assertRaises(ProtocolError):
            request.encode(bad)
        self.assertEqual(self.server.inspect(), before)

    def test_restore_rejected_without_resource_adapter(self):
        message = copy.deepcopy(self.message)
        message["action"] = "restore_grade_state"
        message["payload"] = {
            "target_resource_id": str(uuid.uuid4()),
            "target_sha256": "f" * 64,
            "protection_resource_id": str(uuid.uuid4()),
            "protection_sha256": "1" * 64,
        }
        before = self.server.inspect()
        self.assertEqual(self.send(message)["outcome"], "rejected")
        self.assertEqual(self.server.inspect(), before)

    def test_create_checkpoint_keeps_grade_hash(self):
        message = copy.deepcopy(self.message)
        message["action"] = "create_checkpoint"
        message["payload"] = {}
        response = self.send(message)
        self.assertEqual(response["outcome"], "accepted")
        self.assertEqual(self.server.inspect()["grade_state_sha256"], "c" * 64)
        self.assertEqual(self.server.inspect()["revision"], 3)

    def test_malformed_json_fail_closed(self):
        raw = request.encode(self.message)
        bodies = [
            raw[:-1],
            raw + raw,
            b"\xff",
            " " * 65537,
            "null",
        ]
        for body in bodies:
            with self.assertRaises(ProtocolError):
                self.server.dispatch(body, session_can_read=True, session_can_write=True)
        self.assertEqual(self.server.inspect()["mutation_count"], 0)

    def test_same_base_concurrent_only_one_mutation(self):
        messages = []
        for i in range(12):
            message = copy.deepcopy(self.message)
            message.update(command_id=f"edit{i}", request_id=str(uuid.uuid4()))
            messages.append(message)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(self.send, messages))
        self.assertEqual(sum(r["outcome"] == "accepted" for r in responses), 1)
        self.assertEqual(self.server.inspect()["mutation_count"], 1)

    def test_concurrent_duplicates_one_mutation(self):
        messages = []
        for _ in range(12):
            message = copy.deepcopy(self.message)
            message["request_id"] = str(uuid.uuid4())
            messages.append(message)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(self.send, messages))
        self.assertTrue(all(r["outcome"] == "accepted" for r in responses))
        self.assertTrue(all(r["result"] == responses[0]["result"] for r in responses))
        self.assertEqual(self.server.inspect()["mutation_count"], 1)

    def test_revision_overflow_rejected(self):
        self.server = IsolatedCommandServer(
            binding=self.binding,
            input_semantics_hash="a" * 64,
            grade_state_sha256="c" * 64,
            revision=2**63 - 1,
            write_gate=ready_gate(),
        )
        self.message["expected_revision"] = 2**63 - 1
        self.assertEqual(self.send()["outcome"], "rejected")
        self.assertEqual(self.server.inspect()["mutation_count"], 0)

    def test_recreated_server_does_not_infer_receipt(self):
        self.send()
        previous = self.server.inspect()
        self.server = IsolatedCommandServer(
            binding=self.binding,
            input_semantics_hash="a" * 64,
            grade_state_sha256=previous["grade_state_sha256"],
            revision=previous["revision"],
            write_gate=ready_gate(),
        )
        self.assertEqual(self.send(self.query())["outcome"], "unknown")
        self.assertEqual(self.send()["outcome"], "rejected")


if __name__ == "__main__":
    unittest.main(verbosity=2)
