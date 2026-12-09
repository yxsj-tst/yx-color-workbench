"""RuntimeWritePath pipe reply mapping (no OBS)."""

from __future__ import annotations

import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "tools"))

from yx_cwb_s1 import request_codec  # noqa: E402
from yx_cwb_ui.runtime_path import RuntimeWritePath, _pipe_reply_to_result  # noqa: E402


class RuntimeWritePathTests(unittest.TestCase):
    def test_pipe_reply_executed_maps_to_product_acceptance(self):
        binding = {
            "installation_id": str(uuid.uuid4()),
            "obs_context_id": str(uuid.uuid4()),
            "obs_source_uuid": str(uuid.uuid4()),
            "filter_instance_id": str(uuid.uuid4()),
        }
        grade_hash = "a" * 64
        message = {
            "schema": request_codec.REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": "ui_test",
            "requested_binding": binding,
            "input_semantics_hash": "b" * 64,
            "compatibility": dict(request_codec.COMPATIBILITY),
            "expected_revision": 0,
            "action": "set_grade_state",
            "payload": {"grade_state_sha256": grade_hash},
        }
        fingerprint = request_codec.semantic_hash(message)
        reply = {
            "reason": "executed",
            "capture_ok": True,
            "request_hash": fingerprint,
            "receipt": {
                "request_hash": fingerprint,
                "result_revision": 1,
                "result_state_hash": grade_hash,
            },
        }
        out = _pipe_reply_to_result(message=message, reply=reply)
        self.assertEqual(out["outcome"], "accepted")
        self.assertEqual(out["reason"], "awaiting_save_confirmation")
        self.assertEqual(out["result"]["state_hash"], grade_hash)

    @unittest.skipUnless(sys.platform == "win32", "Windows named-pipe runtime")
    def test_connect_write_session_requires_second_permit(self):
        binding = {
            "installation_id": str(uuid.uuid4()),
            "obs_context_id": str(uuid.uuid4()),
            "obs_source_uuid": str(uuid.uuid4()),
            "filter_instance_id": str(uuid.uuid4()),
        }
        path = RuntimeWritePath(
            pipe_name=r"\\.\pipe\test",
            binding=binding,
            expected_server={"pid": 1, "creation_time": 1, "terminal_session": 0, "integrity_rid": 8192},
            input_semantics_hash="c" * 64,
        )

        class FakeClient:
            def __init__(self, _pipe, _server):
                self.hello = {"write_permit": False, "binding_generation": 0}

            def close(self):
                return None

        with mock.patch("c02_native_command_client.Client", FakeClient):
            with self.assertRaises(RuntimeError):
                path.connect_write_session()

        class PermittedClient:
            instances = 0

            def __init__(self, _pipe, _server):
                PermittedClient.instances += 1
                self.hello = {
                    "write_permit": PermittedClient.instances >= 2,
                    "binding_generation": 0,
                }

            def close(self):
                return None

        PermittedClient.instances = 0
        with mock.patch("c02_native_command_client.Client", PermittedClient):
            path.connect_write_session()
        self.assertTrue(path.connected)


if __name__ == "__main__":
    unittest.main()
