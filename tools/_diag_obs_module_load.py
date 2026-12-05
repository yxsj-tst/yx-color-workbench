"""Diagnose whether portable OBS loads F04 and/or S4P modules under isolation env."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO / "review/runtime-private"
HOST = PRIVATE
EXE = HOST / "bin/64bit/obs64.exe"


def deploy(name: str, src: Path) -> Path:
    dst = HOST / "obs-plugins/64bit" / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def main() -> int:
    out = PRIVATE / f"obs-load-diag-{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    f04_feed = out / "f04-feed.txt"
    s4p_feed = out / "s4p-feed.txt"
    f04_feed.write_text("", encoding="utf-8")
    s4p_feed.write_text("", encoding="utf-8")
    control = out / "f04-control.txt"
    control.write_text("", encoding="utf-8")

    deploy("f04-native-preview.dll", PRIVATE / "f04-native-preview.dll")
    deploy("s4p-obs-shared-producer.dll", PRIVATE / "s4p-obs-shared-producer.dll")

    env = {k: v for k, v in os.environ.items() if not k.startswith("YX_")}
    env.update(
        YX_F04_ISOLATED="1",
        YX_F04_CONTROL=str(control),
        YX_F04_FEED=str(f04_feed),
        YX_F04_OUT=str(out),
        YX_S4P_ISOLATED="1",
        YX_S4P_FEED=str(s4p_feed),
        YX_S4P_OUT=str(out),
    )
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 1  # normal so we can see dialogs
    obs = subprocess.Popen(
        [
            str(EXE),
            "--portable",
            "--multi",
            "--disable-updater",
            "--disable-shutdown-check",
            "--disable-missing-files-check",
            "--profile",
            "P4",
        ],
        cwd=str(EXE.parent),
        env=env,
        startupinfo=si,
    )
    (out / "pid.txt").write_text(str(obs.pid), encoding="utf-8")
    print("started", obs.pid, "out", out)
    for i in range(30):
        time.sleep(1)
        f04 = f04_feed.read_text(encoding="utf-8", errors="replace")
        s4p = s4p_feed.read_text(encoding="utf-8", errors="replace")
        print(i, "poll", obs.poll(), "f04", repr(f04[:60]), "s4p", repr(s4p[:60]))
        if "module_ready" in f04 or "module_ready" in s4p:
            break
    logs = sorted((HOST / "config/obs-studio/logs").glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if logs:
        newest = logs[0]
        print("newest_log", newest.name, newest.stat().st_mtime)
        text = newest.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            low = line.lower()
            if "s4p" in low or "f04" in low or "failed to initialize" in low or "failed to load module" in low:
                print(line)
    if obs.poll() is None:
        obs.terminate()
        try:
            obs.wait(timeout=20)
        except Exception:
            obs.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
