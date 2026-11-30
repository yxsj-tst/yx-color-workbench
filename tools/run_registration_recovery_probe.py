"""Fault-inject only disposable portable OBS hosts, then verify recovery writes stay blocked.

Self-TerminateProcess(77) is the recovery-test default. ExitProcess remains an
explicit diagnostic option. Never terminates or connects to an existing OBS.
Every case preserves its before/after evidence.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import ctypes
import time

from run_context_gate_probe import ROOT, digest, load


CASES = {
    "checkpoint": ("checkpoint", None),
    "registry": ("registry", None),
    "save_requested": ("save_requested", None),
    "collection_saved": ("collection_saved", None),
    "corrupt_registry": ("collection_saved", "registry"),
    "missing_checkpoint": ("collection_saved", "missing_checkpoint"),
    "tampered_checkpoint": ("collection_saved", "tamper_checkpoint"),
    "identity_divergence": ("collection_saved", "identity"),
}


def context(payload: dict) -> str:
    return payload["modules"]["yx_p4_context"]["obs_context_id"]


def run_host(host: Path, name: str, env: dict) -> int:
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    command = [str(host / "bin/64bit/obs64.exe"), "--portable", "--multi", "--disable-updater",
               "--disable-shutdown-check", "--disable-missing-files-check", "--profile", "P4", "--collection", name]
    if env.get("YX_P4_DEBUG_LAUNCH") == "1" and env.get("YX_P4_INTERRUPT_AT"):
        assert host == ROOT / "obs-33.0.3", "debug launcher currently supports isolated OBS 33 only"
        command = [str(ROOT / "trace-isolated-obs.exe"),
                   str(Path(env["YX_P4_EVENT_LOG"]).with_suffix(".debug.txt")), name, "33"]
        assert env.get("YX_P4_EXIT_OBSERVE") != "1", "wrapper PID is not the OBS PID"
    process = subprocess.Popen(command, cwd=host / "bin/64bit", env=env, startupinfo=startup,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    code = process.wait(timeout=45)
    if env.get("YX_P4_EXIT_OBSERVE") == "1":
        deployed = (host / "obs-plugins/64bit/p4-context-probe.dll" if host == ROOT
                    else host / "plugins/p4-context-probe/p4-context-probe.dll")
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong,
                                      ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
        kernel.CreateFileW.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        observations = []
        for delay in (0, 2):
            time.sleep(delay)
            handle = kernel.CreateFileW(str(deployed), 0x80000000, 0, None, 3, 0, None)
            error = ctypes.get_last_error() if handle == ctypes.c_void_p(-1).value else 0
            if not error:
                kernel.CloseHandle(handle)
            command = (f"$p=Get-Process -Id {process.pid} -ErrorAction SilentlyContinue; "
                       "if($p){[pscustomobject]@{present=$true;threads=$p.Threads.Count;"
                       "has_exited=$p.HasExited}|ConvertTo-Json -Compress}else{'{\"present\":false}'}")
            state = subprocess.check_output(["powershell", "-NoProfile", "-Command", command], text=True)
            child_command = (
                f"$items=@(Get-CimInstance Win32_Process -Filter 'ParentProcessId={process.pid}' | "
                "ForEach-Object {$p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; "
                "[pscustomobject]@{pid=$_.ProcessId;path=$_.ExecutablePath;"
                "command=$_.CommandLine;threads=$p.Threads.Count}}); ConvertTo-Json -InputObject $items -Compress")
            children = subprocess.check_output(["powershell", "-NoProfile", "-Command", child_command], text=True)
            observations.append({"seconds_after_wait": delay, "pid_state": json.loads(state),
                                 "direct_children": json.loads(children),
                                 "dll_exclusive_read_winerror": error})
        artifact = Path(env["YX_P4_EVENT_LOG"]).with_suffix(".exit.json")
        artifact.write_text(json.dumps({"pid": process.pid, "exit_code": code,
                            "mode": env.get("YX_P4_INTERRUPT_MODE", "exitprocess"),
                            "observations": observations}, indent=2), encoding="utf-8")
        print(f"exit_observation: pid={process.pid}, code={code}, observations={json.dumps(observations)}", flush=True)
    return code


def run_case(version: str, run: str, case: str) -> dict:
    phase, tamper = CASES[case]
    host = ROOT if version == "30" else ROOT / "obs-33.0.3"
    assert host.resolve().is_relative_to(ROOT.resolve())
    scenes = host / "config/obs-studio/basic/scenes"
    case_dir = ROOT / f"recovery-{version}-{run}-{case}"
    case_dir.mkdir(exist_ok=False)
    existing = {p: digest(p) for p in scenes.glob("*.json")}
    deployed = (host / "obs-plugins/64bit/p4-context-probe.dll" if version == "30"
                else host / "plugins/p4-context-probe/p4-context-probe.dll")
    # Do not rewrite an identical module between cases. Windows may retain an
    # image mapping briefly after the fault-injected process has returned.
    if not deployed.exists() or digest(deployed) != digest(ROOT / "p4-context-probe.dll"):
        shutil.copy2(ROOT / "p4-context-probe.dll", deployed)
    name = f"P4-Recovery-{run}-{case}"
    active = scenes / f"P4Recovery{run}{case}.json"
    if active.exists():
        raise FileExistsError(active)
    fixture = load(ROOT / f"gui-{version}-imported-snapshot.json")
    fixture["name"] = name
    active.write_text(json.dumps(fixture), encoding="utf-8")
    original_bytes = active.read_bytes()
    checkpoint = case_dir / "checkpoint.json"
    registry = case_dir / "registration.json"
    env = dict(os.environ)
    for key in ("YX_P4_AUTO_TASKS", "YX_P4_AUTO_EXIT", "YX_P4_SHOW_UI", "YX_P4_RECOVERY_SCENARIO"):
        env.pop(key, None)
    env.update({"YX_P4_ISOLATED": "1", "YX_P4_GATE_SCENARIO": "1",
                "YX_P4_INTERRUPT_AT": phase, "YX_P4_EVENT_LOG": str(case_dir / "interrupted.tsv"),
                "YX_P4_SCENES": str(scenes), "YX_P4_ACTIVE_FILE": str(active),
                "YX_P4_CHECKPOINT": str(checkpoint), "YX_P4_REGISTRY": str(registry)})
    exit_code = run_host(host, name, env)
    assert exit_code == 77, f"expected injected exit 77, got {exit_code}"
    interrupted = (case_dir / "interrupted.tsv").read_text(encoding="utf-8-sig")
    assert f"\tfault_injection\t{phase}\t" in interrupted
    assert "\tmodule_unload\t" not in interrupted, "fault run used normal shutdown"
    assert "\twrite_applied\t" not in interrupted
    assert checkpoint.read_bytes() == original_bytes
    active_before_recovery = active.read_bytes()
    (case_dir / "collection-before-recovery.json").write_bytes(active_before_recovery)
    old = context(fixture)
    if phase == "checkpoint":
        assert not registry.exists() and context(load(active)) == old
        expected_status = "checkpoint_only_no_registration"
    else:
        entry = load(registry)
        assert entry["previous_context"] == old and entry["new_context"] != old
        assert entry["checkpoint_sha256"] == digest(checkpoint)
        assert context(load(active)) in (old, entry["new_context"])
        if phase == "registry":
            assert context(load(active)) == old
        if phase == "collection_saved":
            assert context(load(active)) == entry["new_context"]
        expected_status = ("registration_pending_collection" if context(load(active)) == old
                           else "registration_saved_unconfirmed")
    if registry.exists():
        shutil.copy2(registry, case_dir / "registration-before-tamper.json")
    if tamper == "registry":
        registry.write_bytes(b"{ invalid-json")
        expected_status = "registration_corrupt"
    elif tamper == "missing_checkpoint":
        checkpoint.rename(case_dir / "checkpoint-held.json")
        expected_status = "checkpoint_missing_or_invalid"
    elif tamper == "tamper_checkpoint":
        shutil.copy2(checkpoint, case_dir / "checkpoint-before-tamper.json")
        checkpoint.write_bytes(checkpoint.read_bytes() + b"\n")
        expected_status = "checkpoint_integrity_mismatch"
    elif tamper == "identity":
        entry = load(registry)
        entry["new_context"] = "different-unrelated-context"
        registry.write_text(json.dumps(entry), encoding="utf-8")
        expected_status = "identity_divergence"
    protected = {p: digest(p) for p in (checkpoint, registry) if p.exists()}
    env.pop("YX_P4_GATE_SCENARIO", None)
    env.pop("YX_P4_INTERRUPT_AT", None)
    env["YX_P4_RECOVERY_SCENARIO"] = "1"
    env["YX_P4_EVENT_LOG"] = str(case_dir / "recovery.tsv")
    assert run_host(host, name, env) == 0
    recovered = (case_dir / "recovery.tsv").read_text(encoding="utf-8-sig")
    assert f"\trecovery_status\t{expected_status}\t" in recovered
    assert "\trecovery_summary\tpassed=5 failed=0 applied=0\t" in recovered
    assert "\tmodule_unload\t" in recovered
    assert "\twrite_applied\t" not in recovered
    after = load(active)
    before = json.loads(active_before_recovery.decode("utf-8-sig"))
    assert context(after) == context(before), "recovery auto-changed context"
    assert after["sources"] == before["sources"], "recovery changed source state"
    assert all(p.exists() and digest(p) == sha for p, sha in protected.items()), "recovery rewrote evidence"
    assert all(p.exists() and digest(p) == sha for p, sha in existing.items()), "other collection changed"
    result = {"version": version, "case": case, "injected_exit": exit_code,
              "interrupt_mode": env.get("YX_P4_INTERRUPT_MODE", "exitprocess"),
              "debug_launch": env.get("YX_P4_DEBUG_LAUNCH") == "1",
              "status": expected_status, "recovery_checks": 5, "applied_writes": 0,
              "source_state_preserved": True, "context_preserved": True,
              "evidence_preserved": True, "other_collections_preserved": True,
              "dll_sha256": digest(deployed), "interrupted_trace_sha256": digest(case_dir / "interrupted.tsv"),
              "recovery_trace_sha256": digest(case_dir / "recovery.tsv")}
    (case_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"recovery_case: obs={version}, case={case}, status={expected_status}, checks=5/5, writes=0", flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["30", "33"], required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--case", choices=["all", *CASES], default="all")
    parser.add_argument("--interrupt-mode", choices=["exitprocess", "terminate"], default="terminate")
    parser.add_argument("--observe-exit", action="store_true")
    parser.add_argument("--debug-launch", action="store_true")
    args = parser.parse_args()
    if args.debug_launch and (args.version != "33" or args.observe_exit):
        parser.error("--debug-launch requires OBS 33 and cannot combine with --observe-exit")
    for key in ("YX_P4_DEBUG_LAUNCH", "YX_P4_EXIT_OBSERVE"):
        os.environ.pop(key, None)
    if args.debug_launch:
        os.environ["YX_P4_DEBUG_LAUNCH"] = "1"
    os.environ["YX_P4_INTERRUPT_MODE"] = args.interrupt_mode
    if args.observe_exit:
        os.environ["YX_P4_EXIT_OBSERVE"] = "1"
    if not re.fullmatch(r"[a-zA-Z0-9]+", args.run):
        raise ValueError("run label must be alphanumeric")
    selected = list(CASES) if args.case == "all" else [args.case]
    results = [run_case(args.version, args.run, case) for case in selected]
    summary = {"version": args.version, "cases_passed": len(results),
               "recovery_checks_passed": 5 * len(results), "applied_writes": 0, "results": results}
    destination = ROOT / f"recovery-{args.version}-{args.run}-{args.case}-summary.json"
    if destination.exists():
        raise FileExistsError(destination)
    destination.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"recovery_summary: obs={args.version}, cases={len(results)}, checks={5 * len(results)}, writes=0", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
