"""Drive the F04 native producer (OBS side) and the preview window (consumer side).

Real frame path: OBS scene render -> gs_texrender -> staging readback -> feed -> window.
Each case is one isolated portable OBS launch; the collection file hash is taken
before and after to show that closing the preview never rewrites OBS state.
"""
import argparse
import hashlib
import json
import os
import subprocess
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
WINDOW = PRIVATE / "f04-preview-window.exe"
PLUGIN = PRIVATE / "f04-native-preview.dll"
VERSIONS = {"30": PRIVATE, "33": PRIVATE / "obs-33.0.3"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_collection(host: Path, name: str) -> Path:
    scene_uuid, color_uuid = str(uuid.uuid4()), str(uuid.uuid4())
    data = {
        "current_program_scene": "F04 Scene", "current_scene": "F04 Scene",
        "current_transition": "Fade", "groups": [], "modules": {},
        "name": name, "preview_locked": False, "quick_transitions": [],
        "saved_projectors": [], "scaling_enabled": False, "scaling_level": 0,
        "scaling_off_x": 0.0, "scaling_off_y": 0.0,
        "scene_order": [{"name": "F04 Scene"}],
        "sources": [
            {"id": "scene", "versioned_id": "scene", "name": "F04 Scene", "uuid": scene_uuid,
             "settings": {"custom_size": True, "cx": 320, "cy": 180, "id_counter": 1, "items": [{
                 "name": "F04 Color", "source_uuid": color_uuid, "id": 1, "visible": True,
                 "pos": {"x": 0.0, "y": 0.0}, "scale": {"x": 1.0, "y": 1.0}, "rot": 0.0,
                 "align": 5, "bounds_type": 0, "bounds_align": 0, "bounds": {"x": 0.0, "y": 0.0}}]},
             "filters": []},
            {"id": "color_source", "versioned_id": "color_source", "name": "F04 Color",
             "uuid": color_uuid, "settings": {"color": 4278255360, "width": 320, "height": 180},
             "filters": []},
        ],
        "transition_duration": 300, "transitions": [], "virtual-camera": {"type2": 0},
    }
    path = host / "config/obs-studio/basic/scenes" / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def deploy(version: str) -> None:
    host = VERSIONS[version]
    if version == "30":
        dst = host / "obs-plugins/64bit/f04-native-preview.dll"
    else:
        dst = host / "plugins/f04-native-preview/f04-native-preview.dll"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or sha(dst) != sha(PLUGIN):
        import shutil
        shutil.copy2(PLUGIN, dst)


def obs_running(host: Path) -> bool:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe"],
                         capture_output=True, text=True).stdout
    return "obs64.exe" in out.lower()


def write_cmd(path: Path, line: str, flush=True):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
        if flush:
            fh.flush()


