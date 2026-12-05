"""P7-ISOL-F02: disconnect/reconnect write gate on product bridge + runtime path.

Runs isolated portable OBS 30 under review/runtime-private only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "review/runtime-private"
TOOLS = REPO / "tools"
sys.path.insert(0, str(REPO / "product"))
sys.path.insert(0, str(TOOLS))

import windows_pipe_identity as win  # noqa: E402
from restore_recovery_service import canonical  # noqa: E402
from run_context_gate_probe import digest, load  # noqa: E402
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.runtime_path import RuntimeWritePath  # noqa: E402


def _obs_running_from_host(host: Path) -> list[dict]:
    exe = (host / "bin/64bit/obs64.exe").resolve()
    raw = subprocess.check_output(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "ConvertTo-Json -InputObject @(Get-CimInstance Win32_Process -Filter "
            '"Name=\'obs64.exe\'" | Select-Object ProcessId,ExecutablePath) -Compress',
        ],
        text=True,
    )
    rows = json.loads(raw) if raw.strip() else []
    if isinstance(rows, dict):
        rows = [rows]
    return [r for r in rows if r.get("ExecutablePath") and Path(r["ExecutablePath"]).resolve() == exe]


def _confirm_grade_ready(bridge: WorkbenchUiBridge) -> None:
    bridge.set_connection(connected=True)
    bridge.set_target(confirmed=True)
    bridge.set_signal_confirmed(True)
    bridge.set_has_frame(True)
    bridge.select_stage(GRADE_STAGE_ID)


def _write_event_log_copy(*, src: Path, dest: Path) -> None:
    events: list[dict] = []
    for line in src.read_text(encoding="utf-8-sig").splitlines():
        text = line.strip()
        if text:
            events.append(json.loads(text))
    dest.write_text(
        json.dumps(
            {"schema": "yx-cwb.obs-event-log.v0", "source": src.name, "events": events},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _phase_result(*, label: str, commit: dict) -> dict:
    return {
        "phase": label,
        "outcome": commit.get("outcome"),
        "reason": commit.get("reason"),
        "write_gate": commit.get("write_gate"),
    }


def _run_f02_phases(
    *,
    pipe_name: str,
    binding: dict[str, str],
    server_identity: dict,
    input_semantics_hash: str,
) -> dict[str, dict]:
    path = RuntimeWritePath(
        pipe_name=pipe_name,
        binding=binding,
        expected_server=server_identity,
        input_semantics_hash=input_semantics_hash,
    )
    phases: dict[str, dict] = {}
    try:
        path.connect_write_session()
        bridge = WorkbenchUiBridge(write_path=path)
        _confirm_grade_ready(bridge)
        baseline = bridge.commit_grade_to_obs()
        phases["baseline_commit"] = _phase_result(label="baseline_commit", commit=baseline)
        if baseline.get("outcome") != "accepted":
            return phases

        # Phase 2: pipe close + shell disconnect → writes stop.
        path.close()
        bridge.set_connection(connected=False)
        disconnect_commit = bridge.commit_grade_to_obs()
        phases["disconnect_reject"] = _phase_result(
            label="disconnect_reject", commit=disconnect_commit
        )

        # Phase 3: reconnect without reconfirm → still blocked.
        path.connect_write_session()
        bridge.set_connection(connected=True)
        reconnect_commit = bridge.commit_grade_to_obs()
        phases["reconnect_without_confirm"] = _phase_result(
            label="reconnect_without_confirm", commit=reconnect_commit
        )

        # Phase 4: explicit reconfirm → accepted.
        _confirm_grade_ready(bridge)
        bridge.update_primary(exposure_ev=0.4)  # bump client revision to match OBS head (1)
        reconfirm_commit = bridge.commit_grade_to_obs()
        phases["reconnect_reconfirm"] = _phase_result(
            label="reconnect_reconfirm", commit=reconfirm_commit
        )

        # Phase 5: unconfirm target blocks until reconfirm.
        bridge.set_target(confirmed=False)
        unconfirm_commit = bridge.commit_grade_to_obs()
        phases["target_unconfirmed"] = _phase_result(
            label="target_unconfirmed", commit=unconfirm_commit
        )
    finally:
        path.close()
    return phases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, help="run id [a-zA-Z0-9]+")
    args = parser.parse_args()
    assert re.fullmatch(r"[a-zA-Z0-9]+", args.run)

    host = ROOT
    obs_exe = host / "bin/64bit/obs64.exe"
    if _obs_running_from_host(host):
        raise SystemExit("refusing: portable obs64 already running (AC-01)")

    run_dir = ROOT / f"p7-isol-f02-{args.run}"
    run_dir.mkdir(exist_ok=False)
    evidence_dir = REPO / "docs/engineering/evidence" / f"p7-isol-f02-{args.run}"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    dll_src = ROOT / "cwb-grade-command-gpu.dll"
    plugin_dir = host / "obs-plugins/64bit"
    dll_dst = plugin_dir / "cwb-grade-command-gpu.dll"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    if not dll_src.is_file():
        raise SystemExit(f"missing adapter dll (build first): {dll_src}")
    if not dll_dst.exists() or digest(dll_dst) != digest(dll_src):
        shutil.copy2(dll_src, dll_dst)
    quarantine = run_dir / "quarantined-plugins"
    quarantine.mkdir()
    quarantined: list[Path] = []
    for pattern in ("c02-*-gpu.dll", "f03-runtime-gpu.dll"):
        for probe_dll in plugin_dir.glob(pattern):
            if probe_dll.name == dll_dst.name:
                continue
            dest = quarantine / probe_dll.name
            shutil.move(probe_dll, dest)
            quarantined.append(dest)

    scenes = host / "config/obs-studio/basic/scenes"
    fixture = load(ROOT / "restore-30-r1/before.json")
    fixture["name"] = f"P7-F02-{args.run}"
    installation, context, source, product = (str(uuid.uuid4()) for _ in range(4))
    fixture["modules"] = {
        "yx_c02_context": dict(
            installation_id=installation,
            obs_context_id=context,
            opaque_fixture={"preserve": [{"label": "product", "number": 1}]},
        )
    }
    scene = next(s for s in fixture["sources"] if s["id"] == "scene")
    scene["uuid"] = source
    scene["settings"].update(custom_size=True, cx=17, cy=9, id_counter=1)
    input_uuid = str(uuid.uuid4())
    scene["settings"]["items"] = [
        dict(
            name="C02 Generated Input",
            source_uuid=input_uuid,
            id=1,
            visible=True,
            pos={"x": 0.0, "y": 0.0},
            scale={"x": 1.0, "y": 1.0},
            rot=0.0,
            align=5,
        )
    ]
    filter_uuid = str(uuid.uuid4())
    scene["filters"] = [
        dict(
            id="yx-cwb-grade-filter",
            versioned_id="yx-cwb-grade-filter",
            name="YX CWB grade filter",
            uuid=filter_uuid,
            enabled=True,
            settings={
                "p4_filter_instance_id": product,
                "yx_cwb.revision": 0,
                "yx_cwb.enable": False,
            },
        )
    ]
    fixture["sources"].insert(
        0,
        dict(
            id="c02-gpu-input",
            versioned_id="c02-gpu-input",
            name="C02 Generated Input",
            uuid=input_uuid,
            settings={},
            enabled=True,
        ),
    )
    inventory = scenes / f"P7F02{args.run}.json"
    assert not inventory.exists()
    inventory.write_text(json.dumps(fixture), encoding="utf-8")

    binding = dict(
        installation_id=installation,
        obs_context_id=context,
        obs_source_uuid=source,
        filter_instance_id=product,
    )
    for name, data in [
        ("installation.json", dict(installation_id=installation)),
        ("registry.json", dict(installation_id=installation, obs_context_id=context)),
        ("binding.json", binding),
    ]:
        (run_dir / name).write_text(json.dumps(data), encoding="utf-8")

    pixels = bytes(
        c
        for y in range(9)
        for x in range(17)
        for c in ((x * 13 + y * 7) % 256, (x * 3 + y * 29) % 256, (x * 19 + y * 11) % 256, 255)
    )
    (run_dir / "input.bin").write_bytes(pixels)
    pipe = "\\\\.\\pipe\\yx-cwb-f02-" + str(uuid.uuid4())
    input_hash = hashlib.sha256(
        canonical(
            dict(
                input_sha256=digest(run_dir / "input.bin"),
                input_effect=digest(TOOLS / "gpu_filter_identity.effect"),
                gain_effect=digest(TOOLS / "gpu_settings_gain.effect"),
                format="rgba8_srgb_17x9_opaque",
            )
        )
    ).hexdigest()
    policy = dict(
        expected_peer=win.process_identity(os.getpid()),
        grant_connection_ordinal=2,
        second_grant_connection_ordinal=4,
        input_semantics_hash=input_hash,
    )
    (run_dir / "policy.json").write_text(json.dumps(policy), encoding="utf-8")

    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("YX_P4_", "YX_C02C_", "YX_C02B_", "YX_C02S_", "YX_C02J_", "YX_C02P_"))
    }
    env.update(
        YX_C02S_PIPE=pipe,
        YX_C02S_POLICY=str(run_dir / "policy.json"),
        YX_C02S_STOP=str(run_dir / "stop"),
        YX_C02C_OUTPUT=str(run_dir),
        YX_C02C_PIXELS=str(run_dir / "input.bin"),
        YX_C02C_INPUT_EFFECT=str(TOOLS / "gpu_filter_identity.effect"),
        YX_C02C_GAIN_EFFECT=str(TOOLS / "gpu_settings_gain.effect"),
        YX_C02P_ISOLATED="1",
        YX_C02S_SCENES=str(scenes),
        YX_C02C_ACTIVE=str(inventory),
        YX_C02S_ANCHOR=str(run_dir / "installation.json"),
        YX_C02S_REGISTRY=str(run_dir / "registry.json"),
        YX_C02S_BINDING=str(run_dir / "binding.json"),
        YX_C02S_LOG=str(run_dir / "events.json"),
    )
    shutil.copy2(TOOLS / "gpu_filter_identity.effect", run_dir / "input.effect")
    shutil.copy2(TOOLS / "gpu_settings_gain.effect", run_dir / "gain.effect")
    env["YX_C02C_INPUT_EFFECT"] = str(run_dir / "input.effect")
    env["YX_C02C_GAIN_EFFECT"] = str(run_dir / "gain.effect")

    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    command = [
        str(obs_exe),
        "--portable",
        "--multi",
        "--disable-updater",
        "--disable-shutdown-check",
        "--disable-missing-files-check",
        "--profile",
        "P4",
        "--collection",
        fixture["name"],
    ]
    obs = subprocess.Popen(
        command,
        cwd=host / "bin/64bit",
        env=env,
        startupinfo=startup,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    server_identity = win.process_identity(obs.pid)
    (run_dir / "server.json").write_text(json.dumps(server_identity), encoding="utf-8")

    deadline = time.time() + 90
    ready = False
    while time.time() < deadline:
        if (run_dir / "events.json").exists():
            text = (run_dir / "events.json").read_text(encoding="utf-8-sig")
            if "frontend_ready" in text or "module_load" in text:
                ready = True
                break
        if obs.poll() is not None:
            raise SystemExit(f"OBS exited early code={obs.returncode}")
        time.sleep(0.25)
    if not ready:
        raise SystemExit("timeout waiting for OBS adapter ready")

    try:
        phases = _run_f02_phases(
            pipe_name=pipe,
            binding=binding,
            server_identity=server_identity,
            input_semantics_hash=input_hash,
        )
    except Exception:
        (run_dir / "stop").write_text("abort")
        obs.wait(timeout=40)
        for probe_dll in quarantined:
            if probe_dll.exists():
                shutil.move(probe_dll, plugin_dir / probe_dll.name)
        raise

    time.sleep(0.25)
    (run_dir / "stop").write_text("f02 complete")
    try:
        obs.wait(timeout=60)
    except subprocess.TimeoutExpired:
        obs.kill()
        raise SystemExit("OBS did not exit cleanly after stop file")
    finally:
        for probe_dll in quarantined:
            if probe_dll.exists():
                shutil.move(probe_dll, plugin_dir / probe_dll.name)

    events_src = run_dir / "events.json"
    events_rel = f"docs/engineering/evidence/p7-isol-f02-{args.run}/events.json"
    if events_src.is_file():
        _write_event_log_copy(src=events_src, dest=evidence_dir / "events.json")

    checks = {
        "baseline_accepted": phases.get("baseline_commit", {}).get("outcome") == "accepted",
        "disconnect_reject": (
            phases.get("disconnect_reject", {}).get("outcome") == "rejected"
            and phases.get("disconnect_reject", {}).get("reason") == "disconnected"
        ),
        "reconnect_without_confirm": (
            phases.get("reconnect_without_confirm", {}).get("outcome") == "rejected"
            and phases.get("reconnect_without_confirm", {}).get("reason") == "target_unconfirmed"
        ),
        "reconnect_reconfirm": phases.get("reconnect_reconfirm", {}).get("outcome") == "accepted",
        "target_unconfirmed": (
            phases.get("target_unconfirmed", {}).get("outcome") == "rejected"
            and phases.get("target_unconfirmed", {}).get("reason") == "target_unconfirmed"
        ),
    }
    f02_pass = all(checks.values())

    obs_version = "30.1.2"
    try:
        obs_version = (
            subprocess.check_output([str(obs_exe), "--version"], text=True).strip().split("-")[-1].strip()
        )
    except subprocess.CalledProcessError:
        pass

    summary = dict(
        schema="yx-cwb.p7-isol-f02-run.v0",
        run_id=args.run,
        obs_version=obs_version,
        binding_id=binding["filter_instance_id"],
        phases=phases,
        phase_checks=checks,
        f02_result="pass" if f02_pass else "fail",
        isolation_pass=False,
        f03_f05="not_run",
        event_log_ref=events_rel if events_src.is_file() else "",
        dll_sha256=digest(dll_src),
        obs_pid=obs.pid,
        obs_exit_code=obs.returncode,
    )
    summary_path = evidence_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(summary_path, run_dir / "summary.json")
    (evidence_dir / "phase-results.json").write_text(
        json.dumps(phases, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"p7_isol_f02: f02={summary['f02_result']} checks={checks} isolation_pass=false"
    )
    return 0 if f02_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())