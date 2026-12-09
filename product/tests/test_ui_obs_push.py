"""obs-websocket LUT push: protocol, auth, selection and errors (fake socket)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_ui.obs_push import (  # noqa: E402
    ObsAuthRequired,
    ObsPushError,
    detect_obs_port,
    list_lut_targets,
    obs_auth,
    probe_obs,
    push_lut_to_obs,
)


class FakeWs:
    """Scripted websocket: answers Identify and request types from a table."""

    def __init__(self, hello: dict, responses: dict) -> None:
        self.inbox = [json.dumps(hello)]
        self.responses = responses
        self.sent: list[dict] = []
        self.closed = False

    def send(self, payload: str) -> None:
        message = json.loads(payload)
        self.sent.append(message)
        if message["op"] == 1:
            self.inbox.append(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
        elif message["op"] == 6:
            request = message["d"]
            response = self.responses.get(request["requestType"], {})
            if callable(response):
                response = response(request.get("requestData", {}))
            payload = {
                "requestType": request["requestType"],
                "requestId": request["requestId"],
            }
            if isinstance(response, dict) and response.get("__failed__"):
                payload["requestStatus"] = {
                    "result": False,
                    "code": response.get("code", 600),
                    "comment": response.get("comment", "request failed"),
                }
            else:
                payload["responseData"] = response
                payload["requestStatus"] = {"result": True, "code": 100}
            self.inbox.append(json.dumps({"op": 7, "d": payload}))

    def recv(self) -> str:
        return self.inbox.pop(0)

    def close(self) -> None:
        self.closed = True


def _hello(auth: bool = False) -> dict:
    payload = {"obsWebSocketVersion": "5.3.3", "rpcVersion": 1}
    if auth:
        payload["authentication"] = {"challenge": "challenge", "salt": "salt"}
    return {"op": 0, "d": payload}


def _responses(filters: list[dict], inputs: list[dict] | None = None) -> dict:
    return {
        "GetInputList": {
            "inputs": inputs
            or [{"inputName": "YX LUT Source", "inputKind": "image_source"}]
        },
        "GetSourceFilterList": {"filters": filters},
        "SetSourceFilterSettings": {},
    }


class ObsPushTests(unittest.TestCase):
    def _cube(self, directory: str) -> Path:
        path = Path(directory) / "grade.cube"
        path.write_text("LUT_3D_SIZE 2\n0 0 0\n", encoding="utf-8")
        return path

    def test_sets_image_path_on_clut_filter(self):
        fake = FakeWs(
            _hello(),
            _responses(
                [{"filterName": "YX Grade LUT", "filterKind": "clut_filter"}]
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(cube, connect=lambda *args: fake)
        self.assertEqual(result["source"], "YX LUT Source")
        self.assertEqual(result["filter"], "YX Grade LUT")
        self.assertEqual(result["filter_kind"], "clut_filter")
        updates = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "SetSourceFilterSettings"
        ]
        self.assertEqual(len(updates), 1)
        settings = updates[0]["d"]["requestData"]["filterSettings"]
        self.assertEqual(settings["image_path"], str(cube))
        self.assertEqual(settings["clut_amount"], 1.0)
        self.assertTrue(fake.closed)

    def test_auth_identify_uses_challenge(self):
        fake = FakeWs(
            _hello(auth=True),
            _responses(
                [{"filterName": "LUT", "filterKind": "clut_filter"}]
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            push_lut_to_obs(cube, password="secret", connect=lambda *args: fake)
        identify = [message for message in fake.sent if message["op"] == 1][0]
        self.assertEqual(
            identify["d"]["authentication"],
            obs_auth("secret", "salt", "challenge"),
        )

    def test_auth_requires_password(self):
        fake = FakeWs(_hello(auth=True), _responses([]))
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            with self.assertRaises(ObsPushError):
                push_lut_to_obs(cube, password="", connect=lambda *args: fake)

    def test_missing_filter_is_reported(self):
        fake = FakeWs(_hello(), _responses([]))
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            with self.assertRaises(ObsPushError):
                push_lut_to_obs(cube, connect=lambda *args: fake)
            with self.assertRaises(ObsPushError):
                push_lut_to_obs(
                    cube,
                    source_name="YX LUT Source",
                    create_filter=False,
                    connect=lambda *args: fake,
                )

    def test_push_creates_filter_when_source_has_none(self):
        fake = FakeWs(_hello(), _responses([]))
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(
                cube, source_name="Image", connect=lambda *args: fake
            )
        self.assertTrue(result["created"])
        self.assertEqual(result["filter"], "YX 调色 LUT")
        created = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "CreateSourceFilter"
        ]
        self.assertEqual(len(created), 1)
        data = created[0]["d"]["requestData"]
        self.assertEqual(data["sourceName"], "Image")
        self.assertEqual(data["filterKind"], "clut_filter")
        self.assertEqual(data["filterSettings"]["image_path"], str(cube))
        self.assertEqual(data["filterSettings"]["clut_amount"], 1.0)
        updates = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "SetSourceFilterSettings"
        ]
        self.assertEqual(updates, [])

    def test_push_reuses_existing_filter_after_creation(self):
        fake = FakeWs(
            _hello(),
            _responses([{"filterName": "YX 调色 LUT", "filterKind": "clut_filter"}]),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(
                cube, source_name="Image", connect=lambda *args: fake
            )
        self.assertFalse(result["created"])
        self.assertEqual(result["filter"], "YX 调色 LUT")
        updates = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "SetSourceFilterSettings"
        ]
        self.assertEqual(len(updates), 1)

    def test_push_creates_unique_name_when_taken(self):
        fake = FakeWs(
            _hello(),
            _responses([{"filterName": "YX 调色 LUT", "filterKind": "color_filter"}]),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(
                cube, source_name="Image", connect=lambda *args: fake
            )
        self.assertEqual(result["filter"], "YX 调色 LUT 2")
        created = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "CreateSourceFilter"
        ]
        self.assertEqual(created[0]["d"]["requestData"]["filterName"], "YX 调色 LUT 2")

    def test_failed_create_filter_response_raises(self):
        fake = FakeWs(
            _hello(),
            {
                "GetInputList": {"inputs": [{"inputName": "Image"}]},
                "GetSourceFilterList": {"filters": []},
                "CreateSourceFilter": {
                    "__failed__": True,
                    "code": 600,
                    "comment": "No source was found by the name of `Image`.",
                },
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            with self.assertRaises(ObsPushError):
                push_lut_to_obs(cube, source_name="Image", connect=lambda *args: fake)

    def test_failed_filter_list_response_raises(self):
        fake = FakeWs(
            _hello(),
            {
                "GetInputList": {"inputs": [{"inputName": "Image"}]},
                "GetSourceFilterList": {
                    "__failed__": True,
                    "code": 600,
                    "comment": "Resource not found",
                },
            },
        )
        with self.assertRaises(ObsPushError):
            probe_obs(connect=lambda *args: fake)

    def test_existing_lut_is_reused_when_named_filter_is_gone(self):
        fake = FakeWs(
            _hello(),
            _responses([{"filterName": "Existing LUT", "filterKind": "clut_filter"}]),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(
                cube,
                source_name="Image",
                filter_name="Missing LUT",
                connect=lambda *args: fake,
            )
        self.assertFalse(result["created"])
        self.assertEqual(result["filter"], "Existing LUT")
        created = [
            message
            for message in fake.sent
            if message.get("d", {}).get("requestType") == "CreateSourceFilter"
        ]
        self.assertEqual(created, [])

    def test_probe_lists_all_sources_with_lut_flag(self):
        def filters_for(request):
            if request.get("sourceName") == "Image":
                return {
                    "filters": [
                        {
                            "filterName": "LUT",
                            "filterKind": "clut_filter",
                            "filterEnabled": True,
                        }
                    ]
                }
            return {"filters": [{"filterName": "Color", "filterKind": "color_filter"}]}

        fake = FakeWs(
            _hello(),
            {
                "GetVersion": {
                    "obsVersion": "30.0.0",
                    "obsWebSocketVersion": "5.3.3",
                    "rpcVersion": 1,
                },
                "GetInputList": {
                    "inputs": [
                        {"inputName": "Camera", "inputKind": "dshow_input"},
                        {"inputName": "Image", "inputKind": "image_source"},
                    ]
                },
                "GetSourceFilterList": filters_for,
            },
        )
        result = probe_obs(connect=lambda *args: fake)
        self.assertEqual(
            result["targets"],
            [{"source": "Image", "filter": "LUT", "enabled": True}],
        )
        self.assertEqual(
            result["sources"],
            [
                {
                    "source": "Camera",
                    "kind": "dshow_input",
                    "filter": "",
                    "enabled": False,
                },
                {
                    "source": "Image",
                    "kind": "image_source",
                    "filter": "LUT",
                    "enabled": True,
                },
            ],
        )

    def test_named_filter_wins(self):
        fake = FakeWs(
            _hello(),
            _responses(
                [
                    {"filterName": "Other LUT", "filterKind": "clut_filter"},
                    {"filterName": "Main LUT", "filterKind": "clut_filter"},
                ]
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(
                cube, filter_name="Main LUT", connect=lambda *args: fake
            )
        self.assertEqual(result["filter"], "Main LUT")

    def test_skips_sources_without_lut(self):
        inputs = [
            {"inputName": "Camera", "inputKind": "dshow_input"},
            {"inputName": "Image", "inputKind": "image_source"},
        ]
        responses = {
            "GetInputList": {"inputs": inputs},
            "GetSourceFilterList": {"filters": [{"filterName": "L", "filterKind": "clut_filter"}]},
            "SetSourceFilterSettings": {},
        }
        fake = FakeWs(_hello(), responses)
        with tempfile.TemporaryDirectory() as directory:
            cube = self._cube(directory)
            result = push_lut_to_obs(cube, connect=lambda *args: fake)
        self.assertEqual(result["source"], "Camera")

    def test_list_lut_targets(self):
        def filters_for(request):
            source = request.get("sourceName")
            if source == "Image":
                return {"filters": [{"filterName": "LUT", "filterKind": "clut_filter", "filterEnabled": True}]}
            return {"filters": [{"filterName": "Color", "filterKind": "color_filter"}]}

        fake = FakeWs(
            _hello(),
            {
                "GetInputList": {"inputs": [{"inputName": "Camera"}, {"inputName": "Image"}]},
                "GetSourceFilterList": filters_for,
            },
        )
        targets = list_lut_targets(connect=lambda *args: fake)
        self.assertEqual(targets, [{"source": "Image", "filter": "LUT", "enabled": True}])

    def test_list_targets_without_lut_returns_empty(self):
        fake = FakeWs(_hello(), _responses([]))
        self.assertEqual(list_lut_targets(connect=lambda *args: fake), [])

    def test_probe_returns_versions_and_targets(self):
        responses = _responses(
            [{"filterName": "LUT", "filterKind": "clut_filter", "filterEnabled": True}],
            inputs=[{"inputName": "Image"}],
        )
        responses["GetVersion"] = {
            "obsVersion": "30.0.0",
            "obsWebSocketVersion": "5.3.3",
            "rpcVersion": 1,
        }
        fake = FakeWs(_hello(), responses)
        result = probe_obs(connect=lambda *args: fake)
        self.assertEqual(result["obs_version"], "30.0.0")
        self.assertEqual(result["websocket_version"], "5.3.3")
        self.assertEqual(
            result["targets"], [{"source": "Image", "filter": "LUT", "enabled": True}]
        )

    def test_missing_websocket_reports_guard(self):
        import yx_cwb_ui.obs_push as push

        original = push.websocket
        push.websocket = None
        try:
            with self.assertRaises(ObsPushError):
                push._default_connect("127.0.0.1", 1, 0.1)
        finally:
            push.websocket = original

    def test_detect_port_scans_until_success(self):
        attempts = []

        def fake(host, port, password, timeout):
            attempts.append(port)
            if port == 4456:
                return {"obs_version": "30.0.0", "targets": []}
            raise ObsPushError("refused")

        result = detect_obs_port(ports=[4455, 4456], probe=fake)
        self.assertEqual(result["port"], 4456)
        self.assertFalse(result["requires_password"])
        self.assertEqual(attempts, [4455, 4456])

    def test_detect_port_reports_auth_requirement(self):
        def fake(host, port, password, timeout):
            raise ObsAuthRequired("password required")

        result = detect_obs_port(ports=[4455], probe=fake)
        self.assertEqual(result["port"], 4455)
        self.assertTrue(result["requires_password"])
        self.assertIsNone(result["probe"])

    def test_detect_port_reads_config_file(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "global.ini"
            config.write_text("[OBSWebSocket]\nServerPort=4460\n", encoding="utf-8")

            def fake(host, port, password, timeout):
                if port == 4460:
                    return {"obs_version": "30.0.0", "targets": []}
                raise ObsPushError("refused")

            result = detect_obs_port(config_paths=[config], probe=fake)
        self.assertEqual(result["port"], 4460)

    def test_detect_port_fails_when_nothing_answers(self):
        def fake(host, port, password, timeout):
            raise ObsPushError("refused")

        with self.assertRaises(ObsPushError):
            detect_obs_port(ports=[4455, 4456], probe=fake)

    def test_missing_cube_rejected(self):
        with self.assertRaises(ObsPushError):
            push_lut_to_obs(Path("nope.cube"), connect=lambda *args: None)


if __name__ == "__main__":
    unittest.main()
