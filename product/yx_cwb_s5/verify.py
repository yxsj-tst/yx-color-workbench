"""Verify delivery backup packages before restore."""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass

from yx_cwb_s2.grade_state import validate_grade_state

from .manifest import schema_supported, validate_manifest
from .package import sha256_hex
from .protocol import ProtocolError, require


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    reason: str
    manifest: dict | None = None
    grades: dict[str, dict] | None = None


def _read_zip(package_bytes: bytes) -> dict[str, bytes]:
    require(isinstance(package_bytes, (bytes, bytearray)), "package_bytes must be bytes")
    try:
        with zipfile.ZipFile(io.BytesIO(package_bytes), mode="r") as zf:
            names = zf.namelist()
            require("manifest.json" in names, "missing manifest.json")
            require("integrity/files.sha256" in names, "missing integrity/files.sha256")
            return {name: zf.read(name) for name in names}
    except zipfile.BadZipFile as exc:
        raise ProtocolError("invalid zip package") from exc


def _parse_integrity(blob: bytes) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in blob.decode("utf-8").splitlines():
        if not line.strip():
            continue
        digest, path = line.split("  ", 1)
        require(len(digest) == 64, "integrity digest length")
        mapping[path] = digest
    return mapping


def verify_delivery_backup(*, package_bytes: bytes, sidecar_text: str) -> VerifyResult:
    try:
        package_digest = sha256_hex(package_bytes)
        lines = [ln for ln in sidecar_text.splitlines() if ln.strip()]
        require(len(lines) == 1, "sidecar must be one line")
        side_digest, _name = lines[0].split("  ", 1)
        if side_digest != package_digest:
            return VerifyResult(ok=False, reason="external_hash_mismatch")

        members = _read_zip(package_bytes)
        integrity = _parse_integrity(members["integrity/files.sha256"])
        # Integrity file lists every other member.
        expected_paths = set(members) - {"integrity/files.sha256"}
        if set(integrity) != expected_paths:
            return VerifyResult(ok=False, reason="integrity_mismatch")
        for path, digest in integrity.items():
            if sha256_hex(members[path]) != digest:
                return VerifyResult(ok=False, reason="integrity_mismatch")

        manifest = validate_manifest(json.loads(members["manifest.json"].decode("utf-8")))
        if not schema_supported(manifest):
            return VerifyResult(ok=False, reason="future_schema", manifest=manifest)

        grades: dict[str, dict] = {}
        for binding in manifest["bindings"]:
            fid = binding["filter_instance_id"]
            path = f"grade/{fid}.json"
            if path not in members:
                return VerifyResult(ok=False, reason="missing_grade", manifest=manifest)
            grades[fid] = validate_grade_state(json.loads(members[path].decode("utf-8")))

        for resource in manifest["resources"]:
            path = f"resources/{resource['sha256']}"
            if resource["required"] and path not in members:
                return VerifyResult(ok=False, reason="missing_required_resource", manifest=manifest)
            if path in members and sha256_hex(members[path]) != resource["sha256"]:
                return VerifyResult(ok=False, reason="resource_hash_mismatch", manifest=manifest)

        return VerifyResult(ok=True, reason="ok", manifest=manifest, grades=grades)
    except (ProtocolError, json.JSONDecodeError, UnicodeDecodeError, ValueError, KeyError):
        return VerifyResult(ok=False, reason="invalid_package")