def wait_frames(path: Path, count: int, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            got = sum(1 for l in path.read_text(encoding="utf-8", errors="replace").splitlines()
                      if l.startswith("frame "))
            if got >= count:
                return True
        time.sleep(0.05)
    return False


def wait_for(path: Path, needle: str, timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        if path.exists() and needle in path.read_text(encoding="utf-8", errors="replace"):
            return True
        time.sleep(0.1)
    return False


def scenario(case, cmd, feed):
    pause = 0.12
    if case == "normal":
        write_cmd(cmd, "bind gen=1 cap=n1"); time.sleep(pause)
        for _ in range(6):
            write_cmd(cmd, "emit"); time.sleep(0.1)
    elif case == "no_frame":
        write_cmd(cmd, "bind gen=1 cap=n1"); time.sleep(1.5)
    elif case == "stale":
        write_cmd(cmd, "bind gen=1 cap=n1"); time.sleep(pause)
        write_cmd(cmd, "emit delay=600"); time.sleep(0.1)
        write_cmd(cmd, "emit"); time.sleep(0.2)
    elif case == "reconnect":
        write_cmd(cmd, "bind gen=1 cap=r1"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "bind gen=2 cap=r2"); time.sleep(pause)
        write_cmd(cmd, "emit gen=1 cap=r1"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "emit gen=3 cap=r2"); time.sleep(pause)
        write_cmd(cmd, "emit gen=3 cap=r2"); time.sleep(pause)
        write_cmd(cmd, "bind gen=3 cap=r2"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(0.2)
    elif case == "close":
        write_cmd(cmd, "bind gen=1 cap=c1"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "emit"); time.sleep(pause)
        write_cmd(cmd, "close"); time.sleep(0.3)
    else:
        raise SystemExit("unknown case " + case)


def run_case(version, case, outdir):
    host = VERSIONS[version]
    case_dir = outdir / version / case
    case_dir.mkdir(parents=True)
    control = case_dir / "control.txt"
    feed = case_dir / "feed.txt"
    ledger = case_dir / "window-ledger.jsonl"
    shot = case_dir / "window.bmp"
    control.write_text("", encoding="utf-8")
    feed.write_text("", encoding="utf-8")
    collection_name = f"F04{version}{uuid.uuid4().hex[:6]}"
    collection = write_collection(host, collection_name)
    before = sha(collection)

    env = {k: v for k, v in os.environ.items() if not k.startswith("YX_")}
    env.update(YX_F04_ISOLATED="1", YX_F04_CONTROL=str(control),
               YX_F04_FEED=str(feed), YX_F04_OUT=str(case_dir))

    window = subprocess.Popen([str(WINDOW), "--feed", str(feed), "--ledger", str(ledger),
                               "--screenshot", str(shot), "--title", f"F04 {version} {case}",
                               "--max-seconds", "8", "--capture-after", "2"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(0.4)

    exe = host / "bin/64bit/obs64.exe"
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 6
    obs = subprocess.Popen(
        [str(exe), "--portable", "--multi", "--disable-updater", "--disable-shutdown-check",
         "--disable-missing-files-check", "--profile", "P4", "--collection", collection_name],
        cwd=str(exe.parent), env=env, startupinfo=startup,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok = wait_for(feed, "module_ready", 45)
    (case_dir / "ready.txt").write_text(f"bind_seen={ok}\n", encoding="utf-8")
    try:
        if ok:
            scenario(case, control, feed)
            expected = {"normal": 6, "no_frame": 0, "stale": 2, "reconnect": 8, "close": 2}[case]
            wait_frames(feed, expected, 10)
            time.sleep(0.3)
        else:
            time.sleep(2)
    finally:
        time.sleep(0.5)
        obs.terminate()
        try:
            obs.wait(timeout=20)
        except subprocess.TimeoutExpired:
            obs.kill()
            obs.wait()
        try:
            stdout, stderr = window.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            window.kill()
            stdout, stderr = window.communicate()
    after = sha(collection)
    (case_dir / "process.txt").write_text(
        f"obs_exit={obs.returncode}\nwindow_exit={window.returncode}\n"
        f"collection={collection_name}\nsha_before={before}\nsha_after={after}\n"
        f"window_stdout={stdout}\nwindow_stderr={stderr}\n", encoding="utf-8")
    return case_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30")
    a = ap.parse_args()
    assert a.run.isalnum()
    if not PLUGIN.exists() or not WINDOW.exists():
        raise SystemExit("build plugins first")
    out = PRIVATE / f"f04-native-{a.run}"
    out.mkdir(exist_ok=False)
    for version in a.versions.split(","):
        assert version in VERSIONS
        if obs_running(VERSIONS[version]):
            raise SystemExit(f"obs64 already running for host {version}")
        deploy(version)
        for case in ("normal", "no_frame", "stale", "reconnect", "close"):
            started = time.time()
            d = run_case(version, case, out)
            print(f"{version}/{case}: {time.time()-started:.1f}s -> {d}")
    print("done", out)


if __name__ == "__main__":
    main()



