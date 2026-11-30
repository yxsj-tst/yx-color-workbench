"""Throwaway x64 ctypes probe of public OBS 30 source/filter identity contracts.

Registers scratch source types in a separate process. No frames or GPU rendering.
The SourceInfo declaration mirrors the public OBS 30 SDK interface only; this
does not build or load a plugin DLL and is not a production implementation.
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
import uuid


class SourceInfo(c.Structure):
    _fields_ = [("id", c.c_char_p), ("type", c.c_int), ("output_flags", c.c_uint32)] + [
        (name, c.c_void_p) for name in (
            "get_name create destroy get_width get_height get_defaults get_properties update "
            "activate deactivate show hide video_tick video_render filter_video filter_audio "
            "enum_active_sources save load mouse_click mouse_move mouse_wheel focus key_click "
            "filter_remove type_data free_type_data audio_render enum_all_sources transition_start "
            "transition_stop get_defaults2 get_properties2 audio_mix"
        ).split()
    ] + [("icon_type", c.c_int)] + [(name, c.c_void_p) for name in (
        "media_play_pause media_restart media_stop media_next media_previous media_get_duration "
        "media_get_time media_set_time media_get_state"
    ).split()] + [("version", c.c_uint32), ("unversioned_id", c.c_char_p),
                 ("missing_files", c.c_void_p), ("video_get_color_space", c.c_void_p),
                 ("filter_add", c.c_void_p)]


def worker(bin_path: Path, phase: str, state: Path) -> None:
    directory = os.add_dll_directory(str(bin_path))
    obs = c.CDLL(str(bin_path / "obs.dll"))
    ptr, string = c.c_void_p, c.c_char_p

    def bind(name, result, *args):
        fn = getattr(obs, name)
        fn.restype, fn.argtypes = result, list(args)
        return fn

    start = bind("obs_startup", c.c_bool, string, string, ptr)
    stop = bind("obs_shutdown", None)
    version = bind("obs_get_version_string", string)
    register = bind("obs_register_source_s", None, c.POINTER(SourceInfo), c.c_size_t)
    create = bind("obs_source_create", ptr, string, string, ptr, ptr)
    release = bind("obs_source_release", None, ptr)
    add = bind("obs_source_filter_add", None, ptr, ptr)
    remove = bind("obs_source_filter_remove", None, ptr, ptr)
    copy_filter = bind("obs_source_copy_single_filter", None, ptr, ptr)
    duplicate = bind("obs_source_duplicate", ptr, ptr, string, c.c_bool)
    rename = bind("obs_source_set_name", None, ptr, string)
    get_uuid = bind("obs_source_get_uuid", string, ptr)
    get_filter = bind("obs_source_get_filter_by_name", ptr, ptr, string)
    save = bind("obs_save_source", ptr, ptr)
    load = bind("obs_load_source", ptr, ptr)
    to_json = bind("obs_data_get_json", string, ptr)
    from_json = bind("obs_data_create_from_json", ptr, string)
    data_release = bind("obs_data_release", None, ptr)
    get_string = bind("obs_data_get_string", string, ptr, string)
    set_string = bind("obs_data_set_string", None, ptr, string, string)

    callbacks = []
    callback_errors = []
    label = c.create_string_buffer(b"P4 scratch identity only")

    def callback(result, args, fn):
        cb = c.CFUNCTYPE(result, *args)(fn)
        callbacks.append(cb)
        return c.cast(cb, ptr).value

    def create_filter(settings, source):
        try:
            if not get_string(settings, b"p4_filter_instance_id"):
                set_string(settings, b"p4_filter_instance_id", str(uuid.uuid4()).encode())
        except Exception as error:
            callback_errors.append(str(error))
        return source

    infos = []
    for type_id, kind in ((b"p4_identity_input", 0), (b"p4_identity_filter", 1)):
        info = SourceInfo(id=type_id, type=kind, output_flags=9)  # VIDEO | CUSTOM_DRAW
        info.get_name = callback(ptr, [ptr], lambda _: c.addressof(label))
        creator = create_filter if kind == 1 else lambda settings, source: source
        info.create = callback(ptr, [ptr, ptr], creator)
        info.destroy = callback(None, [ptr], lambda _: None)
        info.get_width = callback(c.c_uint32, [ptr], lambda _: 16)
        info.get_height = callback(c.c_uint32, [ptr], lambda _: 16)
        info.video_render = callback(None, [ptr, ptr], lambda data, effect: None)
        infos.append(info)

    def snapshot(source):
        data = save(source)
        try:
            return json.loads(to_json(data))
        finally:
            data_release(data)

    def filter_ids(snapshot_data):
        return [item["settings"]["p4_filter_instance_id"]
                for item in snapshot_data.get("filters", [])]

    owned = []
    if not start(b"en-US", None, None):
        raise RuntimeError("startup failed")
    try:
        for info in infos:
            register(c.byref(info), c.sizeof(info))
        if phase == "create":
            source = create(b"p4_identity_input", b"P4 scratch input", None, None)
            if not source:
                raise RuntimeError("input creation failed")
            owned.append(source)
            initial = create(b"p4_identity_filter", b"P4 filter", None, None)
            if not initial:
                raise RuntimeError("filter creation failed")
            owned.append(initial)
            add(source, initial)
            before = snapshot(source)
            initial_id = filter_ids(before)[0]
            rename(initial, b"P4 renamed filter")
            saved = snapshot(source)
            state.write_text(json.dumps(saved), encoding="utf-8")

            copied = duplicate(source, b"P4 duplicated input", False)
            if not copied:
                raise RuntimeError("duplicate creation failed")
            owned.append(copied)
            copied_ids = filter_ids(snapshot(copied))
            copy_filter(source, initial)
            same_source_ids = filter_ids(snapshot(source))
            duplicate_id_conflict = len(set(same_source_ids)) < len(same_source_ids)

            # Remove the copied filter and original, then genuinely recreate it.
            copied_name = next(item["name"] for item in snapshot(source)["filters"]
                               if item["name"] != "P4 renamed filter")
            copied_filter = get_filter(source, copied_name.encode())
            try:
                remove(source, copied_filter)
            finally:
                release(copied_filter)
            remove(source, initial)
            recreated = create(b"p4_identity_filter", b"P4 renamed filter", None, None)
            owned.append(recreated)
            add(source, recreated)
            recreated_id = filter_ids(snapshot(source))[0]
            result = {
                "source_uuid": get_uuid(source).decode(), "filter_id": initial_id,
                "rename_preserves_filter_id": filter_ids(saved) == [initial_id],
                "duplicate_source_has_new_uuid": get_uuid(source) != get_uuid(copied),
                "duplicate_source_copies_filter_setting": copied_ids == [initial_id],
                "same_source_filter_count": len(same_source_ids),
                "same_source_duplicate_id_conflict": duplicate_id_conflict,
                "conflict_requires_write_block": len(same_source_ids) != 1 or duplicate_id_conflict,
                "recreated_filter_has_new_id": recreated_id != initial_id,
            }
        else:
            data = from_json(state.read_bytes())
            try:
                source = load(data)
            finally:
                data_release(data)
            if not source:
                raise RuntimeError("load failed")
            owned.append(source)
            saved = snapshot(source)
            result = {"source_uuid": get_uuid(source).decode(), "filter_id": filter_ids(saved)[0]}
        if callback_errors:
            raise RuntimeError(callback_errors)
        result["runtime_version"] = version().decode()
        print("P4_FILTER_RESULT=" + json.dumps(result), flush=True)
    finally:
        for source in reversed(owned):
            release(source)
        stop()
        directory.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obs-bin", type=Path, required=True)
    parser.add_argument("--phase", choices=["create", "load"])
    parser.add_argument("--state", type=Path)
    args = parser.parse_args()
    if args.phase:
        worker(args.obs_bin.resolve(), args.phase, args.state)
        return 0
    results = []
    with tempfile.TemporaryDirectory(prefix="yx-p4-filter-") as temp:
        for phase in ("create", "load"):
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--obs-bin",
                       str(args.obs_bin.resolve()), "--phase", phase, "--state", str(Path(temp) / "state.json")]
            run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=30)
            print(f"phase={phase}, exit_code={run.returncode}")
            print(run.stdout, end="")
            print(run.stderr, end="")
            if run.returncode or any(line.startswith("error:") for line in
                                     (run.stdout + "\n" + run.stderr).splitlines()):
                return 1
            line = next(line for line in run.stdout.splitlines() if line.startswith("P4_FILTER_RESULT="))
            results.append(json.loads(line.removeprefix("P4_FILTER_RESULT=")))
    first, loaded = results
    persisted = first["source_uuid"] == loaded["source_uuid"] and first["filter_id"] == loaded["filter_id"]
    print(f"cross_process_filter_identity_preserved={str(persisted).lower()}")
    checks = [value for key, value in first.items() if key not in
              {"source_uuid", "filter_id", "same_source_filter_count", "runtime_version"}]
    print("rendering=untested; product_plugin_dll=untested; frontend_restart=untested")
    return 0 if persisted and all(value is True for value in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
