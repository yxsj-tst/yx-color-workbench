"""Hold OBS S4P publisher live, then consume mapping through UI bridge (wired claim)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "product"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from obs_launch_env import scrub_and_bind_obs_qt  # noqa: E402
from run_s4p_obs_producer import (  # noqa: E402
    CONSUMER,
    PLUGIN,
    PRIVATE,
    VERSIONS,
    deploy,
    obs_running,
    sha,
    wait_for,
    wait_frames,
    write_collection,
)
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402

SUMMARY = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S7-obs-ui-live-summary.json"


def main() -> int:
    version = "30"
    if len(sys.argv) > 1:
        version = sys.argv[1]
    if obs_running():
        print(json.dumps({"status": "not_run", "reason": "obs64_already_running"}))
        return 3
    if not PLUGIN.is_file() or not CONSUMER.is_file():
        print(json.dumps({"status": "not_run", "reason": "plugin_or_consumer_missing"}))
        return 2

    host = VERSIONS[version]
    exe = host / "bin/64bit/obs64.exe"
    deployed = deploy(version)
    case_dir = PRIVATE / "s4p-obs-ui-live" / f"{version}-{uuid.uuid4().hex[:8]}"
    case_dir.mkdir(parents=True, exist_ok=True)
    feed = case_dir / "feed.txt"
    feed.write_text("", encoding="utf-8")
    collection_name = f"S4PUI{version}{uuid.uuid4().hex[:6]}"
    collection = write_collection(host, collection_name)
    before = sha(collection)

    env = scrub_and_bind_obs_qt(exe.parent)
    env.update(YX_S4P_ISOLATED="1", YX_S4P_FEED=str(feed), YX_S4P_OUT=str(case_dir))
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 6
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
        startupinfo=si,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ready = wait_for(feed, "module_ready", 45)
    frames_ok = wait_frames(feed, 1, 20) if ready else False
    ui_snap = None
    claims = None
    try:
        if frames_ok:
            bridge = WorkbenchUiBridge()
            bridge.set_connection(connected=True)
            bridge.open_preview_session(now_ms=50, with_frame=True)
            out_dir = Path(tempfile.mkdtemp(prefix="yx-s4p-ui-live-"))
            ui_snap = bridge.texture_path.run_crossproc_consume(
                session_token=int(bridge.preview_snapshot()["session_token"]),
                out_dir=out_dir,
                start_standin_producer=False,
                require_marker=False,
                mark_obs_live=True,
            )
            claims = bridge.view_model()["claims"]
    finally:
        if obs.poll() is None:
            obs.terminate()
            try:
                obs.wait(timeout=25)
            except Exception:
                obs.kill()

    after = sha(collection) if collection.is_file() else None
    wired = bool(claims and claims.get("shared_texture_wired"))
    obs_claim = bool(claims and claims.get("shared_texture_obs_producer"))
    summary = {
        "schema": "yx-cwb.p7-ui-s7.obs-ui-live.summary.v1",
        "status": "pass" if wired and obs_claim else ("not_run" if not ready else "fail"),
        "version": version,
        "module_ready": ready,
        "frames_ok": frames_ok,
        "collection_unchanged": before == after,
        "deployed": str(deployed),
        "plugin_sha256": sha(PLUGIN),
        "ui_snapshot": ui_snap,
        "claims": claims,
        "obs_producer": obs_claim,
        "shared_texture_wired": wired,
        "isolation_pass": False,
        "qt_scrub": True,
        "work_dir": str(case_dir),
    }
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "pass" else (3 if not ready else 1)


if __name__ == "__main__":
    raise SystemExit(main())
