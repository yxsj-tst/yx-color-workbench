"""Run the scratch frontend command gate in an isolated official OBS host.

Generates only test collections/evidence below review/runtime-private. Does not
connect to any already running OBS. Existing test artifacts are never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1] / "review/runtime-private"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["30", "33"], required=True)
    parser.add_argument("--run", required=True, help="Unique alphanumeric evidence label")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9]+", args.run):
        raise ValueError("run label must be alphanumeric")
    host = ROOT if args.version == "30" else ROOT / "obs-33.0.3"
    scenes = host / "config/obs-studio/basic/scenes"
    assert host.resolve().is_relative_to(ROOT.resolve()) and scenes.is_dir()
    run_dir = ROOT / f"gate-{args.version}-{args.run}"
    run_dir.mkdir(exist_ok=False)
    existing = {path: digest(path) for path in scenes.glob("*.json")}
    artifact = ROOT / "p4-context-probe.dll"
    deployment = (host / "obs-plugins/64bit/p4-context-probe.dll" if args.version == "30"
                  else host / "plugins/p4-context-probe/p4-context-probe.dll")
    if not deployment.exists() or digest(deployment) != digest(artifact):
        shutil.copy2(artifact, deployment)
    fixture = load(ROOT / f"gui-{args.version}-imported-snapshot.json")
    old_context = fixture["modules"]["yx_p4_context"]["obs_context_id"]
    name = f"P4-Gate-{args.run}"
    fixture["name"] = name
    active = scenes / f"P4Gate{args.run}.json"
    clone = scenes / f"P4Gate{args.run}Clone.json"
    if active.exists() or clone.exists():
        raise FileExistsError("test collection label already exists")
    active.write_text(json.dumps(fixture), encoding="utf-8")
    trace = run_dir / "events.tsv"
    checkpoint = run_dir / "pre-registration.json"
    registry = run_dir / "registration.json"
    env = dict(os.environ)
    for key in ("YX_P4_AUTO_TASKS", "YX_P4_AUTO_EXIT", "YX_P4_SHOW_UI"):
        env.pop(key, None)
    env.update({"YX_P4_ISOLATED": "1", "YX_P4_GATE_SCENARIO": "1",
                "YX_P4_EVENT_LOG": str(trace), "YX_P4_SCENES": str(scenes),
                "YX_P4_ACTIVE_FILE": str(active), "YX_P4_CHECKPOINT": str(checkpoint),
                "YX_P4_REGISTRY": str(registry), "YX_P4_INJECTED_CLONE": str(clone)})
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    command = [str(host / "bin/64bit/obs64.exe"), "--portable", "--multi", "--disable-updater",
               "--disable-shutdown-check", "--disable-missing-files-check", "--profile", "P4", "--collection", name]
    process = subprocess.Popen(command, cwd=host / "bin/64bit", env=env, startupinfo=startup,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"scratch_pid={process.pid}; obs={args.version}; evidence={run_dir.name}", flush=True)
    code = process.wait(timeout=45)
    if code:
        raise RuntimeError(f"scratch OBS exit={code}")
    lines = trace.read_text(encoding="utf-8-sig").splitlines()
    summary = [line for line in lines if "\tgate_summary\t" in line]
    assert len(summary) == 1 and "passed=16 failed=0 applied=1" in summary[0], "gate scenario failed"
    assert not any("\tgate_check_FAIL\t" in line for line in lines)
    assert "\tmodule_unload\t" in lines[-1], "normal module unload not observed"
    after = load(active)
    new_context = after["modules"]["yx_p4_context"]["obs_context_id"]
    assert new_context != old_context
    assert load(checkpoint) == fixture, "checkpoint differs from pre-registration fixture"
    assert load(registry)["binding_state"] == "bound_unconfirmed"
    assert load(registry)["new_context"] == new_context
    assert after["sources"][0]["settings"]["yx_p4_gate_probe_value"] == 11, "denied write changed final value"
    assert clone.is_file() and load(clone)["modules"]["yx_p4_context"]["obs_context_id"] == new_context
    assert all(path.is_file() and digest(path) == sha for path, sha in existing.items()), "pre-existing collection changed"
    result = {"version": args.version, "checks_passed": 16, "checks_failed": 0,
              "actual_writes_applied": 1, "final_value": 11, "late_denied_value": 22,
              "original_collections_unchanged": True, "normal_exit": True,
              "registered_state": "bound_unconfirmed", "old_context": old_context, "new_context": new_context,
              "dll_sha256": digest(artifact), "trace_sha256": digest(trace),
              "checkpoint_sha256": digest(checkpoint)}
    (run_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("P4_GATE_RESULT=" + json.dumps(result), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
