"""Read-only mapped-image inspection of exact-path disposable OBS processes."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import re
import subprocess

from run_context_gate_probe import ROOT


class MBI(c.Structure):
    _fields_ = [("BaseAddress", c.c_void_p), ("AllocationBase", c.c_void_p),
                ("AllocationProtect", w.DWORD), ("PartitionId", w.WORD),
                ("RegionSize", c.c_size_t), ("State", w.DWORD),
                ("Protect", w.DWORD), ("Type", w.DWORD)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9]+", args.run):
        parser.error("run must be alphanumeric")
    directory = ROOT / f"dll-mappings-{args.run}"
    directory.mkdir(exist_ok=False)
    host = ROOT / "obs-33.0.3"
    target = host / "plugins/p4-context-probe/p4-context-probe.dll"
    exe = str(host / "bin/64bit/obs64.exe").replace("/", "\\").casefold()
    raw = subprocess.check_output(["powershell", "-NoProfile", "-Command",
        "$items=@(Get-CimInstance Win32_Process -Filter \"name='obs64.exe'\" | "
        "Select-Object ProcessId,ParentProcessId,ThreadCount,ExecutablePath); "
        "ConvertTo-Json -InputObject $items -Compress"], text=True)
    processes = [p for p in json.loads(raw) if p["ExecutablePath"]
                 and p["ExecutablePath"].casefold() == exe]
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.VirtualQueryEx.argtypes = [w.HANDLE, c.c_void_p, c.POINTER(MBI), c.c_size_t]
    kernel.VirtualQueryEx.restype = c.c_size_t
    kernel.K32GetMappedFileNameW.argtypes = [w.HANDLE, c.c_void_p, w.LPWSTR, w.DWORD]
    kernel.K32GetMappedFileNameW.restype = w.DWORD
    kernel.QueryDosDeviceW.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]
    device = c.create_unicode_buffer(32768)
    assert kernel.QueryDosDeviceW(target.drive, device, len(device))
    native_target = device.value + str(target)[len(target.drive):].replace("/", "\\")
    results = []
    for process in processes:
        item = dict(process, matching_regions=[], mapped_allocations=0, filename_errors=0)
        handle = kernel.OpenProcess(0x410, False, process["ProcessId"])
        if not handle:
            item["open_error"] = c.get_last_error()
        else:
            address = 0
            seen = set()
            try:
                while address < 0x7FFFFFFF0000:
                    region = MBI()
                    if not kernel.VirtualQueryEx(handle, address, c.byref(region), c.sizeof(region)):
                        item["query_end_error"] = c.get_last_error()
                        break
                    if region.Type in (0x1000000, 0x40000) and region.AllocationBase not in seen:
                        seen.add(region.AllocationBase)
                        item["mapped_allocations"] += 1
                        name = c.create_unicode_buffer(32768)
                        if kernel.K32GetMappedFileNameW(handle, region.AllocationBase, name, len(name)):
                            if name.value.casefold() == native_target.casefold():
                                item["matching_regions"].append({"base": hex(region.AllocationBase),
                                    "type": hex(region.Type), "native_path": name.value})
                        else:
                            item["filename_errors"] += 1
                    next_address = (region.BaseAddress or 0) + region.RegionSize
                    if next_address <= address:
                        raise RuntimeError("non-advancing memory region")
                    address = next_address
            finally:
                kernel.CloseHandle(handle)
        results.append(item)
        print(f"dll_mapping: pid={process['ProcessId']}, threads={process['ThreadCount']}, "
              f"matches={len(item['matching_regions'])}, open_error={item.get('open_error', 0)}, "
              f"mapped_allocations={item['mapped_allocations']}")
    (directory / "result.json").write_text(json.dumps({"target": str(target),
        "native_target": native_target, "results": results}, indent=2))
    print(f"mapped_processes={sum(bool(r['matching_regions']) for r in results)}/{len(results)}")


if __name__ == "__main__":
    main()
