"""Probe the case-machine Magewell DirectShow signal without starting OBS.

Raw command output stays under review/runtime-private.  The public summary is
deliberately metadata-only: it contains no frame bytes, hashes, serial number,
or full PnP instance identifier.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASK_ID = "P2-CASE-MAGEWELL-SIGNAL-01"
DEVICE_NAME = "USB Capture HDMI 4K Pro"
EXPECTED_VID = "2935"
EXPECTED_PID = "0015"


def _run(command: list[str]) -> str:
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    completed = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        check=False,
        creationflags=flags,
    )
    if completed.returncode not in (0, 1):
        raise RuntimeError(f"command failed ({completed.returncode}): {completed.stdout[-2000:]}")
    return completed.stdout


def collect_pnp() -> tuple[dict, str]:
    query = (
        "$d=Get-PnpDevice -PresentOnly | Where-Object {"
        "$_.FriendlyName -eq 'USB Capture HDMI 4K Pro' -and $_.Class -eq 'Camera'"
        "} | Select-Object -First 1; if(-not $d){exit 3}; "
        "$props=Get-PnpDeviceProperty -InstanceId $d.InstanceId; "
        "[ordered]@{Status=$d.Status;Class=$d.Class;FriendlyName=$d.FriendlyName;"
        "InstanceId=$d.InstanceId;"
        "DriverVersion=($props|Where-Object KeyName -eq 'DEVPKEY_Device_DriverVersion').Data;"
        "DriverProvider=($props|Where-Object KeyName -eq 'DEVPKEY_Device_DriverProvider').Data;"
        "Parent=($props|Where-Object KeyName -eq 'DEVPKEY_Device_Parent').Data}"
        "|ConvertTo-Json -Compress"
    )
    raw = _run(["powershell", "-NoProfile", "-Command", query])
    data = json.loads(raw.strip())
    match = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", data["InstanceId"], re.I)
    if not match:
        raise RuntimeError("Magewell VID/PID unavailable")
    public = {
        "status": data["Status"],
        "class": data["Class"],
        "friendly_name": data["FriendlyName"],
        "usb_vid": match.group(1).lower(),
        "usb_pid": match.group(2).lower(),
        "driver_provider": data.get("DriverProvider"),
        "driver_version": data.get("DriverVersion"),
        "usb_parent_present": bool(data.get("Parent")),
    }
    return public, raw


def parse_ffmpeg_probe(raw: str) -> dict:
    stream = re.search(
        r"Video: rawvideo \(NV12[^)]*\), nv12\(([^)]*)\), "
        r"(\d+)x(\d+), ([0-9.]+) fps",
        raw,
    )
    if not stream:
        raise RuntimeError("expected NV12 DirectShow stream description not found")
    frame_sizes = [int(value) for value in re.findall(r"^0,\s*\d+,\s*\d+,\s*\d+,\s*(\d+),", raw, re.M)]
    stats: dict[str, list[float]] = {}
    for key, value in re.findall(r"lavfi\.signalstats\.([A-Z]+)=([-+0-9.eE]+)", raw):
        stats.setdefault(key, []).append(float(value))
    if len(frame_sizes) != 2:
        raise RuntimeError(f"expected two frames, got {len(frame_sizes)}")
    # Some DirectShow/filter combinations evaluate one extra input frame while
    # emitting exactly two requested output frames.  Keep the output-frame
    # count strict, but accept two or more signalstats samples and retain the
    # strongest observed inter-frame delta.
    for key in ("YDIF", "UDIF", "VDIF", "YBITDEPTH"):
        if len(stats.get(key, [])) < 2:
            raise RuntimeError(f"missing two-frame {key} metadata")
    color_metadata = stream.group(1)
    return {
        "device_api": "directshow",
        "pixel_format": "nv12",
        "width": int(stream.group(2)),
        "height": int(stream.group(3)),
        "fps_requested_num": 60000,
        "fps_requested_den": 1001,
        "fps_reported": float(stream.group(4)),
        "range": "tv_limited" if color_metadata.startswith("tv,") else "unknown",
        "bit_depth": int(stats["YBITDEPTH"][-1]),
        "color_metadata_verbatim": color_metadata,
        "color_interpretation_confirmed": False,
        "frames_read": len(frame_sizes),
        "frame_bytes": frame_sizes[0] if len(set(frame_sizes)) == 1 else None,
        "ydif": max(stats["YDIF"][1:]),
        "udif": max(stats["UDIF"][1:]),
        "vdif": max(stats["VDIF"][1:]),
        "changing_frames": any(
            max(stats[key][1:]) > 0 for key in ("YDIF", "UDIF", "VDIF")
        ),
    }


def collect_ffmpeg() -> tuple[dict, str]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "info",
        "-f",
        "dshow",
        "-rtbufsize",
        "512M",
        "-pixel_format",
        "nv12",
        "-video_size",
        "3840x2160",
        "-framerate",
        "60000/1001",
        "-i",
        f"video={DEVICE_NAME}",
        "-frames:v",
        "2",
        "-vf",
        "signalstats,metadata=print",
        "-f",
        "framemd5",
        "-",
    ]
    raw = _run(command)
    return parse_ffmpeg_probe(raw), raw


def build_summary(run_id: str, device: dict, stream: dict, private_ref: str) -> dict:
    return {
        "schema": "yx-cwb.p2-case-magewell-signal.v0",
        "task_id": TASK_ID,
        "run_id": run_id,
        "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_role": "case_machine",
        "device": device,
        "stream": stream,
        "private_raw_evidence_ref": private_ref,
        "obs_started": False,
        "camera_model_confirmed": False,
        "picture_profile_confirmed": False,
        "hdmi_infoframe_confirmed": False,
        "sony_magewell_obs_chain": "not_run",
        "p2_gate": False,
        "isolation_pass": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, help="alphanumeric run id")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9]+", args.run):
        raise SystemExit("run id must be alphanumeric")

    private_dir = REPO / "review/runtime-private" / f"p2-case-magewell-signal-{args.run}"
    private_dir.mkdir(parents=True, exist_ok=False)
    device, pnp_raw = collect_pnp()
    stream, ffmpeg_raw = collect_ffmpeg()
    (private_dir / "pnp.json").write_text(pnp_raw, encoding="utf-8")
    (private_dir / "ffmpeg-probe.txt").write_text(ffmpeg_raw, encoding="utf-8")

    summary = build_summary(
        args.run,
        device,
        stream,
        str(private_dir.relative_to(REPO)).replace("\\", "/"),
    )
    out = REPO / "docs/engineering/evidence" / f"{TASK_ID}-{args.run}-summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"p2_case_magewell_signal: summary={out.name}")
    print(
        f"stream={stream['width']}x{stream['height']}@{stream['fps_reported']} "
        f"{stream['pixel_format']} {stream['bit_depth']}-bit {stream['range']}"
    )
    print(
        f"changing_frames={str(stream['changing_frames']).lower()} "
        f"ydif={stream['ydif']} udif={stream['udif']} vdif={stream['vdif']}"
    )
    print("obs_started=false p2_gate=false isolation_pass=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
