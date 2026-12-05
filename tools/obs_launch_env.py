"""Build a process environment safe for portable OBS under Cursor/agent shells.

Cursor may set QT_QPA_PLATFORM=offscreen, which makes obs64 show
"no Qt platform plugin could be initialized" and never load modules.
"""

from __future__ import annotations

import os
from pathlib import Path


def scrub_and_bind_obs_qt(exe_dir: Path, base: dict[str, str] | None = None) -> dict[str, str]:
    src = os.environ if base is None else base
    env = {
        k: v
        for k, v in src.items()
        if not k.startswith(("YX_", "QT_", "QML_", "QSG_"))
    }
    exe_dir = Path(exe_dir)
    env["QT_PLUGIN_PATH"] = str(exe_dir)
    platforms = exe_dir / "platforms"
    if platforms.is_dir():
        env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(platforms)
    # Prefer native windows plugin; never inherit offscreen.
    env["QT_QPA_PLATFORM"] = "windows"
    return env
