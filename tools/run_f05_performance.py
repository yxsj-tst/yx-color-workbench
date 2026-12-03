"""F05 performance run: three profiles on isolated OBS, 4K60, one process each.

Profiles: A bypass (no filter, no preview), B filter (identity), C filter + preview.
Warmup is discarded by the verifier; this script only guarantees the durations,
one cold start per profile, and preserves raw artifacts.
"""
import argparse
import ctypes
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from ctypes import wintypes
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
PROBE = PRIVATE / "f05-measure-probe.dll"
WINDOW = PRIVATE / "f04-preview-window.exe"
EFFECT = REPO / "tools/gpu_filter_identity.effect"
VERSIONS = {"30": PRIVATE, "33": PRIVATE / "obs-33.0.3"}
PROFILES = {
    "A": {"filter": False, "preview": False},
    "B": {"filter": True, "preview": False},
    "C": {"filter": True, "preview": True},
}
W, H = 3840, 2160

WM_CLOSE = 0x0010
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostMessageW.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
_user32.GetWindowTextLengthW.restype = ctypes.c_int
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetWindowTextW.restype = ctypes.c_int
_enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _top_level_windows(pid: int):
    handles = []

    def callback(hwnd, _lparam):
        owner = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            handles.append(hwnd)
        return True

    _user32.EnumWindows(_enum_proc(callback), 0)
    return handles


def close_gracefully(proc, timeout=30.0, title_prefix="OBS "):
    """Ask a GUI process to close; only force-kill after the timeout.

    Windows' Popen.terminate() is TerminateProcess(), so it cannot produce the
    clean-exit evidence T8 needs. WM_CLOSE lets OBS flush its log and unload
    plugins. Returns True only when the process exited before the timeout.
    """
    if proc is None:
        return True
    if proc.poll() is not None:
        # Already exited on its own (the preview window has a max lifetime).
        return proc.returncode == 0
    windows = []
    for hwnd in _top_level_windows(proc.pid):
        if not _user32.IsWindowVisible(hwnd):
            continue
        length = _user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, title, length + 1)
        if title.value.startswith(title_prefix):
            windows.append(hwnd)
    if not windows:
        return False
    _user32.PostMessageW(windows[0], WM_CLOSE, 0, 0)
    try:
        proc.wait(timeout=timeout)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        return False


def copy_obs_evidence(host: Path, d: Path, started: float):
    """Copy the log and any crash dumps produced by this run into the run dir."""
    logs = host / "config/obs-studio/logs"
    copied = []
    if logs.is_dir():
        candidates = [p for p in logs.glob("*.txt") if p.stat().st_mtime >= started - 2.0]
        if candidates:
            latest = max(candidates, key=lambda p: p.stat().st_mtime)
            shutil.copy2(latest, d / "obs.log")
            copied.append("obs.log")
    crashes = host / "config/obs-studio/crashes"
    if crashes.is_dir():
        dst = d / "crashes"
        for p in crashes.iterdir():
            if p.is_file() and p.stat().st_mtime >= started - 2.0:
                dst.mkdir(exist_ok=True)
                shutil.copy2(p, dst / p.name)
                copied.append(f"crashes/{p.name}")
    return copied


def assert_no_obs_process():
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/FO", "CSV", "/NH"],
        capture_output=True, text=True, check=True, encoding="utf-8", errors="replace")
    rows = list(csv.reader(result.stdout.splitlines()))
    live = [row for row in rows if row and row[0].lower() == "obs64.exe"]
    if live:
        raise RuntimeError(f"refusing to start: {len(live)} obs64.exe process(es) already running")



