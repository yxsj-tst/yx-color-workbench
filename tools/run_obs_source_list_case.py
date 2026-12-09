"""Isolated OBS verification: auto-create Apply LUT filter on a source that has none.

Launches the portable OBS host from ``review/runtime-private`` on a separate
WebSocket port (default 4466, ``--multi``) so an already-running user OBS is
not touched.  Writes before/after screenshots and ``summary.json`` under
``review/runtime-private/obs-source-list/<run>/`` and restores ``global.ini``.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
PRODUCT = REPO / "product"
sys.path.insert(0, str(PRODUCT))
sys.path.insert(0, str(REPO / "tools"))

from obs_launch_env import scrub_and_bind_obs_qt  # noqa: E402
from yx_cwb_ui.obs_push import (  # noqa: E402
    _identify,
    _Session,
    list_filters,
    list_inputs,
    list_lut_targets,
    probe_obs,
    push_lut_to_obs,
)

HOST = REPO / "review" / "runtime-private"
OBS = HOST / "bin" / "64bit" / "obs64.exe"
SOURCE = "YX Source List Probe"
DEFAULT_PORT = 4466


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_websocket_config(global_ini: Path, port: int) -> None:
    text = global_ini.read_text(encoding="utf-8")
    if "[OBSWebSocket]" not in text:
        text += (
            "\n[OBSWebSocket]\nFirstLoad=false\nServerEnabled=false\nServerPort=4455\n"
            "AlertsEnabled=false\nAuthRequired=true\nServerPassword=\n"
        )
    keys = {
        "FirstLoad": "false",
        "ServerEnabled": "true",
        "ServerPort": str(port),
        "AlertsEnabled": "false",
        "AuthRequired": "false",
        "ServerPassword": "",
    }
    lines, out, in_section, seen = text.splitlines(), [], False, set()
    for line in lines:
        if line.strip() == "[OBSWebSocket]":
            in_section = True
            out.append(line)
            continue
        if in_section and line.startswith("["):
            for key, value in keys.items():
                if key not in seen:
                    out.append(f"{key}={value}")
            in_section = False
        if in_section:
            key = line.split("=", 1)[0].strip()
            if key in keys:
                out.append(f"{key}={keys[key]}")
                seen.add(key)
                continue
        out.append(line)
    if in_section:
        for key, value in keys.items():
            if key not in seen:
                out.append(f"{key}={value}")
    global_ini.write_text("\n".join(out) + "\n", encoding="utf-8")


def source_image(width: int = 320, height: int = 180) -> np.ndarray:
    x = np.linspace(0.0, 1.0, width, dtype=np.float64)[None, :]
    y = np.linspace(0.0, 1.0, height, dtype=np.float64)[:, None]
    red = np.broadcast_to(np.clip(0.1 + 0.8 * x, 0.0, 1.0), (height, width))
    green = np.broadcast_to(np.clip(0.1 + 0.8 * y, 0.0, 1.0), (height, width))
    blue = np.clip(0.9 - 0.7 * x * y, 0.0, 1.0)
    image = np.stack([red, green, blue], axis=2)
    return (np.clip(image, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def save_png(array: np.ndarray, path: Path) -> None:
    from PySide6.QtGui import QImage

    height, width, _ = array.shape
    buffer = np.ascontiguousarray(array).tobytes()
    image = QImage(buffer, width, height, 3 * width, QImage.Format.Format_RGB888).copy()
    if not image.save(str(path), "PNG"):
        raise RuntimeError("PNG save failed")


def load_png(path: Path) -> np.ndarray:
    from PySide6.QtGui import QImage

    image = QImage(str(path))
    if image.isNull():
        raise RuntimeError("PNG load failed")
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width(), image.height()
    buffer = image.constBits().tobytes()
    return np.frombuffer(buffer, dtype=np.uint8).reshape(height, width, 3)


def invert_cube(path: Path, size: int = 17) -> None:
    lines = [f"LUT_3D_SIZE {size}"]
    for b in range(size):
        for g in range(size):
            for r in range(size):
                lines.append(
                    f"{1.0 - r / (size - 1):.6f} {1.0 - g / (size - 1):.6f} "
                    f"{1.0 - b / (size - 1):.6f}"
                )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def collection(name: str, image_path: Path) -> dict:
    scene_uuid = str(uuid.uuid4())
    source_uuid = str(uuid.uuid4())
    return {
        "current_program_scene": "Probe Scene",
        "current_scene": "Probe Scene",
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
        "scene_order": [{"name": "Probe Scene"}],
        "sources": [
            {
                "id": "scene",
                "versioned_id": "scene",
                "name": "Probe Scene",
                "uuid": scene_uuid,
                "settings": {
                    "custom_size": True,
                    "cx": 320,
                    "cy": 180,
                    "id_counter": 1,
                    "items": [
                        {
                            "name": SOURCE,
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
                "name": SOURCE,
                "uuid": source_uuid,
                "settings": {"file": str(image_path), "unload": False},
                "filters": [],
            },
        ],
        "transition_duration": 300,
        "transitions": [],
        "virtual-camera": {"type2": 0},
    }


def request(session: _Session, kind: str, data: dict) -> dict:
    return session.request(kind, data).get("responseData", {})


def screenshot(session: _Session, path: Path) -> None:
    response = request(
        session,
        "GetSourceScreenshot",
        {
            "sourceName": SOURCE,
            "imageFormat": "png",
            "imageWidth": 320,
            "imageHeight": 180,
            "compressionQuality": 100,
        },
    )
    encoded = str(response.get("imageData", "")).split(",", 1)[-1]
    path.write_bytes(base64.b64decode(encoded))


def main(port: int = DEFAULT_PORT) -> int:
    import socket

    with socket.socket() as probe_socket:
        probe_socket.settimeout(0.5)
        if probe_socket.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(f"port {port} already in use; refusing to start")
    run_dir = HOST / "obs-source-list" / uuid.uuid4().hex[:8]
    run_dir.mkdir(parents=True, exist_ok=True)
    global_ini = HOST / "config" / "obs-studio" / "global.ini"
    backup = run_dir / "global.ini.backup"
    shutil.copy2(global_ini, backup)
    original_hash = sha256(backup)
    image_path = run_dir / "source.png"
    save_png(source_image(), image_path)
    cube_path = run_dir / "invert.cube"
    invert_cube(cube_path)
    name = "YXSL" + uuid.uuid4().hex[:6]
    scenes = HOST / "config" / "obs-studio" / "basic" / "scenes"
    scenes.mkdir(parents=True, exist_ok=True)
    collection_path = scenes / f"{name}.json"
    collection_path.write_text(
        json.dumps(collection(name, image_path), ensure_ascii=False), encoding="utf-8"
    )
    write_websocket_config(global_ini, port)

    summary: dict = {
        "schema": "yx-cwb.p7-ui-s9.obs-source-list.v1",
        "status": "not_run",
        "run": str(run_dir),
        "code_commit": subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "obs_exe": str(OBS),
        "obs_version": subprocess.run(
            [str(OBS), "--version"], capture_output=True, text=True
        ).stdout.strip(),
        "obs_exe_sha256": sha256(OBS),
        "portable_port": port,
        "source": SOURCE,
        "source_image": str(image_path),
        "cube": str(cube_path),
        "collection": str(collection_path),
    }
    obs = None
    ws = None
    try:
        import websocket

        env = scrub_and_bind_obs_qt(OBS.parent)
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 6
        obs = subprocess.Popen(
            [
                str(OBS),
                "--portable",
                "--multi",
                "--disable-updater",
                "--disable-shutdown-check",
                "--disable-missing-files-check",
                "--profile",
                "P4",
                "--collection",
                name,
            ],
            cwd=str(OBS.parent),
            env=env,
            startupinfo=startup,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        end = time.time() + 90
        while time.time() < end:
            try:
                ws = websocket.create_connection(f"ws://127.0.0.1:{port}", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        if ws is None:
            raise RuntimeError("websocket unreachable")
        _identify(ws, "")
        session = _Session(ws, 10.0)
        deadline = time.time() + 30
        inputs: list[dict] = []
        while time.time() < deadline:
            inputs = list_inputs(session)
            if any(item.get("inputName") == SOURCE for item in inputs):
                break
            time.sleep(0.5)
        summary["inputs"] = [item.get("inputName") for item in inputs]
        if not any(item.get("inputName") == SOURCE for item in inputs):
            raise RuntimeError("probe source not loaded")
        before = run_dir / "before.png"
        after = run_dir / "after.png"
        time.sleep(1.0)
        screenshot(session, before)
        first = push_lut_to_obs(
            cube_path, port=port, source_name=SOURCE, create_filter=True
        )
        summary["first_push"] = first
        filters_after = list_filters(session, SOURCE)
        deadline = time.time() + 10
        while time.time() < deadline and not any(
            entry.get("filterKind") == "clut_filter" for entry in filters_after
        ):
            time.sleep(0.5)
            filters_after = list_filters(session, SOURCE)
        summary["filters_after"] = filters_after
        time.sleep(1.0)
        screenshot(session, after)
        before_array = load_png(before).astype(np.int16)
        after_array = load_png(after).astype(np.int16)
        diff = np.abs(before_array - after_array)
        summary["metrics"] = {
            "max_diff": int(diff.max()),
            "mean_diff": round(float(diff.mean()), 4),
            "changed_pixels": int((diff.max(axis=2) > 2).sum()),
            "total_pixels": int(diff.shape[0] * diff.shape[1]),
        }
        second = push_lut_to_obs(
            cube_path, port=port, source_name=SOURCE, create_filter=True
        )
        summary["second_push"] = second
        targets = list_lut_targets(port=port)
        summary["targets_after"] = targets
        probe = probe_obs(port=port)
        summary["probe_sources"] = probe.get("sources")
        passed = (
            first.get("created") is True
            and second.get("created") is False
            and any(entry.get("filterKind") == "clut_filter" for entry in filters_after)
            and summary["metrics"]["max_diff"] > 20
            and summary["metrics"]["changed_pixels"] > 0
            and any(
                item.get("source") == SOURCE and item.get("filter") == first.get("filter")
                for item in targets
            )
        )
        summary["status"] = "pass" if passed else "fail"
        session.close()
    except Exception as error:  # noqa: BLE001
        summary.update({"status": "not_run", "reason": str(error)})
    finally:
        if obs is not None:
            obs.terminate()
            try:
                obs.wait(timeout=40)
            except Exception:
                obs.kill()
                obs.wait(timeout=10)
        shutil.copy2(backup, global_ini)
        summary["config_restored"] = sha256(global_ini) == original_hash
        try:
            collection_path.unlink()
        except OSError:
            pass
        summary["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        (run_dir / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["status"] == "pass" else 1


def cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    return main(port=args.port)


if __name__ == "__main__":
    raise SystemExit(cli())
