"""Probe the case-machine Magewell DirectShow signal without starting OBS.

Raw command output stays under review/runtime-private.  The public summary is
deliberately metadata-only: it contains no frame bytes, hashes, serial number,
or full PnP instance identifier.

The probe is fail-closed: a non-zero command exit, a frame/statistics count that
does not match the two muxed output frames, or a summary that fails the offline
verifier all abort the run before a public summary is written.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from verify_p2_case_magewell_signal_evidence import verify_summary

REPO = Path(__file__).resolve().parents[1]
TASK_ID = "P2-CASE-MAGEWELL-SIGNAL-01"
DEVICE_NAME = "USB Capture HDMI 4K Pro"
EXPECTED_VID = "2935"
EXPECTED_PID = "0015"
EXPECTED_WIDTH = 3840
EXPECTED_HEIGHT = 2160
EXPECTED_FPS_NUM = 60000
EXPECTED_FPS_DEN = 1001
# The capture path can repeat source frames: at negotiated 59.94 the same
# source frame can appear twice in a row (observed on the case machine).  A
# two-frame liveness test would then randomly call a live signal frozen, so the
# probe reads a short window and requires at least one differing consecutive
# pair.  The upstream source rate and the repetition cause are not measured.
FRAMES_READ = 6


def _run(command: list[str]) -> str:
    """Run one probe command; any non-zero exit is a failure, never evidence."""
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    completed = subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        check=False,
        creationflags=flags,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"command failed ({completed.returncode}): {completed.stdout[-2000:]}"
        )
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
    if (public["usb_vid"], public["usb_pid"]) != (EXPECTED_VID, EXPECTED_PID):
        raise RuntimeError(
            f"unexpected capture identity {public['usb_vid']}:{public['usb_pid']}, "
            f"expected {EXPECTED_VID}:{EXPECTED_PID}"
        )
    return public, raw


def parse_ffmpeg_probe(raw: str) -> dict:
    stream = re.search(
        r"Video: rawvideo \(NV12[^)]*\), nv12\(([^)]*)\), "
        r"(\d+)x(\d+), ([0-9.]+) fps",
        raw,
    )
    if not stream:
        raise RuntimeError("expected NV12 DirectShow stream description not found")
    frame_sizes = [
        int(value) for value in re.findall(r"^0,\s*\d+,\s*\d+,\s*\d+,\s*(\d+),", raw, re.M)
    ]
    if len(frame_sizes) != FRAMES_READ:
        raise RuntimeError(
            f"expected {FRAMES_READ} output frames, got {len(frame_sizes)}"
        )
    if len(set(frame_sizes)) != 1:
        raise RuntimeError("output frames differ in byte size")
    stats: dict[str, list[float]] = {}
    for key, value in re.findall(r"lavfi\.signalstats\.([A-Z]+)=([-+0-9.eE]+)", raw):
        stats.setdefault(key, []).append(float(value))
    # One signalstats sample per muxed output frame.  Extra samples mean the
    # filter graph consumed frames the muxer never wrote (for example at EOF
    # flush), so a delta taken from them would not describe the frames that were
    # actually read.  Refuse the run instead of picking the largest value.
    for key in ("YDIF", "UDIF", "VDIF", "YBITDEPTH"):
        samples = stats.get(key, [])
        if len(samples) != FRAMES_READ:
            raise RuntimeError(
                f"expected exactly {FRAMES_READ} {key} samples, got {len(samples)}"
            )
    for key in ("YDIF", "UDIF", "VDIF"):
        if stats[key][0] != 0:
            raise RuntimeError(f"first-frame {key} must be zero, got {stats[key][0]}")
    if len(set(stats["YBITDEPTH"])) != 1:
        raise RuntimeError("frame bit depth changed inside the captured window")
    pairs = [
        {
            "ydif": stats["YDIF"][index],
            "udif": stats["UDIF"][index],
            "vdif": stats["VDIF"][index],
        }
        for index in range(1, FRAMES_READ)
    ]
    identical_pairs = sum(
        1 for pair in pairs if all(pair[key] == 0 for key in ("ydif", "udif", "vdif"))
    )
    color_metadata = stream.group(1)
    return {
        "device_api": "directshow",
        "pixel_format": "nv12",
        "width": int(stream.group(2)),
        "height": int(stream.group(3)),
        "fps_requested_num": EXPECTED_FPS_NUM,
        "fps_requested_den": EXPECTED_FPS_DEN,
        "fps_reported": float(stream.group(4)),
        "range": "tv_limited" if color_metadata.startswith("tv,") else "unknown",
        "bit_depth": int(stats["YBITDEPTH"][-1]),
        "color_metadata_verbatim": color_metadata,
        "color_interpretation_confirmed": False,
        "frames_read": len(frame_sizes),
        "identical_consecutive_pairs": identical_pairs,
        "frame_bytes": frame_sizes[0],
        "pair_deltas": pairs,
        "ydif_max": max(pair["ydif"] for pair in pairs),
        "udif_max": max(pair["udif"] for pair in pairs),
        "vdif_max": max(pair["vdif"] for pair in pairs),
        "changing_frames": identical_pairs < len(pairs),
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
        "-nostdin",
        "-f",
        "dshow",
        "-rtbufsize",
        "512M",
        "-pixel_format",
        "nv12",
        "-video_size",
        f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT}",
        "-framerate",
        f"{EXPECTED_FPS_NUM}/{EXPECTED_FPS_DEN}",
        "-i",
        f"video={DEVICE_NAME}",
        # select bounds the filter graph to the frames the muxer writes, so
        # signalstats emits exactly one sample per frame.  Without it ffmpeg can
        # flush an extra frame through the filters that never reaches framemd5.
        "-vf",
        f"select='lte(n,{FRAMES_READ - 1})',signalstats,metadata=print",
        "-frames:v",
        str(FRAMES_READ),
        "-f",
        "framemd5",
        "-",
    ]
    raw = _run(command)
    return parse_ffmpeg_probe(raw), raw


def build_summary(run_id: str, device: dict, stream: dict, private_ref: str) -> dict:
    return {
        "schema": "yx-cwb.p2-case-magewell-signal.v2",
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
    (private_dir / "pnp.json").write_text(pnp_raw, encoding="utf-8")
    stream, ffmpeg_raw = collect_ffmpeg()
    (private_dir / "ffmpeg-probe.txt").write_text(ffmpeg_raw, encoding="utf-8")

    summary = build_summary(
        args.run,
        device,
        stream,
        str(private_dir.relative_to(REPO)).replace("\\", "/"),
    )
    # Fail closed before publishing: the same verifier that reviews the summary
    # offline must accept it here, so a bad device/stream constant never becomes
    # a committed artifact.
    verify_summary(summary)

    out = REPO / "docs/engineering/evidence" / f"{TASK_ID}-{args.run}-summary.json"
    if out.exists():
        raise SystemExit(f"refusing to overwrite existing summary: {out.name}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"p2_case_magewell_signal: summary={out.name}")
    print(
        f"stream={stream['width']}x{stream['height']}@{stream['fps_reported']} "
        f"{stream['pixel_format']} {stream['bit_depth']}-bit {stream['range']}"
    )
    print(
        f"changing_frames={str(stream['changing_frames']).lower()} "
        f"identical_consecutive_pairs={stream['identical_consecutive_pairs']} "
        f"ydif_max={stream['ydif_max']} udif_max={stream['udif_max']} vdif_max={stream['vdif_max']}"
    )
    print("obs_started=false p2_gate=false isolation_pass=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
