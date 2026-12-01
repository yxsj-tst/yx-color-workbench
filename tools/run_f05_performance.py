"""F05 performance run: three profiles on isolated OBS, 4K60, one process each.

Profiles: A bypass (no filter, no preview), B filter (identity), C filter + preview.
Warmup is discarded by the verifier; this script only guarantees the durations,
one cold start per profile, and preserves raw artifacts.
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


def deploy(version: str):
    host = VERSIONS[version]
    if version == "30":
        dst = host / "obs-plugins/64bit/f05-measure-probe.dll"
    else:
        dst = host / "plugins/f05-measure-probe/f05-measure-probe.dll"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or sha(dst) != sha(PROBE):
        import shutil
        shutil.copy2(PROBE, dst)


def wait_stats(path: Path, min_frames=20, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            if sum(1 for l in lines if l.startswith("frame,")) >= min_frames:
                return True
        time.sleep(0.2)
    return False


def run_profile(version, profile, outdir, warmup, measure):
    host = VERSIONS[version]
    spec = PROFILES[profile]
    d = outdir / version / profile
    d.mkdir(parents=True)
    stats = d / "stats.csv"
    feed = d / "feed.txt"
    ledger = d / "window-ledger.jsonl"
    collection_name = f"F05{version}{profile}{uuid.uuid4().hex[:6]}"
    collection = write_collection(host, collection_name, spec["filter"])

    env = {k: v for k, v in os.environ.items() if not k.startswith("YX_")}
    env.update(YX_F05_ISOLATED="1", YX_F05_STATS=str(stats),
               YX_F05_PROFILE=("preview" if spec["preview"] else ("filter" if spec["filter"] else "bypass")),
               YX_F05_EFFECT=str(EFFECT), YX_F05_OUT=str(d), YX_F05_FEED=str(feed))

    window = None
    if spec["preview"]:
        feed.write_text("", encoding="utf-8")
        window = subprocess.Popen(
            [str(WINDOW), "--feed", str(feed), "--ledger", str(ledger),
             "--screenshot", str(d / "window.bmp"), "--title", f"F05 {version}{profile}",
             "--max-seconds", str(warmup + measure + 120), "--capture-after", "1"],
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
        "probe_sha256": sha(PROBE), "window_sha256": sha(WINDOW) if WINDOW.exists() else None,
        "collection_sha256": sha(collection), "effect_sha256": sha(EFFECT),
    }, indent=2), encoding="utf-8")
    try:
        time.sleep(warmup + measure)
    finally:
        obs.terminate()
        try:
            obs.wait(timeout=30)
        except subprocess.TimeoutExpired:
            obs.kill()
            obs.wait()
        if window is not None:
            try:
                window.wait(timeout=30)
            except subprocess.TimeoutExpired:
                window.kill()
                window.wait()
    (d / "done.json").write_text(json.dumps({
        "elapsed_s": time.time() - started, "obs_exit": obs.returncode,
        "window_exit": window.returncode if window else None,
    }), encoding="utf-8")
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--versions", default="30")
    ap.add_argument("--profiles", default="A,B,C")
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--measure", type=int, default=600)
    a = ap.parse_args()
    assert a.run.isalnum()
    out = PRIVATE / f"f05-perf-{a.run}"
    out.mkdir(exist_ok=False)
    for version in a.versions.split(","):
        if version not in VERSIONS:
            raise SystemExit("bad version " + version)
        deploy(version)
        ensure_profile(VERSIONS[version])
        for profile in a.profiles.split(","):
            started = time.time()
            d = run_profile(version, profile, out, a.warmup, a.measure)
            print(f"{version}/{profile}: {time.time()-started:.0f}s -> {d}", flush=True)
    print("done", out, flush=True)


if __name__ == "__main__":
    main()
