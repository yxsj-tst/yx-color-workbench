"""Build in-memory .yxcb ZIP + external sha256 sidecar text."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass

from yx_cwb_s2.grade_state import validate_grade_state

from .manifest import FORMAT, FORMAT_VERSION, validate_manifest
from .protocol import ProtocolError, as_bool, as_str, require


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ResourceBlob:
    sha256: str
    role: str
    license: str
    required: bool
    payload: bytes

    def __post_init__(self) -> None:
        digest = sha256_hex(self.payload)
        if digest != self.sha256:
            raise ProtocolError("resource payload sha256 mismatch")


@dataclass(frozen=True)
class BindingSpec:
    filter_instance_id: str
    source_uuid: str
    obs_context_id: str
    install_id: str
    display_name: str


@dataclass(frozen=True)
class BuiltBackup:
    package_bytes: bytes
    sidecar_text: str
    package_sha256: str
    manifest: dict


def _canonical_json(obj: object) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")


def build_delivery_backup(
    *,
    product_version: str,
    created_at_utc: str,
    hostname_hash: str,
    os_name: str,
    obs_version: str,
    bindings: list[BindingSpec],
    grades: dict[str, dict],
    resources: list[ResourceBlob],
    streaming: bool = False,
    recording: bool = False,
    schema_versions: dict | None = None,
    migrations: list | None = None,
) -> BuiltBackup:
    if as_bool(streaming, label="streaming") or as_bool(recording, label="recording"):
        raise ProtocolError("cannot create backup while streaming or recording")
    require(len(bindings) >= 1, "at least one binding required")
    require(set(grades.keys()) == {b.filter_instance_id for b in bindings}, "grades must match bindings")

    for fid, state in grades.items():
        validate_grade_state(state)

    resource_index = [
        {
            "path": f"resources/{item.sha256}",
            "sha256": item.sha256,
            "role": item.role,
            "license": item.license,
            "size": len(item.payload),
        }
        for item in resources
    ]
    manifest = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "product_version": as_str(product_version, label="product_version"),
        "schema_versions": schema_versions
        or {"grade_state": 0, "binding": 0},
        "created_at_utc": as_str(created_at_utc, label="created_at_utc"),
        "device_summary": {
            "hostname_hash": as_str(hostname_hash, label="hostname_hash"),
            "os": as_str(os_name, label="os_name"),
            "obs_version": as_str(obs_version, label="obs_version"),
        },
        "bindings": [
            {
                "filter_instance_id": b.filter_instance_id,
                "source_uuid": b.source_uuid,
                "obs_context_id": b.obs_context_id,
                "install_id": b.install_id,
                "display_name": b.display_name,
            }
            for b in bindings
        ],
        "resources": [
            {
                "sha256": item.sha256,
                "role": item.role,
                "license": item.license,
                "required": item.required,
            }
            for item in resources
        ],
        "compat": {
            "min_product_version": "0.0.0",
            "max_product_version": None,
            "migrations": list(migrations or []),
        },
        "flags": {"includes_service_notes": False, "customer_safe": True},
    }
    validate_manifest(manifest)

    members: dict[str, bytes] = {
        "manifest.json": _canonical_json(manifest),
        "resources/index.json": _canonical_json(resource_index),
    }
    for fid, state in grades.items():
        members[f"grade/{fid}.json"] = _canonical_json(validate_grade_state(state))
    for item in resources:
        members[f"resources/{item.sha256}"] = item.payload

    # integrity covers every member except itself.
    integrity_lines = [f"{sha256_hex(blob)}  {path}" for path, blob in sorted(members.items())]
    members["integrity/files.sha256"] = ("\n".join(integrity_lines) + "\n").encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, blob in sorted(members.items()):
            zf.writestr(path, blob)
    package_bytes = buf.getvalue()
    digest = sha256_hex(package_bytes)
    sidecar = f"{digest}  backup.yxcb\n"
    return BuiltBackup(
        package_bytes=package_bytes,
        sidecar_text=sidecar,
        package_sha256=digest,
        manifest=manifest,
    )
