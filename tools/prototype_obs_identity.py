"""Throwaway P4 probe: isolated libobs source identity, no frontend connection.

Run: python -B tools/prototype_obs_identity.py --obs-bin <OBS bin/64bit>
Uses built-in scene sources only; product filters and collection identity untested.
"""
from __future__ import annotations

import argparse
import ctypes as c
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def worker(bin_path: Path, phase: str, state: Path) -> None:
    dll_dir = os.add_dll_directory(str(bin_path))
    obs = c.CDLL(str(bin_path / "obs.dll"))

    def bind(name, result, *args):
        fn = getattr(obs, name)
        fn.restype = result
        fn.argtypes = list(args)
        return fn

    ptr, string = c.c_void_p, c.c_char_p
    startup = bind("obs_startup", c.c_bool, string, string, ptr)
    shutdown = bind("obs_shutdown", None)
    runtime_version = bind("obs_get_version_string", string)
    create = bind("obs_scene_create", ptr, string)
    source_of = bind("obs_scene_get_source", ptr, ptr)
    release_scene = bind("obs_scene_release", None, ptr)
    # Newer libobs attaches public scenes to its main canvas. Detach our
    # scratch scenes before releasing our references and shutting down.
    detach_scene = (bind("obs_canvas_scene_remove", None, ptr)
                    if hasattr(obs, "obs_canvas_scene_remove") else None)
    scene_from_source = bind("obs_scene_from_source", ptr, ptr)

    def dispose_scene(scene):
        if detach_scene:
            detach_scene(scene)
        release_scene(scene)
    release_source = bind("obs_source_release", None, ptr)
    uuid = bind("obs_source_get_uuid", string, ptr)
    rename = bind("obs_source_set_name", None, ptr, string)
    lookup = bind("obs_get_source_by_uuid", ptr, string)
    add_item = bind("obs_scene_add", ptr, ptr, ptr)
    item_source = bind("obs_sceneitem_get_source", ptr, ptr)
    duplicate_scene = bind("obs_scene_duplicate", ptr, ptr, string, c.c_int)
    save = bind("obs_save_source", ptr, ptr)
    data_json = bind("obs_data_get_json", string, ptr)
    data_parse = bind("obs_data_create_from_json", ptr, string)
    data_release = bind("obs_data_release", None, ptr)
    load = bind("obs_load_source", ptr, ptr)
    if not startup(b"en-US", None, None):
        raise RuntimeError("obs_startup failed")
    try:
        if phase == "create":
            scene = create(b"P4 scratch source")
            if not scene:
                raise RuntimeError("scene creation failed")
            try:
                source = source_of(scene)
                before = uuid(source).decode()
                holders = [create(b"P4 reference A"), create(b"P4 reference B")]
                try:
                    refs = [add_item(holder, source) for holder in holders]
                    reference_ids = [uuid(item_source(item)).decode() for item in refs]
                finally:
                    for holder in holders:
                        dispose_scene(holder)
                found = lookup(before.encode())
                try:
                    found_id = uuid(found).decode() if found else None
                finally:
                    if found:
                        release_source(found)
                rename(source, b"P4 renamed source")
                after = uuid(source).decode()
                copy = duplicate_scene(scene, b"P4 independent duplicate", 1)
                if not copy:
                    raise RuntimeError("duplicate failed")
                try:
                    copied = uuid(source_of(copy)).decode()
                finally:
                    dispose_scene(copy)
                data = save(source)
                try:
                    state.write_bytes(data_json(data))
                finally:
                    data_release(data)
                result = {"original": before, "renamed": after, "duplicate": copied,
                          "rename_preserves_uuid": before == after,
                          "duplicate_has_new_uuid": before != copied,
                          "scene_references_preserve_uuid": all(value == before for value in reference_ids),
                          "uuid_lookup_matches": found_id == before}
            finally:
                dispose_scene(scene)
        else:
            data = data_parse(state.read_bytes())
            try:
                source = load(data)
                if not source:
                    raise RuntimeError("load failed")
                try:
                    result = {"loaded": uuid(source).decode()}
                finally:
                    if detach_scene:
                        detach_scene(scene_from_source(source))
                    release_source(source)
            finally:
                data_release(data)
        result["runtime_version"] = runtime_version().decode()
        print("P4_RESULT=" + json.dumps(result), flush=True)
    finally:
        shutdown()
        dll_dir.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obs-bin", required=True, type=Path)
    parser.add_argument("--phase", choices=["create", "load"])
    parser.add_argument("--state", type=Path)
    args = parser.parse_args()
    bin_path = args.obs_bin.resolve()
    if args.phase:
        worker(bin_path, args.phase, args.state)
        return 0
    with tempfile.TemporaryDirectory(prefix="yx-p4-identity-") as temp:
        results = []
        for phase in ("create", "load"):
            command = [sys.executable, "-B", str(Path(__file__).resolve()),
                       "--obs-bin", str(bin_path), "--phase", phase,
                       "--state", str(Path(temp) / "scratch-source.json")]
            run = subprocess.run(command, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=30)
            print(f"phase={phase}, exit_code={run.returncode}")
            print(run.stdout, end="")
            if run.stderr:
                print(run.stderr, file=sys.stderr, end="")
            if run.returncode or any(line.startswith("error:") for line in
                                     (run.stdout + "\n" + run.stderr).splitlines()):
                return 1
            line = next(line for line in run.stdout.splitlines() if line.startswith("P4_RESULT="))
            results.append(json.loads(line.removeprefix("P4_RESULT=")))
        first, loaded = results
        restored = first["original"] == loaded["loaded"]
        print(f"cross_process_save_load_preserves_uuid={str(restored).lower()}")
        print("product_filter_identity=untested; scene_collection_identity=untested; full_obs_restart=untested")
        checks = (restored, first["rename_preserves_uuid"], first["duplicate_has_new_uuid"],
                  first["scene_references_preserve_uuid"], first["uuid_lookup_matches"])
        return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
