"""Throwaway collection-context persistence/copy-boundary probe.

Uses scratch JSON + local file identity. Exercises libobs data roundtrip only,
not frontend save callbacks. No OBS user profile is read or written.
"""
from __future__ import annotations

import argparse
import ctypes as c
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid


def file_identity(path: Path) -> str:
    stat = path.stat()
    if not stat.st_ino:
        raise RuntimeError("filesystem does not provide usable file identity")
    return f"{stat.st_dev}:{stat.st_ino}"


def classify(path: Path, registry_path: Path, installation: str) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    metadata = payload.get("modules", {}).get("yx_p4_context", {})
    context = metadata.get("obs_context_id")
    if not context:
        return {"status": "unregistered_requires_technician", "write_allowed": False}
    if metadata.get("installation_id") != installation:
        return {"status": "installation_mismatch", "write_allowed": False}
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    entry = registry.get(context)
    if entry is None:
        return {"status": "unknown_context_requires_technician", "write_allowed": False}
    if entry["file_identity"] != file_identity(path):
        return {"status": "copied_or_replaced_requires_technician", "write_allowed": False}
    return {"status": "same_registered_context", "obs_context_id": context, "write_allowed": True}


def roundtrip(bin_path: Path, payload: dict, save_path: Path | None = None) -> tuple[dict, str]:
    directory = os.add_dll_directory(str(bin_path))
    obs = c.CDLL(str(bin_path / "obs.dll"))
    obs.obs_data_create_from_json.argtypes = [c.c_char_p]
    obs.obs_data_create_from_json.restype = c.c_void_p
    obs.obs_data_get_json.argtypes = [c.c_void_p]
    obs.obs_data_get_json.restype = c.c_char_p
    obs.obs_data_release.argtypes = [c.c_void_p]
    obs.obs_data_release.restype = None
    obs.obs_get_version_string.restype = c.c_char_p
    data = obs.obs_data_create_from_json(json.dumps(payload).encode())
    if not data:
        raise RuntimeError("libobs JSON parse failed")
    try:
        result = json.loads(obs.obs_data_get_json(data))
        version = obs.obs_get_version_string().decode()
        if save_path:
            obs.obs_data_save_json_safe.argtypes = [c.c_void_p, c.c_char_p, c.c_char_p, c.c_char_p]
            obs.obs_data_save_json_safe.restype = c.c_bool
            if not obs.obs_data_save_json_safe(data, str(save_path).encode(), b"tmp", b"bak"):
                raise RuntimeError("OBS safe save failed")
    finally:
        obs.obs_data_release(data)
        directory.close()
    return result, version


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obs-bin", type=Path)
    parser.add_argument("--inspect", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--installation")
    args = parser.parse_args()
    if args.inspect:
        print(json.dumps(classify(args.inspect, args.registry, args.installation)))
        return 0
    installation, context = str(uuid.uuid4()), str(uuid.uuid4())
    metadata = {"schema": "p4-context-v0", "installation_id": installation, "obs_context_id": context}
    payload = {"name": "P4 collection", "modules": {"yx_p4_context": metadata}, "sources": []}
    restored, version = roundtrip(args.obs_bin.resolve(), payload)
    checks = {"libobs_modules_roundtrip": restored["modules"]["yx_p4_context"] == metadata}
    with tempfile.TemporaryDirectory(prefix="yx-p4-context-") as temp:
        root = Path(temp)
        collection, registry = root / "collection.json", root / "registry.json"
        collection.write_text(json.dumps(restored), encoding="utf-8")
        registry.write_text(json.dumps({context: {"file_identity": file_identity(collection)}}), encoding="utf-8")

        def inspect(path: Path, expected: str, install: str = installation):
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--inspect", str(path),
                       "--registry", str(registry), "--installation", install]
            run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=10, check=True)
            result = json.loads(run.stdout)
            if result["status"] != expected:
                raise AssertionError({"expected": expected, "actual": result})
            if expected != "same_registered_context" and result["write_allowed"]:
                raise AssertionError("mismatch allowed write")
            return True

        checks["separate_process_registry_reload"] = inspect(collection, "same_registered_context")
        # A normal in-place save retains the file object and context metadata.
        restored["name"] = "P4 display rename"
        collection.write_text(json.dumps(restored), encoding="utf-8")
        checks["in_place_save_preserves_context"] = inspect(collection, "same_registered_context")
        renamed = root / "renamed.json"
        collection.rename(renamed)
        checks["file_rename_preserves_context"] = inspect(renamed, "same_registered_context")
        copied = root / "copied.json"
        shutil.copy2(renamed, copied)
        checks["byte_copy_is_not_exact_context"] = inspect(copied, "copied_or_replaced_requires_technician")
        checks["cross_installation_is_blocked"] = inspect(renamed, "installation_mismatch", "different-installation")
        missing = root / "missing.json"
        missing.write_text(json.dumps({"name": "P4", "sources": []}), encoding="utf-8")
        checks["missing_metadata_requires_enrolment"] = inspect(missing, "unregistered_requires_technician")
        foreign = root / "unknown.json"
        unknown = json.loads(json.dumps(restored))
        unknown["modules"]["yx_p4_context"]["obs_context_id"] = str(uuid.uuid4())
        foreign.write_text(json.dumps(unknown), encoding="utf-8")
        checks["unknown_context_requires_technician"] = inspect(foreign, "unknown_context_requires_technician")
        # Model safe-save tmp -> target replacement. Keep the old object alive
        # under another name so the filesystem cannot reuse its ID in this case.
        staged = root / "staged.json"
        staged.write_text(json.dumps(restored), encoding="utf-8")
        renamed.rename(root / "prior-object.json")
        staged.rename(renamed)
        checks["atomic_file_replacement_requires_review"] = inspect(renamed, "copied_or_replaced_requires_technician")
        actual = root / "actual-safe-save.json"
        roundtrip(args.obs_bin.resolve(), restored, actual)
        before_safe_save = file_identity(actual)
        registry.write_text(json.dumps({context: {"file_identity": before_safe_save}}), encoding="utf-8")
        roundtrip(args.obs_bin.resolve(), restored, actual)
        actual_status = classify(actual, registry, installation)["status"]
        checks["obs_safe_save_roundtrip_preserves_metadata"] = (
            json.loads(actual.read_text(encoding="utf-8-sig"))["modules"]["yx_p4_context"] == metadata)
        print("P4_SAFE_SAVE_RESULT=" + json.dumps({
            "file_identity_changed": before_safe_save != file_identity(actual),
            "registry_classification_after_real_obs_safe_save": actual_status,
        }))
    print("P4_CONTEXT_RESULT=" + json.dumps({"runtime_version": version, "checks": checks}))
    print("frontend_callbacks=untested; collection_gui_operations=untested; installation_registry_recovery=untested")
    print("finding=file_identity_alone_cannot_handle_obs_safe_save_without_reenrolment")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
