"""Synthesize B01–B06 negative verify/restore codes for P7-ISOL-F04 (no OBS)."""

from __future__ import annotations

import io
import json
import zipfile

from yx_cwb_s2.grade_state import neutral_grade_state
from yx_cwb_s5.package import BindingSpec, BuiltBackup, ResourceBlob, build_delivery_backup, sha256_hex
from yx_cwb_s5.restore import DeviceBinding, RestoreSession
from yx_cwb_s5.verify import verify_delivery_backup


def _lut(payload: bytes = b"p7-isol-f04-lut-v1") -> ResourceBlob:
    return ResourceBlob(
        sha256=sha256_hex(payload),
        role="lut",
        license="customer-owned",
        required=True,
        payload=payload,
    )


def probe_b01_b06_negative_codes(*, built: BuiltBackup, spec: BindingSpec) -> list[str]:
    """Return stable verify/restore reason codes exercised for B01–B06."""
    codes: list[str] = []
    fid = spec.filter_instance_id

    with zipfile.ZipFile(io.BytesIO(built.package_bytes), "r") as src:
        members = {
            name: src.read(name)
            for name in src.namelist()
            if name != "integrity/files.sha256"
            and not (name.startswith("resources/") and name != "resources/index.json")
        }
    lines = [f"{sha256_hex(blob)}  {path}" for path, blob in sorted(members.items())]
    members["integrity/files.sha256"] = ("\n".join(lines) + "\n").encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as dst:
        for path, blob in sorted(members.items()):
            dst.writestr(path, blob)
    package_b01 = buf.getvalue()
    sidecar_b01 = f"{sha256_hex(package_b01)}  backup.yxcb\n"
    r = verify_delivery_backup(package_bytes=package_b01, sidecar_text=sidecar_b01)
    codes.append(r.reason)

    with zipfile.ZipFile(io.BytesIO(built.package_bytes), "r") as src:
        buf2 = io.BytesIO()
        with zipfile.ZipFile(buf2, "w") as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if info.filename == f"grade/{fid}.json":
                    obj = json.loads(data.decode("utf-8"))
                    obj["revision"] = int(obj["revision"]) + 1
                    data = (json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode(
                        "utf-8"
                    )
                if info.filename == "integrity/files.sha256":
                    continue
                dst.writestr(info.filename, data)
            dst.writestr("integrity/files.sha256", src.read("integrity/files.sha256"))
        package_b02 = buf2.getvalue()
    sidecar_b02 = f"{sha256_hex(package_b02)}  backup.yxcb\n"
    r = verify_delivery_backup(package_bytes=package_b02, sidecar_text=sidecar_b02)
    codes.append(r.reason)

    inventory = DeviceBinding(fid, spec.source_uuid, spec.obs_context_id, spec.install_id)
    for kwargs in ({"streaming": True}, {"recording": True}):
        session = RestoreSession(
            device_inventory=[inventory],
            current_grades={fid: neutral_grade_state(revision=1)},
            **kwargs,
        )
        began = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        codes.append(began["reason"])

    mismatches = [
        DeviceBinding(fid, "other-source", spec.obs_context_id, spec.install_id),
        DeviceBinding(fid, spec.source_uuid, spec.obs_context_id, "other-install"),
        DeviceBinding(fid, spec.source_uuid, "other-ctx", spec.install_id),
        DeviceBinding("other-filter", spec.source_uuid, spec.obs_context_id, spec.install_id),
    ]
    for row in mismatches:
        session = RestoreSession(
            device_inventory=[row],
            current_grades={fid: neutral_grade_state(revision=1)},
        )
        began = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        codes.append(began["reason"])

    built_b05 = build_delivery_backup(
        product_version="0.1.0-lab.0",
        created_at_utc="2026-12-05T00:00:00Z",
        hostname_hash="f04neg",
        os_name="Windows",
        obs_version="30.0.0",
        bindings=[spec],
        grades={fid: neutral_grade_state(revision=3)},
        resources=[_lut()],
        schema_versions={"grade_state": 9, "binding": 0},
    )
    r = verify_delivery_backup(
        package_bytes=built_b05.package_bytes,
        sidecar_text=built_b05.sidecar_text,
    )
    codes.append(r.reason)

    session_b06 = RestoreSession(
        device_inventory=[inventory],
        current_grades={fid: neutral_grade_state(revision=1)},
    )
    session_b06.begin_restore(
        package_bytes=built.package_bytes,
        sidecar_text=built.sidecar_text,
    )
    session_b06.simulate_crash_during_apply(dirty_current=True)
    recovered = session_b06.reopen_after_crash()
    codes.append(str(recovered["reason"]))

    bad_sidecar = f"{'0' * 64}  backup.yxcb\n"
    r = verify_delivery_backup(package_bytes=built.package_bytes, sidecar_text=bad_sidecar)
    codes.append(r.reason)

    return sorted({c for c in codes if c})


def binding_spec_from_runtime(binding: dict[str, str], *, display_name: str = "P7-F04") -> BindingSpec:
    return BindingSpec(
        filter_instance_id=binding["filter_instance_id"],
        source_uuid=binding["obs_source_uuid"],
        obs_context_id=binding["obs_context_id"],
        install_id=binding["installation_id"],
        display_name=display_name,
    )


def device_binding_from_runtime(binding: dict[str, str]) -> DeviceBinding:
    return DeviceBinding(
        binding["filter_instance_id"],
        binding["obs_source_uuid"],
        binding["obs_context_id"],
        binding["installation_id"],
    )