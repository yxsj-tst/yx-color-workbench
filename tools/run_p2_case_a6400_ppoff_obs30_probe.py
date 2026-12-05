"""Run an isolated OBS 30 probe for the user-declared Sony a6400 PP Off input."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOST = REPO / "review/runtime-private"
TASK_ID = "P2-CASE-A6400-PPOFF-OBS30-01"
SOURCE_NAME = "P2 a6400 PP Off via Magewell"
CUSTOM_DLLS = (
    "c02-frontend-context.dll",
    "cwb-grade-command-gpu.dll",
    "f04-native-preview.dll",
    "f05-measure-probe.dll",
    "p4-context-probe.dll",
    "s4p-obs-shared-producer.dll",
)


def _run(command: list[str], *, check: bool = True) -> str:
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        creationflags=flags,
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {result.stdout[-2000:]}")
    return result.stdout


def obs_processes() -> list[dict]:
    raw = _run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "ConvertTo-Json -InputObject @(Get-CimInstance Win32_Process -Filter "
            "\"Name='obs64.exe'\" | Select-Object ProcessId,ExecutablePath) -Compress",
        ]
    ).strip()
    rows = json.loads(raw) if raw else []
    return [rows] if isinstance(rows, dict) else rows


def directshow_device_id() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")
    raw = _run([ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"], check=False)
    pattern = (
        r'"USB Capture HDMI 4K Pro" \(video\).*?Alternative name "([^"]+)"'
    )
    match = re.search(pattern, raw, re.S)
    if not match:
        raise RuntimeError("Magewell DirectShow device id not found")
    alternative = match.group(1)
    if "vid_2935&pid_0015" not in alternative.lower():
        raise RuntimeError("unexpected Magewell VID/PID")
    obs_id = "USB Capture HDMI 4K Pro:" + alternative.removeprefix("@device_pnp_")
    return obs_id, raw


def build_collection(run_id: str, device_id: str) -> tuple[dict, str]:
    fixture = json.loads((HOST / "restore-30-r1/before.json").read_text(encoding="utf-8"))
    collection_name = f"P2-A6400-PPOFF-{run_id}"
    fixture["name"] = collection_name
    fixture["current_program_scene"] = "P2 a6400 PP Off"
    fixture["current_scene"] = "P2 a6400 PP Off"
    fixture["scene_order"] = [{"name": "P2 a6400 PP Off"}]
    fixture["modules"] = {}
    source_uuid = str(uuid.uuid4())
    scene_uuid = str(uuid.uuid4())
    fixture["sources"] = [
        {
            "id": "dshow_input",
            "versioned_id": "dshow_input",
            "name": SOURCE_NAME,
            "uuid": source_uuid,
            "settings": {
                "video_device_id": device_id,
                "res_type": 1,
                "resolution": "3840x2160",
                "frame_interval": 166833,
                # OBS 30 win-dshow/libdshowcapture VideoFormat::NV12 = 201.
                # This is not the NV12 FourCC integer (0x3231564E).
                "video_format": 201,
                "color_space": 0,
                "color_range": 0,
                "buffering": False,
                "use_custom_audio_device": False,
            },
            "enabled": True,
            "muted": False,
            "volume": 1.0,
            "mixers": 0,
            "sync": 0,
        },
        {
            "id": "scene",
            "versioned_id": "scene",
            "name": "P2 a6400 PP Off",
            "uuid": scene_uuid,
            "settings": {
                "custom_size": False,
                "id_counter": 1,
                "items": [
                    {
                        "name": SOURCE_NAME,
                        "source_uuid": source_uuid,
                        "id": 1,
                        "visible": True,
                        "pos": {"x": 0.0, "y": 0.0},
                        "scale": {"x": 0.5, "y": 0.5},
                        "rot": 0.0,
                        "align": 5,
                    }
                ],
            },
            "enabled": True,
            "muted": False,
            "volume": 1.0,
            "mixers": 0,
            "sync": 0,
        },
    ]
    return fixture, collection_name


def request_graceful_close(pid: int) -> bool:
    raw = _run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            f"$p=Get-Process -Id {pid} -ErrorAction Stop; $p.CloseMainWindow()",
        ],
        check=False,
    )
    return raw.strip().lower() == "true"


def build_summary(
    run_id: str,
    saved_settings: dict,
    log_text: str,
    private_ref: str,
    close_method: str = "CloseMainWindow",
) -> dict:
    lower = log_text.lower()
    source_referenced = SOURCE_NAME.lower() in lower or "win-dshow.dll" in lower
    error_lines = [
        line
        for line in log_text.splitlines()
        if ("dshow" in line.lower() or SOURCE_NAME.lower() in line.lower())
        and any(word in line.lower() for word in ("error", "failed", "invalid"))
    ]
    negotiated_match = re.search(
        re.escape(f"[DShow Device: '{SOURCE_NAME}'] settings updated:")
        + r".*?video device:\s*USB Capture HDMI 4K Pro"
        + r".*?resolution:\s*(\d+x\d+)"
        + r".*?fps:\s*([0-9.]+) \(interval:\s*(\d+)\)"
        + r".*?format:\s*([A-Za-z0-9]+)"
        + r".*?buffering:\s*([A-Za-z]+)",
        log_text,
        re.S,
    )
    negotiated = None
    if negotiated_match:
        negotiated = {
            "device_name": "USB Capture HDMI 4K Pro",
            "resolution": negotiated_match.group(1),
            "fps_reported": float(negotiated_match.group(2)),
            "frame_interval": int(negotiated_match.group(3)),
            "format": negotiated_match.group(4),
            "buffering": negotiated_match.group(5).lower(),
        }
    return {
        "schema": "yx-cwb.p2-case-a6400-ppoff-obs30.v0",
        "task_id": TASK_ID,
        "run_id": run_id,
        "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_role": "case_machine",
        "obs": {
            "version": "30.0.0",
            "portable": True,
            "isolated_collection": True,
            "source_id": "dshow_input",
            "source_name": SOURCE_NAME,
            "source_referenced_in_log": source_referenced,
            "source_error_count": len(error_lines),
            "normal_close": True,
            "close_method": close_method,
            "saved_settings": {
                "res_type": saved_settings.get("res_type"),
                "resolution": saved_settings.get("resolution"),
                "frame_interval": saved_settings.get("frame_interval"),
                "video_format": saved_settings.get("video_format"),
                "color_space": saved_settings.get("color_space"),
                "color_range": saved_settings.get("color_range"),
                "buffering": saved_settings.get("buffering"),
            },
            "settings_are_requested_or_saved_not_negotiated": True,
            "negotiated_settings_from_log": negotiated,
            "negotiated_settings_confirmed": negotiated is not None,
        },
        "user_declaration": {
            "camera_model": "Sony alpha 6400",
            "picture_profile": "Off",
            "declaration_only": True,
        },
        "hdmi_infoframe_confirmed": False,
        "color_interpretation_confirmed": False,
        "recording_started": False,
        "streaming_started": False,
        "grade_write": False,
        "customer_obs_touched": False,
        "p2_gate": False,
        "isolation_pass": False,
        "private_raw_evidence_ref": private_ref,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9]+", args.run):
        raise SystemExit("run id must be alphanumeric")
    if obs_processes():
        raise SystemExit("refusing: an obs64 process is already running")

    obs_exe = HOST / "bin/64bit/obs64.exe"
    version = _run([str(obs_exe), "--version"]).strip()
    if not version.endswith("30.0.0"):
        raise SystemExit(f"unexpected OBS host: {version}")

    run_dir = HOST / f"p2-case-a6400-ppoff-obs30-{args.run}"
    run_dir.mkdir(exist_ok=False)
    device_id, dshow_raw = directshow_device_id()
    (run_dir / "dshow-enumeration.txt").write_text(dshow_raw, encoding="utf-8")
    fixture, collection = build_collection(args.run, device_id)
    scenes = HOST / "config/obs-studio/basic/scenes"
    scene_file = scenes / f"P2A6400PPOFF{args.run}.json"
    if scene_file.exists():
        raise SystemExit(f"scene collection already exists: {scene_file}")
    scene_file.write_text(json.dumps(fixture), encoding="utf-8")

    quarantine = run_dir / "quarantined-plugins"
    quarantine.mkdir()
    moved: list[tuple[Path, Path]] = []
    plugin_dir = HOST / "obs-plugins/64bit"
    for name in CUSTOM_DLLS:
        source = plugin_dir / name
        if source.exists():
            dest = quarantine / name
            shutil.move(source, dest)
            moved.append((dest, source))

    logs = HOST / "config/obs-studio/logs"
    before_logs = {path.name for path in logs.glob("*.txt")}
    env = {k: v for k, v in os.environ.items() if not k.startswith("YX_")}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    process = subprocess.Popen(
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
            collection,
        ],
        cwd=HOST / "bin/64bit",
        env=env,
        startupinfo=startup,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    exited = False
    try:
        deadline = time.time() + 30
        new_log: Path | None = None
        while time.time() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"OBS exited early with code {process.returncode}")
            candidates = [path for path in logs.glob("*.txt") if path.name not in before_logs]
            if candidates:
                new_log = max(candidates, key=lambda path: path.stat().st_mtime)
                text = new_log.read_text(encoding="utf-8-sig", errors="replace")
                if "win-dshow.dll" in text and "Loaded scenes" in text:
                    break
            time.sleep(0.25)
        if new_log is None:
            raise RuntimeError("OBS log was not created")
        time.sleep(2)
        close_method = "CloseMainWindow"
        if not request_graceful_close(process.pid):
            # A hidden OBS GUI can have no PowerShell MainWindowHandle.  taskkill
            # without /F sends a normal termination request; /F is forbidden.
            response = _run(["taskkill", "/PID", str(process.pid)], check=False)
            if "SUCCESS" not in response:
                raise RuntimeError("OBS refused both non-forced close requests")
            close_method = "taskkill_without_force"
        process.wait(timeout=60)
        exited = True

        log_text = new_log.read_text(encoding="utf-8-sig", errors="replace")
        shutil.copy2(new_log, run_dir / "obs-log.txt")
        saved = json.loads(scene_file.read_text(encoding="utf-8-sig"))
        source = next(item for item in saved["sources"] if item.get("id") == "dshow_input")
        shutil.move(scene_file, run_dir / "scene-collection.json")
        private_ref = str(run_dir.relative_to(REPO)).replace("\\", "/")
        summary = build_summary(
            args.run, source["settings"], log_text, private_ref, close_method
        )
        if summary["obs"]["source_error_count"]:
            raise RuntimeError("OBS log contains DirectShow source errors")
        if not summary["obs"]["source_referenced_in_log"]:
            raise RuntimeError("OBS log does not show the DirectShow module/source")
        out = REPO / "docs/engineering/evidence" / f"{TASK_ID}-{args.run}-summary.json"
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"p2_case_a6400_ppoff_obs30: summary={out.name}")
        print(
            f"obs={summary['obs']['version']} source={summary['obs']['source_id']} "
            f"resolution={summary['obs']['negotiated_settings_from_log']['resolution']} "
            f"format={summary['obs']['negotiated_settings_from_log']['format']} normal_close=true"
        )
        print("camera_model=Sony_alpha_6400 picture_profile=Off declaration_only=true")
        print("p2_gate=false isolation_pass=false")
        return 0
    finally:
        if exited or process.poll() is not None:
            for source, dest in moved:
                if source.exists():
                    shutil.move(source, dest)
        else:
            print(
                "OBS may still be running; custom plugins remain quarantined and must not be restored "
                "until obs64 exits"
            )


if __name__ == "__main__":
    raise SystemExit(main())
