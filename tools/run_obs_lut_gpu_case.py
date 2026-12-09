"""OBS GPU LUT case: bake our grade, apply it with OBS's built-in 3D LUT filter.

Runs the portable OBS host with a generated scene collection, enables the
obs-websocket server only for the duration of the run, captures the filtered
source, and compares it to the product's NumPy preview path.

Exit codes: 0 pass, 1 visual mismatch, 3 not_run/unavailable.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "product"))
sys.path.insert(0, str(REPO / "tools"))

import numpy as np  # noqa: E402
from obs_launch_env import scrub_and_bind_obs_qt  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state_v16, validate_grade_state  # noqa: E402
from yx_cwb_ui.obs_push import probe_obs, push_lut_to_obs  # noqa: E402
from yx_cwb_ui.grade_lut import bake_grade_lut, write_cube  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array, array_to_qimage, qimage_to_array  # noqa: E402

DEFAULT_HOST = REPO.parent / "yx-color-workbench" / "review" / "runtime-private"
EVIDENCE = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S9-obs-lut-gpu.json"
LUT_SIZE = 65
MAX_DIFF = 3
MEAN_DIFF = 0.5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_source_image(width: int = 320, height: int = 180) -> np.ndarray:
    """A gradient plus saturated ramps so LUT errors are easy to see."""
    x = np.linspace(0.0, 1.0, width, dtype=np.float64)[None, :]
    y = np.linspace(0.0, 1.0, height, dtype=np.float64)[:, None]
    red = np.broadcast_to(np.clip(0.1 + 0.8 * x, 0.0, 1.0), (height, width))
    green = np.broadcast_to(np.clip(0.1 + 0.8 * y, 0.0, 1.0), (height, width))
    blue = np.clip(0.9 - 0.7 * x * y, 0.0, 1.0)
    image = np.stack([red, green, blue], axis=2)
    # Horizontal colour patches in the lower third.
    patches = [
        (0.95, 0.15, 0.12),
        (0.15, 0.85, 0.20),
        (0.12, 0.25, 0.95),
        (0.92, 0.85, 0.12),
        (0.55, 0.55, 0.55),
        (0.05, 0.05, 0.05),
    ]
    patch_width = width // len(patches)
    start = int(height * 0.68)
    for index, colour in enumerate(patches):
        image[start:, index * patch_width : (index + 1) * patch_width] = colour
    return np.clip(image, 0.0, 1.0)


def build_grade_state() -> dict:
    state = neutral_grade_state_v16()
    state["primary"].update({"exposure_ev": 0.35, "contrast": 1.2, "saturation": 0.65})
    state["curve"]["master"] = [
        [0.0, 0.0],
        [0.25, 0.18],
        [0.75, 0.82],
        [1.0, 1.0],
    ]
    state["levels"]["r"] = {"in": 0.02, "gamma": 0.95, "out": 1.0}
    state["hue_curve"] = {"enabled": True, "shifts": [5.0, 0.0, -5.0, 0.0, 5.0]}
    state["hdr_zones"] = {
        "enabled": True,
        "peak_nits": 1000.0,
        "protect": False,
        "exposure": [0.1, 0.05, 0.0, 0.0, -0.05, 0.0],
        "saturation": [1.0] * 6,
    }
    state["graph"] = {
        "enabled": True,
        "nodes": [
            {"id": 1, "type": 0, "name": "输入", "enabled": True, "mix": 1.0, "grade": {}},
            {"id": 3, "type": 1, "name": "实机节点", "enabled": True, "mix": 1.0, "grade": {"exposure_ev": 0.1}},
            {"id": 2, "type": 5, "name": "输出", "enabled": True, "mix": 1.0, "grade": {}},
        ],
        "edges": [
            {"from": 1, "to": 3, "fromPort": 0, "toPort": 0},
            {"from": 3, "to": 2, "fromPort": 0, "toPort": 0},
        ],
    }
    return validate_grade_state(state)


def build_scene_collection(
    *,
    name: str,
    image_path: Path,
    lut_path: Path,
    source_name: str = "YX LUT Source",
    width: int = 320,
    height: int = 180,
) -> dict:
    scene_uuid = str(uuid.uuid4())
    source_uuid = str(uuid.uuid4())
    return {
        "current_program_scene": "YX LUT Scene",
        "current_scene": "YX LUT Scene",
        "current_transition": "Fade",
        "groups": [],
        "modules": {},
        "name": name,
        "preview_locked": False,
        "quick_transitions": [],
        "saved_projectors": [],
        "scaling_enabled": False,
        "scaling_level": 0,
        "scaling_off_x": 0.0,
        "scaling_off_y": 0.0,
        "scene_order": [{"name": "YX LUT Scene"}],
        "sources": [
            {
                "id": "scene",
                "versioned_id": "scene",
                "name": "YX LUT Scene",
                "uuid": scene_uuid,
                "settings": {
                    "custom_size": True,
                    "cx": width,
                    "cy": height,
                    "id_counter": 1,
                    "items": [
                        {
                            "name": source_name,
                            "source_uuid": source_uuid,
                            "id": 1,
                            "visible": True,
                            "pos": {"x": 0.0, "y": 0.0},
                            "scale": {"x": 1.0, "y": 1.0},
                            "rot": 0.0,
                            "align": 5,
                            "bounds_type": 0,
                            "bounds_align": 0,
                            "bounds": {"x": 0.0, "y": 0.0},
                        }
                    ],
                },
                "filters": [],
            },
            {
                "id": "image_source",
                "versioned_id": "image_source",
                "name": source_name,
                "uuid": source_uuid,
                "settings": {"file": str(image_path), "unload": False},
                "filters": [
                    {
                        "enabled": True,
                        "id": "clut_filter",
                        "name": "YX Grade LUT",
                        "settings": {
                            "image_path": str(lut_path),
                            "clut_amount": 1.0,
                        },
                        "version": 1,
                    }
                ],
            },
        ],
        "transition_duration": 300,
        "transitions": [],
        "virtual-camera": {"type2": 0},
    }


def compare_images(actual: np.ndarray, expected: np.ndarray) -> dict:
    actual_u8 = np.clip(np.round(actual * 255.0), 0, 255)
    expected_u8 = np.clip(np.round(expected * 255.0), 0, 255)
    if actual_u8.shape != expected_u8.shape:
        raise ValueError(f"shape mismatch {actual_u8.shape} != {expected_u8.shape}")
    difference = np.abs(actual_u8 - expected_u8)
    return {
        "max_diff": float(difference.max()),
        "mean_diff": float(difference.mean()),
        "pixels_over_2": int((difference > 2).sum()),
        "shape": list(actual_u8.shape),
    }


def configure_websocket(host: Path, *, enabled: bool) -> None:
    global_ini = host / "config" / "obs-studio" / "global.ini"
    if not global_ini.is_file():
        raise FileNotFoundError(global_ini)
    text = global_ini.read_text(encoding="utf-8")
    if "[OBSWebSocket]" not in text:
        text += "\n[OBSWebSocket]\nFirstLoad=false\nServerEnabled=false\nServerPort=4455\nAlertsEnabled=false\nAuthRequired=true\nServerPassword=\n"
    if enabled:
        text = text.replace("ServerEnabled=false", "ServerEnabled=true")
        text = text.replace("AuthRequired=true", "AuthRequired=false")
        text = text.replace("ServerPassword=changeme", "ServerPassword=")
        lines = text.splitlines()
        in_section = False
        for index, line in enumerate(lines):
            if line.strip() == "[OBSWebSocket]":
                in_section = True
                continue
            if in_section and line.startswith("["):
                in_section = False
            if in_section and line.startswith("ServerPassword="):
                lines[index] = "ServerPassword="
        text = "\n".join(lines) + "\n"
    else:
        text = text.replace("ServerEnabled=true", "ServerEnabled=false")
    global_ini.write_text(text, encoding="utf-8")


def ws_identify(ws) -> None:
    ws.send(json.dumps({"op": 1, "d": {"rpcVersion": 1}}))
    message = json.loads(ws.recv())
    if message.get("op") != 2:
        raise RuntimeError(f"websocket identify failed: {message}")


def ws_request(ws, request_type: str, request_id: str, data: dict | None = None, timeout: float = 30.0) -> dict:
    payload = {
        "op": 6,
        "d": {"requestType": request_type, "requestId": request_id},
    }
    if data:
        payload["d"]["requestData"] = data
    ws.send(json.dumps(payload))
    end = time.time() + timeout
    while time.time() < end:
        message = json.loads(ws.recv())
        if message.get("op") == 7 and message.get("d", {}).get("requestId") == request_id:
            return message["d"]
        if message.get("op") == 9:
            raise RuntimeError(f"websocket error: {message}")
    raise TimeoutError(f"no response for {request_type}")


def run_case(
    host: Path, *, keep: bool = False, ui_push: bool = False, evidence: Path | None = None
) -> dict:
    obs_exe = host / "bin" / "64bit" / "obs64.exe"
    if not obs_exe.is_file():
        return {"status": "not_run", "reason": "obs_exe_missing", "obs_exe": str(obs_exe)}
    running = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe"], capture_output=True, text=True)
    if "obs64.exe" in running.stdout.lower():
        return {"status": "not_run", "reason": "obs64_already_running"}

    case_dir = REPO / "review" / "runtime-private" / "obs-lut-gpu" / uuid.uuid4().hex[:10]
    case_dir.mkdir(parents=True, exist_ok=True)
    source_array = build_source_image()
    image_path = case_dir / "source.png"
    array_to_qimage(source_array).save(str(image_path), "PNG")
    state = build_grade_state()
    cube_path = case_dir / "grade.cube"
    write_cube(bake_grade_lut(state, LUT_SIZE), cube_path, title="YX OBS LUT case")
    expected = apply_grade_array(source_array, state)

    collection_name = "YXGPU" + uuid.uuid4().hex[:6]
    collection = build_scene_collection(
        name=collection_name, image_path=image_path, lut_path=cube_path
    )
    collection["sources"][1]["filters"][0]["settings"]["image_path"] = ""
    scenes = host / "config" / "obs-studio" / "basic" / "scenes"
    scenes.mkdir(parents=True, exist_ok=True)
    collection_path = scenes / f"{collection_name}.json"
    collection_path.write_text(json.dumps(collection), encoding="utf-8")

    global_ini = host / "config" / "obs-studio" / "global.ini"
    backup = case_dir / "global.ini.backup"
    shutil.copy2(global_ini, backup)
    env = scrub_and_bind_obs_qt(obs_exe.parent)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 6
    obs = None
    summary: dict = {
        "schema": "yx-cwb.p7-ui-s9.obs-lut-gpu.v1",
        "status": "not_run",
        "obs_exe": str(obs_exe),
        "obs_version": subprocess.run([str(obs_exe), "--version"], capture_output=True, text=True).stdout.strip(),
        "obs_exe_sha256": sha256(obs_exe),
        "lut_size": LUT_SIZE,
        "lut_sha256": sha256(cube_path),
        "collection_sha256": sha256(collection_path),
        "work_dir": str(case_dir),
        "thresholds": {"max_diff": MAX_DIFF, "mean_diff": MEAN_DIFF},
        "code_commit": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
        ).stdout.strip(),
        "hdr_centers": [-6.0, -4.5, -3.0, -1.5, -0.5, 0.5],
        "state_schema": state["schema"],
        "graph_enabled": bool(state.get("graph", {}).get("enabled")),
    }
    try:
        configure_websocket(host, enabled=True)
        obs = subprocess.Popen(
            [
                str(obs_exe),
                "--portable",
                "--multi",
                "--disable-updater",
                "--disable-shutdown-check",
                "--disable-missing-files-check",
                "--profile",
                "P4",
                "--collection",
                collection_name,
            ],
            cwd=str(obs_exe.parent),
            env=env,
            startupinfo=startup,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        import websocket

        ws = None
        end = time.time() + 60
        while time.time() < end:
            try:
                ws = websocket.create_connection("ws://127.0.0.1:4455", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        if ws is None:
            summary.update({"status": "not_run", "reason": "websocket_unreachable"})
            return summary
        try:
            ws.recv()  # hello
            ws_identify(ws)
            try:
                deadline = time.time() + 15
                probe = {"obs_version": "", "websocket_version": "", "targets": []}
                while time.time() < deadline:
                    probe = probe_obs(host="127.0.0.1", port=4455)
                    if probe["targets"]:
                        break
                    time.sleep(0.5)
                summary["probe"] = {
                    "obs_version": probe["obs_version"],
                    "websocket_version": probe["websocket_version"],
                }
                summary["targets"] = probe["targets"]
                if ui_push:
                    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
                    from yx_cwb_s2.grade_state import validate_grade_state
                    from yx_cwb_ui.app import create_app
                    from yx_cwb_ui.grade_preview import GradeImagePreview

                    _app = create_app(["obs-lut-ui-push"])
                    preview = GradeImagePreview()
                    preview.load_image(image_path)
                    preview.set_grade_state(validate_grade_state(state))
                    pushed = preview.push_to_obs(
                        host="127.0.0.1",
                        port=4455,
                        source="YX LUT Source",
                        filter="YX Grade LUT",
                    )
                else:
                    pushed = push_lut_to_obs(
                        cube_path,
                        source_name="YX LUT Source",
                        filter_name="YX Grade LUT",
                    )
                summary["push"] = pushed
                summary["push_mode"] = "ui" if ui_push else "client"
            except Exception as error:
                summary.update({"status": "fail", "reason": f"push_failed: {error}"})
                return summary
            time.sleep(0.6)
            version = ws_request(ws, "GetVersion", "1")
            response = ws_request(
                ws,
                "GetSourceScreenshot",
                "2",
                {
                    "sourceName": "YX LUT Source",
                    "imageFormat": "png",
                    "imageWidth": 320,
                    "imageHeight": 180,
                    "compressionQuality": 100,
                },
            )
            encoded = response["responseData"]["imageData"].split(",", 1)[1]
            screenshot = case_dir / "obs-screenshot.png"
            screenshot.write_bytes(base64.b64decode(encoded))
            image = qimage_to_array(
                __import__("PySide6.QtGui", fromlist=["QImage"]).QImage(str(screenshot))
            )
            if image.shape[:2] != expected.shape[:2]:
                image = image[: expected.shape[0], : expected.shape[1]]
            metrics = compare_images(image, expected)
            passed = metrics["max_diff"] <= MAX_DIFF and metrics["mean_diff"] <= MEAN_DIFF
            summary.update(
                {
                    "status": "pass" if passed else "fail",
                    "obs_version_string": version.get("responseData", {}).get("obsVersion"),
                    "websocket_version": version.get("responseData", {}).get("obsWebSocketVersion"),
                    "metrics": metrics,
                    "screenshot": str(screenshot),
                    "expected": str(case_dir / "expected.png"),
                    "source": str(image_path),
                    "collection": str(collection_path),
                }
            )
            array_to_qimage(expected).save(str(case_dir / "expected.png"), "PNG")
        finally:
            ws.close()
    finally:
        if obs is not None:
            obs.terminate()
            try:
                obs.wait(timeout=25)
            except Exception:
                obs.kill()
        shutil.copy2(backup, global_ini)
        if not keep:
            pass
        target = evidence or EVIDENCE
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=Path, default=DEFAULT_HOST)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--ui-push", action="store_true")
    parser.add_argument("--evidence", type=Path, default=None)
    args = parser.parse_args()
    summary = run_case(args.host, keep=args.keep, ui_push=args.ui_push, evidence=args.evidence)
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "pass" else (3 if summary["status"] == "not_run" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
