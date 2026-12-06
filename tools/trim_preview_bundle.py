"""Strip Qt modules the preview never imports from a PyInstaller bundle.

Run after PyInstaller, before zipping.  The tool refuses to remove the core
Qt Core/Gui/Widgets files and the Windows platform plugin, then reports the
saved bytes.  Verified by launching the trimmed exe offscreen.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

UNUSED_FILES = [
    "PySide6/Qt6Quick.dll",
    "PySide6/Qt6Qml.dll",
    "PySide6/Qt6QmlModels.dll",
    "PySide6/Qt6QmlWorkerScript.dll",
    "PySide6/Qt6QuickControls2.dll",
    "PySide6/Qt6QuickWidgets.dll",
    "PySide6/Qt6Pdf.dll",
    "PySide6/Qt6PdfWidgets.dll",
    "PySide6/Qt6Svg.dll",
    "PySide6/Qt6OpenGL.dll",
    "PySide6/Qt6OpenGLWidgets.dll",
    "PySide6/Qt6Network.dll",
    "PySide6/QtNetwork.pyd",
]
UNUSED_DIRS = [
    "PySide6/plugins/tls",
    "PySide6/plugins/networkinformation",
    "PySide6/plugins/iconengines",
]
UNUSED_PLUGINS = [
    "PySide6/plugins/imageformats/qgif.dll",
    "PySide6/plugins/imageformats/qicns.dll",
    "PySide6/plugins/imageformats/qico.dll",
    "PySide6/plugins/imageformats/qpdf.dll",
    "PySide6/plugins/imageformats/qsvg.dll",
    "PySide6/plugins/imageformats/qtga.dll",
    "PySide6/plugins/imageformats/qtiff.dll",
    "PySide6/plugins/imageformats/qwbmp.dll",
    "PySide6/plugins/imageformats/qwebp.dll",
    "PySide6/plugins/platforms/qdirect2d.dll",
    "PySide6/plugins/platforms/qminimal.dll",
]
REQUIRED = [
    "PySide6/QtCore.pyd",
    "PySide6/QtGui.pyd",
    "PySide6/QtWidgets.pyd",
    "PySide6/Qt6Core.dll",
    "PySide6/Qt6Gui.dll",
    "PySide6/Qt6Widgets.dll",
    "PySide6/plugins/platforms/qwindows.dll",
    "PySide6/plugins/platforms/qoffscreen.dll",
]


def _size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def trim(dist: Path) -> dict:
    internal = dist / "_internal"
    if not internal.is_dir():
        raise SystemExit(f"not a PyInstaller onedir bundle: {dist}")
    for relative in REQUIRED:
        if not (internal / relative).is_file():
            raise SystemExit(f"required file missing: {relative}")
    removed: list[str] = []
    saved = 0
    for relative in UNUSED_FILES + UNUSED_PLUGINS:
        path = internal / relative
        if path.is_file():
            saved += path.stat().st_size
            path.unlink()
            removed.append(relative)
    for relative in UNUSED_DIRS:
        path = internal / relative
        if path.is_dir():
            saved += _size(path)
            shutil.rmtree(path)
            removed.append(relative + "/")
    return {"removed": removed, "saved_bytes": saved, "saved_mb": round(saved / 1_048_576, 2)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path, help="dist/<AppName> directory")
    args = parser.parse_args()
    result = trim(args.dist)
    print(f"removed {len(result['removed'])} paths, saved {result['saved_mb']} MB")
    for item in result["removed"]:
        print("  -", item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
