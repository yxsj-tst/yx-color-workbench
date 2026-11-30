"""Actually overwrite only the two disposable probe DLLs with identical bytes."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from run_context_gate_probe import ROOT, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9]+", args.run):
        parser.error("run must be alphanumeric")
    directory = ROOT / f"dll-overwrite-{args.run}"
    directory.mkdir(exist_ok=False)
    state = subprocess.check_output([
        "powershell", "-NoProfile", "-Command",
        "$items=@(Get-CimInstance Win32_Process -Filter \"name='obs64.exe'\" | "
        "ForEach-Object {$p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; "
        "[pscustomobject]@{pid=$_.ProcessId;path=$_.ExecutablePath;threads=$p.Threads.Count}}); "
        "ConvertTo-Json -InputObject $items -Compress"], text=True)
    processes = json.loads(state)
    (directory / "processes-before.json").write_text(json.dumps(processes, indent=2))
    source = ROOT / "p4-context-probe.dll"
    source_hash = digest(source)
    results = []
    for version in ("30", "33"):
        host = ROOT if version == "30" else ROOT / "obs-33.0.3"
        executable = host / "bin/64bit/obs64.exe"
        target = (host / "obs-plugins/64bit/p4-context-probe.dll" if version == "30"
                  else host / "plugins/p4-context-probe/p4-context-probe.dll")
        assert target.resolve().is_relative_to(ROOT.resolve())
        assert not target.is_symlink() and not source.is_symlink()
        assert not any(p["path"] and Path(p["path"]).resolve() == executable.resolve()
                       and p["threads"] != 0 for p in processes), "active scratch OBS: do not overwrite"
        before = digest(target)
        assert before == source_hash, "only identical-content overwrite authorized by this probe"
        backup = directory / f"obs-{version}-before.dll"
        shutil.copy2(target, backup)
        assert digest(backup) == before
        error = None
        try:
            # Real deployment operation, including opening/truncating/writing the
            # actual destination. This is not a read-handle or sibling-file test.
            shutil.copy2(source, target)
        except OSError as exc:
            error = {"winerror": exc.winerror, "errno": exc.errno, "message": str(exc)}
        after = digest(target)
        result = {"version": version, "target": str(target), "before": before,
                  "after": after, "source_hash": source_hash, "error": error,
                  "overwrite_succeeded": error is None, "bytes_preserved": before == after}
        results.append(result)
        (directory / "result.json").write_text(json.dumps(results, indent=2))
        assert after == before, "target changed: preserve evidence and restore backup before further work"
        print(f"dll_overwrite: obs={version}, success={error is None}, "
              f"winerror={error['winerror'] if error else 0}, bytes_preserved={before == after}")
    return 0 if all(r["overwrite_succeeded"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