def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_collection(host: Path, name: str, with_filter: bool) -> Path:
    scene_uuid, color_uuid, filter_uuid = (str(uuid.uuid4()) for _ in range(3))
    filters = []
    if with_filter:
        filters.append({"id": "f05-identity", "versioned_id": "f05-identity",
                        "name": "F05 Identity", "uuid": filter_uuid, "enabled": True,
                        "settings": {}})
    data = {
        "current_program_scene": "F05 Scene", "current_scene": "F05 Scene",
        "current_transition": "Fade", "groups": [], "modules": {},
        "name": name, "preview_locked": False, "quick_transitions": [],
        "saved_projectors": [], "scaling_enabled": False, "scaling_level": 0,
        "scaling_off_x": 0.0, "scaling_off_y": 0.0,
        "scene_order": [{"name": "F05 Scene"}],
        "sources": [
            {"id": "scene", "versioned_id": "scene", "name": "F05 Scene", "uuid": scene_uuid,
             "settings": {"custom_size": True, "cx": W, "cy": H, "id_counter": 1, "items": [{
                 "name": "F05 Color", "source_uuid": color_uuid, "id": 1, "visible": True,
                 "pos": {"x": 0.0, "y": 0.0}, "scale": {"x": 1.0, "y": 1.0}, "rot": 0.0,
                 "align": 5, "bounds_type": 0, "bounds_align": 0, "bounds": {"x": 0.0, "y": 0.0}}]},
             "filters": filters},
            {"id": "color_source", "versioned_id": "color_source", "name": "F05 Color",
             "uuid": color_uuid, "settings": {"color": 4278255360, "width": W, "height": H},
             "filters": []},
        ],
        "transition_duration": 300, "transitions": [], "video": {},
        "virtual-camera": {"type2": 0},
    }
    path = host / "config/obs-studio/basic/scenes" / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def ensure_profile(host: Path):
    cfg = host / "config/obs-studio/basic/profiles/F05"
    cfg.mkdir(parents=True, exist_ok=True)
    ini = cfg / "basic.ini"
    ini.write_text(
        "[General]\nName=F05\n\n[Video]\nBaseCX=3840\nBaseCY=2160\nOutputCX=3840\n"
        "OutputCY=2160\nFPSType=0\nFPSCommon=60\n\n[Audio]\nSampleRate=48000\n"
        "ChannelSetup=Stereo\n", encoding="utf-8")
    global_ini = host / "config/obs-studio/global.ini"
    text = global_ini.read_text(encoding="utf-8-sig", errors="replace") if global_ini.exists() else ""
    if "[BasicWindow]" not in text:
        text += "\n[BasicWindow]\n"
    settings = {
        "SysTrayEnabled": "false",
        "SysTrayWhenStarted": "false",
        "MinimizeToTray": "false",
    }
    lines = text.splitlines()
    section = None
    seen = set()
    output = []
    for line in lines:
        if line.startswith("[") and line.endswith("]"):
            if section == "BasicWindow":
                for key, value in settings.items():
                    if key not in seen:
                        output.append(f"{key}={value}")
            section = line[1:-1]
        if section == "BasicWindow" and "=" in line:
            key = line.split("=", 1)[0]
            if key in settings:
                line = f"{key}={settings[key]}"
                seen.add(key)
        output.append(line)
    if section == "BasicWindow":
        for key, value in settings.items():
            if key not in seen:
                output.append(f"{key}={value}")
    global_ini.write_text("\n".join(output) + "\n", encoding="utf-8")


def deploy(version: str):
    host = VERSIONS[version]
    if version == "30":
        dst = host / "obs-plugins/64bit/f05-measure-probe.dll"
    else:
        dst = host / "plugins/f05-measure-probe/f05-measure-probe.dll"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or sha(dst) != sha(PROBE):
        shutil.copy2(PROBE, dst)


