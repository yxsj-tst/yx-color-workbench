"""Diagnostic handle-table correlation; never closes or changes remote handles.

The extended NT handle-table layout is version-bound, not a product API. It is
validated against our own live handles before any ownership claim is emitted.
"""
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import os
import re

from run_context_gate_probe import ROOT, load


class Entry(c.Structure):
    _fields_ = [("Object", c.c_void_p), ("UniqueProcessId", c.c_size_t),
                ("HandleValue", c.c_size_t), ("GrantedAccess", w.DWORD),
                ("CreatorBackTraceIndex", w.WORD), ("ObjectTypeIndex", w.WORD),
                ("HandleAttributes", w.DWORD), ("Reserved", w.DWORD)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9]+", args.run):
        parser.error("run must be alphanumeric")
    directory = ROOT / f"process-handle-owners-{args.run}"
    directory.mkdir(exist_ok=False)
    evidence = load(ROOT / "dll-mappings-read1/result.json")
    targets = [p["ProcessId"] for p in evidence["results"] if p["matching_regions"]]
    kernel = c.WinDLL("kernel32", use_last_error=True)
    native = c.WinDLL("ntdll")
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.GetProcessId.argtypes = [w.HANDLE]
    kernel.GetProcessId.restype = w.DWORD
    kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
    native.NtQuerySystemInformation.argtypes = [w.ULONG, c.c_void_p, w.ULONG, c.POINTER(w.ULONG)]
    native.NtQuerySystemInformation.restype = c.c_long
    opened = {}
    result = {"observer_pid": os.getpid(), "targets": targets, "owners": [], "errors": []}
    try:
        for pid in targets:
            handle = kernel.OpenProcess(0x1000, False, pid)
            if not handle:
                result["errors"].append({"target": pid, "open_error": c.get_last_error()})
            else:
                assert kernel.GetProcessId(handle) == pid
                opened[handle] = pid
        size = 4 * 1024 * 1024
        while True:
            buffer = c.create_string_buffer(size)
            needed = w.ULONG()
            status = native.NtQuerySystemInformation(64, buffer, size, c.byref(needed))
            if status == 0:
                break
            if status != c.c_long(0xC0000004).value:
                raise RuntimeError(f"NtQuerySystemInformation status={status & 0xffffffff:08x}")
            size = max(size * 2, needed.value + 1024 * 1024)
            assert size <= 256 * 1024 * 1024
        count = c.c_size_t.from_buffer(buffer).value
        offset = 2 * c.sizeof(c.c_size_t)
        assert offset + count * c.sizeof(Entry) <= size
        entries = (Entry * count).from_buffer(buffer, offset)
        objects = {}
        for entry in entries:
            if entry.UniqueProcessId == os.getpid() and entry.HandleValue in opened:
                assert entry.Object, "kernel object identities unavailable: cannot correlate"
                objects[entry.Object] = opened[entry.HandleValue]
        assert len(objects) == len(opened) == len(targets), "own-handle layout/coverage validation failed"
        result["table_entries"] = count
        result["validated_targets"] = len(objects)
        for entry in entries:
            if entry.Object not in objects or entry.UniqueProcessId == os.getpid():
                continue
            owner = {"target_pid": objects[entry.Object], "owner_pid": entry.UniqueProcessId,
                     "handle": hex(entry.HandleValue), "access": hex(entry.GrantedAccess),
                     "object_type_index": entry.ObjectTypeIndex}
            # Metadata query only. No DuplicateHandle, no remote-close option.
            handle = kernel.OpenProcess(0x1000, False, entry.UniqueProcessId)
            if handle:
                try:
                    name = c.create_unicode_buffer(32768)
                    length = w.DWORD(len(name))
                    if kernel.QueryFullProcessImageNameW(handle, 0, name, c.byref(length)):
                        owner["owner_image"] = name.value
                    else:
                        owner["image_error"] = c.get_last_error()
                finally:
                    kernel.CloseHandle(handle)
            else:
                owner["owner_open_error"] = c.get_last_error()
            result["owners"].append(owner)
            print(f"process_handle: target={owner['target_pid']}, owner={owner['owner_pid']}, "
                  f"handle={owner['handle']}, image={owner.get('owner_image', '?')}")
        print(f"validated_targets={len(objects)}; external_process_handles={len(result['owners'])}")
    except Exception as exc:
        result["failure"] = str(exc)
        raise
    finally:
        for handle in opened:
            kernel.CloseHandle(handle)
        (directory / "result.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
