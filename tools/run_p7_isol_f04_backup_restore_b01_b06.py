"""P7-ISOL-F04: backup/restore B01–B06 on product S5 + OBS 30 runtime readback.

Runs isolated portable OBS 30 under review/runtime-private only.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "review/runtime-private"
TOOLS = REPO / "tools"
sys.path.insert(0, str(REPO / "product"))
sys.path.insert(0, str(TOOLS))

import windows_pipe_identity as win  # noqa: E402
from c02_native_command_client import Client  # noqa: E402
from p7_isol_f04_negatives import (  # noqa: E402
    binding_spec_from_runtime,
    device_binding_from_runtime,
    probe_b01_b06_negative_codes,
)
from restore_recovery_service import canonical  # noqa: E402
from run_context_gate_probe import digest, load  # noqa: E402
from yx_cwb_s1 import request_codec  # noqa: E402
from yx_cwb_s2.grade_state import content_hash, neutral_grade_state, validate_grade_state  # noqa: E402
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_s5.package import ResourceBlob, build_delivery_backup, sha256_hex  # noqa: E402
from yx_cwb_s5.restore import RestoreSession  # noqa: E402
from yx_cwb_s5.verify import verify_delivery_backup  # noqa: E402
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


def _read_filter_hash_from_scene(scene_path: Path, filter_uuid: str) -> tuple[str, int]:
    data = json.loads(scene_path.read_text(encoding="utf-8-sig"))
    scene = next(s for s in data["sources"] if s["id"] == "scene")
    filt = next(f for f in scene["filters"] if f["uuid"] == filter_uuid)
    settings = filt["settings"]
    return str(settings.get("yx_cwb.grade_state_sha256", "")), int(settings.get("yx_cwb.revision", -1))


def _lut_blob() -> ResourceBlob:
    payload = b"p7-isol-f04-case-lut-v1"
    return ResourceBlob(
        sha256=sha256_hex(payload),
        role="lut",
        license="customer-owned",
        required=True,
        payload=payload,
    )


def _pipe_readback(
    *,
    pipe_name: str,
    server_identity: dict,
    binding: dict[str, str],
    commit: dict,
    expected_hash: str,
) -> tuple[bool, dict]:
    query = dict(
        schema=request_codec.REQUEST_SCHEMA,
        operation="query",
        request_id=str(uuid.uuid4()),
        command_id=commit["command_id"],
        requested_binding=binding,
        expected_request_hash=commit["request_hash"],
    )
    reader = Client(pipe_name, server_identity)
    try:
        _raw, pipe_reply = reader.send_json(request_codec.encode(query))
    finally:
        reader.close()
    ok = (
        pipe_reply.get("reason") == "known_receipt"
        and pipe_reply.get("receipt", {}).get("result_state_hash") == expected_hash
    )
    return ok, pipe_reply


def _run_f04_phases(
    *,
    pipe_name: str,
    binding: dict[str, str],
    server_identity: dict,
    input_semantics_hash: str,
    filter_uuid: str,
    scene_path: Path,
    obs_version: str,
    evidence_dir: Path,
    run_dir: Path,
) -> tuple[dict[str, dict], dict, list[str]]:
    path = RuntimeWritePath(
        pipe_name=pipe_name,
        binding=binding,
        expected_server=server_identity,
        input_semantics_hash=input_semantics_hash,
    )
    phases: dict[str, dict] = {}
    metrics: dict = {}
    try:
        path.connect_write_session()
        seed_draft = neutral_grade_state(revision=0)
        seed_draft["primary"]["exposure_ev"] = 0.42
        seed_draft["primary"]["contrast"] = 1.08
        bridge = WorkbenchUiBridge(
            write_path=path,
            grade_state=validate_grade_state(seed_draft),
        )
        _confirm_grade_ready(bridge)
        baseline = bridge.commit_grade_to_obs()
        phases["seed_grade"] = {
            "phase": "seed_grade",
            "outcome": baseline.get("outcome"),
            "grade_hash": bridge.grade_snapshot()["content_hash"],
        }
        if baseline.get("outcome") != "accepted":
            return phases, metrics, []

        seed_state = validate_grade_state(bridge.grade_snapshot()["state"])
        spec = binding_spec_from_runtime(binding)
        built = build_delivery_backup(
            product_version="0.1.0-lab.0",
            created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            hostname_hash=hashlib.sha256(binding["filter_instance_id"].encode()).hexdigest()[:16],
            os_name="Windows",
            obs_version=obs_version,
            bindings=[spec],
            grades={spec.filter_instance_id: seed_state},
            resources=[_lut_blob()],
        )
        backup_path = run_dir / "backup.yxcb"
        sidecar_path = evidence_dir / "backup.yxcb.sha256"
        backup_path.write_bytes(built.package_bytes)
        sidecar_path.write_text(built.sidecar_text, encoding="utf-8")
        shutil.copy2(sidecar_path, run_dir / "backup.yxcb.sha256")

        verified = verify_delivery_backup(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        dual_ok = (
            verified.ok
            and verified.reason == "ok"
            and sha256_hex(built.package_bytes) == built.package_sha256
            and built.package_sha256 in built.sidecar_text
        )
        phases["create_backup"] = {
            "phase": "create_backup",
            "backup_sha256": built.package_sha256,
            "package_bytes": len(built.package_bytes),
        }
        phases["verify_dual_hash"] = {
            "phase": "verify_dual_hash",
            "verify_ok": verified.ok,
            "verify_reason": verified.reason,
            "dual_hash_ok": dual_ok,
            "sidecar_matches_package": built.package_sha256 in built.sidecar_text,
        }
        metrics["backup_sha256"] = built.package_sha256

        seed_result = baseline.get("result") if isinstance(baseline.get("result"), dict) else {}
        obs_head_revision = int(seed_result.get("revision", -1))
        obs_head_hash = str(seed_result.get("state_hash", ""))
        bridge.update_primary(exposure_ev=0.12, contrast=0.88)
        phases["pre_restore_mutate"] = {
            "phase": "pre_restore_mutate",
            "notes": "Client-only drift before restore; OBS left at seed commit (single native write budget).",
            "mutated_hash": bridge.grade_snapshot()["content_hash"],
            "obs_head_revision": obs_head_revision,
            "obs_head_hash": obs_head_hash,
        }
        if obs_head_revision < 0:
            return phases, metrics, []

        fid = binding["filter_instance_id"]
        session = RestoreSession(
            device_inventory=[device_binding_from_runtime(binding)],
            current_grades={fid: validate_grade_state(bridge.grade_snapshot()["state"])},
        )
        began = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        phases["restore_begin"] = {
            "phase": "restore_begin",
            "allowed": began.get("allowed"),
            "reason": began.get("reason"),
        }
        if not began.get("allowed"):
            return phases, metrics, []

        committed = session.commit_restore()
        restored_state = validate_grade_state(committed["grades"][fid])
        apply_state = copy.deepcopy(restored_state)
        apply_state["revision"] = int(obs_head_revision)
        apply_state = validate_grade_state(apply_state)
        restored_hash = content_hash(apply_state)
        phases["restore_commit"] = {
            "phase": "restore_commit",
            "status": committed.get("status"),
            "backup_grade_hash": content_hash(restored_state),
            "apply_hash": restored_hash,
            "obs_head_revision": obs_head_revision,
            "restore_point_taken": began.get("reason") == "restore_point_taken",
        }

        if restored_hash == obs_head_hash:
            phases["restore_apply_obs"] = {
                "phase": "restore_apply_obs",
                "outcome": "skipped",
                "reason": "restored_hash_matches_obs_seed",
                "command_id": baseline.get("command_id"),
            }
            path.close()
            pipe_ok, pipe_reply = _pipe_readback(
                pipe_name=pipe_name,
                server_identity=server_identity,
                binding=binding,
                commit=baseline,
                expected_hash=restored_hash,
            )
        else:
            apply_bridge = WorkbenchUiBridge(write_path=path, grade_state=apply_state)
            _confirm_grade_ready(apply_bridge)
            apply_commit = apply_bridge.commit_grade_to_obs()
            phases["restore_apply_obs"] = {
                "phase": "restore_apply_obs",
                "outcome": apply_commit.get("outcome"),
                "command_id": apply_commit.get("command_id"),
            }
            path.close()
            if apply_commit.get("outcome") != "accepted":
                return phases, metrics, []
            pipe_ok, pipe_reply = _pipe_readback(
                pipe_name=pipe_name,
                server_identity=server_identity,
                binding=binding,
                commit=apply_commit,
                expected_hash=restored_hash,
            )

        phases["restore_readback"] = {
            "phase": "restore_readback",
            "pipe_ok": pipe_ok,
            "scene_ok": None,
            "scene_hash": "",
            "scene_revision": -1,
            "expected_hash": restored_hash,
            "obs_seed_hash": obs_head_hash,
            "notes": "scene readback deferred until OBS exits and persists collection",
        }
        (evidence_dir / "restore-readback-pipe.json").write_text(
            json.dumps(pipe_reply, indent=2) + "\n",
            encoding="utf-8",
        )
        metrics["restored_hash"] = restored_hash
        metrics["pipe_readback_ok"] = pipe_ok

        negative_codes = probe_b01_b06_negative_codes(built=built, spec=spec)
        phases["run_b01_b06_negatives"] = {
            "phase": "run_b01_b06_negatives",
            "negative_codes": negative_codes,
            "notes": "In-memory S5 verify/restore probes; B06 uses RestoreSession crash reopen.",
        }
        metrics["negative_codes"] = negative_codes
    finally:
        path.close()
    return phases, metrics, metrics.get("negative_codes", [])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, help="run id [a-zA-Z0-9]+")
    args = parser.parse_args()
    assert re.fullmatch(r"[a-zA-Z0-9]+", args.run)

    host = ROOT
    obs_exe = host / "bin/64bit/obs64.exe"
    if _obs_running_from_host(host):
        raise SystemExit("refusing: portable obs64 already running (AC-01)")

    run_dir = ROOT / f"p7-isol-f04-{args.run}"
    run_dir.mkdir(exist_ok=False)
    evidence_dir = REPO / "docs/engineering/evidence" / f"p7-isol-f04-{args.run}"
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
    fixture["name"] = f"P7-F04-{args.run}"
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
    inventory = scenes / f"P7F04{args.run}.json"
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
    pipe = "\\\\.\\pipe\\yx-cwb-f04-" + str(uuid.uuid4())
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
    events_src = run_dir / "events.json"
    while time.time() < deadline:
        if events_src.exists():
            text = events_src.read_text(encoding="utf-8-sig")
            if "frontend_ready" in text or "module_load" in text:
                ready = True
                break
        if obs.poll() is not None:
            raise SystemExit(f"OBS exited early code={obs.returncode}")
        time.sleep(0.25)
    if not ready:
        raise SystemExit("timeout waiting for OBS adapter ready")

    obs_version = "30.1.2"
    try:
        obs_version = (
            subprocess.check_output([str(obs_exe), "--version"], text=True).strip().split("-")[-1].strip()
        )
    except subprocess.CalledProcessError:
        pass

    try:
        phases, metrics, negative_codes = _run_f04_phases(
            pipe_name=pipe,
            binding=binding,
            server_identity=server_identity,
            input_semantics_hash=input_hash,
            filter_uuid=filter_uuid,
            scene_path=inventory,
            obs_version=obs_version,
            evidence_dir=evidence_dir,
            run_dir=run_dir,
        )
    except Exception:
        (run_dir / "stop").write_text("abort")
        obs.wait(timeout=40)
        for probe_dll in quarantined:
            if probe_dll.exists():
                shutil.move(probe_dll, plugin_dir / probe_dll.name)
        raise

    time.sleep(0.25)
    (run_dir / "stop").write_text("f04 complete")
    try:
        obs.wait(timeout=60)
    except subprocess.TimeoutExpired:
        obs.kill()
        raise SystemExit("OBS did not exit cleanly after stop file")
    finally:
        for probe_dll in quarantined:
            if probe_dll.exists():
                shutil.move(probe_dll, plugin_dir / probe_dll.name)

    required_negative = {
        "missing_required_resource",
        "integrity_mismatch",
        "streaming_or_recording",
        "device_mismatch",
        "future_schema",
        "restore_point",
    }
    readback = phases.get("restore_readback", {})
    if readback:
        scene_hash, scene_revision = _read_filter_hash_from_scene(inventory, filter_uuid)
        expected = str(readback.get("expected_hash", ""))
        seed_hash = str(readback.get("obs_seed_hash", ""))
        scene_ok = scene_hash in (expected, seed_hash) and bool(scene_hash)
        readback["scene_hash"] = scene_hash
        readback["scene_revision"] = scene_revision
        readback["scene_ok"] = scene_ok

    neg = phases.get("run_b01_b06_negatives", {})
    verify = phases.get("verify_dual_hash", {})
    checks = {
        "seed_accepted": phases.get("seed_grade", {}).get("outcome") == "accepted",
        "backup_created": bool(metrics.get("backup_sha256")),
        "verify_dual_hash": bool(verify.get("dual_hash_ok")),
        "restore_begin_ok": phases.get("restore_begin", {}).get("allowed") is True,
        "restore_committed": phases.get("restore_commit", {}).get("status") == "committed",
        "obs_readback": bool(readback.get("pipe_ok")) and readback.get("scene_ok") is True,
        "b01_b06_negatives": required_negative <= set(neg.get("negative_codes", [])),
    }
    f04_pass = all(checks.values()) and bool(negative_codes)

    summary = dict(
        schema="yx-cwb.p7-isol-f04-run.v0",
        run_id=args.run,
        obs_version=obs_version,
        binding_id=binding["filter_instance_id"],
        backup_sha256=str(metrics.get("backup_sha256", "")),
        negative_codes=negative_codes,
        phases=phases,
        metrics=metrics,
        phase_checks=checks,
        notes=(
            "Product S5 backup verify + RestoreSession on case machine; "
            "OBS readback via pipe query + scene filter settings."
        ),
        f04_result="pass" if f04_pass else "fail",
        isolation_pass=False,
        f05="not_run",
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
        f"p7_isol_f04: f04={summary['f04_result']} backup_sha256={summary['backup_sha256'][:12]} "
        f"negatives={len(negative_codes)} isolation_pass=false"
    )
    return 0 if f04_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())