def wait_stats(path: Path, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            if any(l.startswith("ready") for l in lines):
                return True
        time.sleep(0.2)
    return False


def run_profile(version, profile, outdir, warmup, measure, preview_mode="display", test_black_at=None,
                diagnose_display_state=False):
    host = VERSIONS[version]
    spec = PROFILES[profile]
    d = outdir / version / profile
    d.mkdir(parents=True, exist_ok=False)
    stats = d / "stats.csv"
    feed = d / "feed.txt"
    ledger = d / "window-ledger.jsonl"
    collection_name = f"F05{version}{profile}{uuid.uuid4().hex[:6]}"
    collection = write_collection(host, collection_name, spec["filter"])
    assert_no_obs_process()

    env = {k: v for k, v in os.environ.items() if not k.startswith("YX_")}
    if spec["preview"] and preview_mode == "display":
        env.update(YX_F05_PREVIEW="display")
        if diagnose_display_state:
            env["YX_F05_DIAG_DISPLAY_STATE"] = "1"
        if test_black_at is not None:
            env["YX_F05_TEST_BLACK_AT"] = str(test_black_at)
    env.update(YX_F05_ISOLATED="1", YX_F05_STATS=str(stats),
               YX_F05_WARMUP_S=str(warmup), YX_F05_MEASURE_S=str(measure),
               YX_F05_PROFILE=("preview" if spec["preview"] else ("filter" if spec["filter"] else "bypass")),
               YX_F05_EFFECT=str(EFFECT), YX_F05_OUT=str(d), YX_F05_FEED=str(feed))

    window = None
    window_started = None
    if spec["preview"] and preview_mode == "window":
        feed.write_text("", encoding="utf-8")
        window_started = time.time()
        window = subprocess.Popen(
            [str(WINDOW), "--feed", str(feed), "--ledger", str(ledger),
             "--screenshot", str(d / "window.bmp"), "--title", f"F05 {version}{profile}",
             "--max-seconds", str(warmup + measure + 30), "--capture-after", "1"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.4)

    exe = host / "bin/64bit/obs64.exe"
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 6
    started = time.time()
    obs = subprocess.Popen(
        [str(exe), "--portable", "--multi", "--disable-updater", "--disable-shutdown-check",
         "--disable-missing-files-check", "--profile", "F05", "--collection", collection_name],
        cwd=str(exe.parent), env=env, startupinfo=startup,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ready = wait_stats(stats)
    t_ready = time.time() - started
    (d / "meta.json").write_text(json.dumps({
        "version": version, "profile": profile, "collection": collection_name,
        "started_unix": started, "warmup_s": warmup, "measure_s": measure,
        "probe_ready_s": t_ready, "probe_ready": ready,
        "preview_mode": preview_mode if spec["preview"] else None,
        "test_black_at": test_black_at,
        "diagnose_display_state": diagnose_display_state,
        "probe_sha256": sha(PROBE), "window_sha256": sha(WINDOW) if WINDOW.exists() else None,
        "collection_sha256": sha(collection), "effect_sha256": sha(EFFECT),
        "obs_exe_sha256": sha(exe), "obs_version": version,
        "platform": platform.platform(), "python": sys.version.split()[0],
        "window_started_unix": window_started,
    }, indent=2), encoding="utf-8")
    obs_clean = False
    window_clean = None
    probe_stopped = False
    try:
        time.sleep(warmup + measure + 0.25)  # drain delayed per-frame RGB checks after formal interval
    finally:
        (d / "stop").write_text("stop\n", encoding="ascii")
        stop_deadline = time.time() + 10.0
        while time.time() < stop_deadline:
            if (d / "probe-stopped").exists():
                probe_stopped = True
                break
            time.sleep(0.1)
        obs_clean = close_gracefully(obs, timeout=30)
        if window is not None:
            window_clean = close_gracefully(window, timeout=10, title_prefix="F05 ")
        evidence = copy_obs_evidence(host, d, started)
    (d / "done.json").write_text(json.dumps({
        "elapsed_s": time.time() - started, "obs_exit": obs.returncode,
        "obs_clean": obs_clean,
        "probe_stopped": probe_stopped,
        "window_exit": window.returncode if window else None,
        "window_clean": window_clean,
        "forced_close": (not obs_clean) or (window is not None and not window_clean),
        "evidence": evidence,
    }), encoding="utf-8")
    return d


def main():
    global PROBE
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30")
    ap.add_argument("--profiles", default="A,B,C")
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--measure", type=int, default=600)
    ap.add_argument("--preview-mode", default="display", choices=["display", "window"])
    ap.add_argument("--probe", type=Path, help="Explicit isolated probe artifact; defaults to historical path")
    ap.add_argument("--test-black-at", type=int, help="Diagnostic only: clear one display frame to black")
    ap.add_argument("--diagnose-display-state", action="store_true",
                    help="Diagnostic only: record display/window state bits in tick value")
    a = ap.parse_args()
    if a.probe:
        PROBE = a.probe.resolve(strict=True)
    assert a.run.isalnum()
    out = PRIVATE / f"f05-perf-{a.run}"
    out.mkdir(exist_ok=True)
    for version in a.versions.split(","):
        if version not in VERSIONS:
            raise SystemExit("bad version " + version)
        deploy(version)
        ensure_profile(VERSIONS[version])
        for profile in a.profiles.split(","):
            started = time.time()
            d = run_profile(version, profile, out, a.warmup, a.measure, a.preview_mode,
                            a.test_black_at, a.diagnose_display_state)
            print(f"{version}/{profile}: {time.time()-started:.0f}s -> {d}", flush=True)
    print("done", out, flush=True)


if __name__ == "__main__":
    main()

