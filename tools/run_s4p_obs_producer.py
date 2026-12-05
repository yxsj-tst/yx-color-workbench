"""Isolated portable OBS launch for S4P shared-texture producer module.

Honest outcomes: module_ready + optional crossproc consume against live OBS mapping.
Does not claim shared_texture_wired or isolation_pass for the product gate.
"""

from __future__ import annotations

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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from obs_launch_env import scrub_and_bind_obs_qt  # noqa: E402
PRIVATE = REPO / "review" / "runtime-private"
PLUGIN = PRIVATE / "s4p-obs-shared-producer.dll"
CONSUMER = PRIVATE / "s4p-crossproc-dxgi-consumer.exe"
SUMMARY = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S7-obs-producer-summary.json"
VERSIONS = {"30": PRIVATE, "33": PRIVATE / "obs-33.0.3"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_collection(host: Path, name: str) -> Path:
    scene_uuid, color_uuid = str(uuid.uuid4()), str(uuid.uuid4())
    data = {
        "current_program_scene": "S4P Scene",
        "current_scene": "S4P Scene",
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
        "scene_order": [{"name": "S4P Scene"}],
        "sources": [
            {
                "id": "scene",
                "versioned_id": "scene",
                "name": "S4P Scene",
                "uuid": scene_uuid,
                "settings": {
                    "custom_size": True,
                    "cx": 320,
                    "cy": 180,
                    "id_counter": 1,
                    "items": [
                        {
                            "name": "S4P Color",
                            "source_uuid": color_uuid,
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
                "id": "color_source",
                "versioned_id": "color_source",
                "name": "S4P Color",
                "uuid": color_uuid,
                "settings": {"color": 4278255360, "width": 320, "height": 180},
                "filters": [],
            },
        ],
        "transition_duration": 300,
        "transitions": [],
        "virtual-camera": {"type2": 0},
    }
    path = host / "config/obs-studio/basic/scenes" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def deploy(version: str) -> Path:
    host = VERSIONS[version]
    if version == "30":
        dst = host / "obs-plugins/64bit/s4p-obs-shared-producer.dll"
    else:
        dst = host / "plugins/s4p-obs-shared-producer/s4p-obs-shared-producer.dll"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or sha(dst) != sha(PLUGIN):
        shutil.copy2(PLUGIN, dst)
    return dst


def wait_for(path: Path, needle: str, timeout: float = 45.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if path.exists() and needle in path.read_text(encoding="utf-8", errors="replace"):
            return True
        time.sleep(0.1)
    return False


def wait_frames(path: Path, count: int, timeout: float = 20.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            got = sum(
                1
                for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                if line.startswith("frame ")
            )
            if got >= count:
                return True
        time.sleep(0.1)
    return False


def obs_running() -> bool:
    out = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq obs64.exe"],
        capture_output=True,
        text=True,
    ).stdout
    return "obs64.exe" in out.lower()


def main() -> int:
    version = "30"
    if len(sys.argv) > 1:
        version = sys.argv[1]
    if version not in VERSIONS:
        print("usage: run_s4p_obs_producer.py [30|33]", file=sys.stderr)
        return 2
    if not PLUGIN.is_file():
        print("missing plugin dll; build first", file=sys.stderr)
        return 2
    if obs_running():
        summary = {
            "schema": "yx-cwb.p7-ui-s7.obs-producer.summary.v1",
            "status": "not_run",
            "reason": "obs64_already_running",
            "obs_producer": False,
            "shared_texture_wired": False,
            "qt_scrub": True,
        }
        SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 3

    host = VERSIONS[version]
    exe = host / "bin/64bit/obs64.exe"
    if not exe.is_file():
        summary = {
            "schema": "yx-cwb.p7-ui-s7.obs-producer.summary.v1",
            "status": "not_run",
            "reason": "obs_exe_missing",
            "path": str(exe),
            "obs_producer": False,
            "shared_texture_wired": False,
            "qt_scrub": True,
        }
        SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 3

    deployed = deploy(version)
    case_dir = PRIVATE / "s4p-obs-runs" / f"{version}-{uuid.uuid4().hex[:8]}"
    case_dir.mkdir(parents=True, exist_ok=True)
    feed = case_dir / "feed.txt"
    feed.write_text("", encoding="utf-8")
    collection_name = f"S4P{version}{uuid.uuid4().hex[:6]}"
    collection = write_collection(host, collection_name)
    before = sha(collection)

    env = scrub_and_bind_obs_qt(exe.parent)
    env.update(
        YX_S4P_ISOLATED="1",
        YX_S4P_FEED=str(feed),
        YX_S4P_OUT=str(case_dir),
    )

    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 6
    obs = subprocess.Popen(
        [
            str(exe),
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
        cwd=str(exe.parent),
        env=env,
        startupinfo=startup,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ready = wait_for(feed, "module_ready", 45)
    frames_ok = wait_frames(feed, 1, 20) if ready else False
    consume = None
    if frames_ok and CONSUMER.is_file():
        # OBS marker is scene content, not stand-in 9/8/7/255 — record open only.
        consume_dir = case_dir / "consume"
        consume_dir.mkdir(exist_ok=True)
        completed = subprocess.run(
            [str(CONSUMER), "--out", str(consume_dir)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        report_path = consume_dir / "s4p-crossproc.json"
        if report_path.is_file():
            consume = json.loads(report_path.read_text(encoding="utf-8"))
            consume["exit"] = completed.returncode
            # Stand-in marker does not apply to OBS scene pixels.
            consume["note"] = "obs_scene_pixels; marker_ok reflects stand-in pattern only"
        else:
            consume = {
                "status": "unavailable",
                "reason": "consumer_json_missing",
                "exit": completed.returncode,
                "stderr": (completed.stderr or "")[:500],
            }

    try:
        obs.terminate()
        obs.wait(timeout=25)
    except Exception:
        obs.kill()

    after = sha(collection) if collection.is_file() else None
    feed_text = feed.read_text(encoding="utf-8", errors="replace") if feed.is_file() else ""
    frame_count = sum(1 for line in feed_text.splitlines() if line.startswith("frame "))
    open_ok = bool(
        ready
        and frames_ok
        and consume is not None
        and consume.get("status") == "pass"
        and int(consume.get("bytes") or 0) > 0
    )
    summary = {
        "schema": "yx-cwb.p7-ui-s7.obs-producer.summary.v1",
        "status": "pass" if open_ok else ("not_run" if not ready else "fail"),
        "version": version,
        "module_ready": ready,
        "frame_count": frame_count,
        "collection_unchanged": before == after,
        "plugin_sha256": sha(PLUGIN),
        "deployed": str(deployed),
        "deployed_sha256": sha(deployed),
        "work_dir": str(case_dir),
        "consume": consume,
        "obs_producer": open_ok,
        "shared_texture_wired": False,
        "qt_scrub": True,
        "qt_qpa_platform": env.get("QT_QPA_PLATFORM"),
        "note": (
            "OBS producer published CWBP+DXGI and consumer opened shared resource; "
            "UI wired claim still requires C-region live consume (see UI-S7 bridge path)."
            if open_ok
            else "OBS isolation incomplete; do not claim obs producer live."
        ),
    }
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if open_ok else (3 if not ready else 1)


if __name__ == "__main__":
    raise SystemExit(main())
