"""Trim tool guard: keeps required Qt files, removes only listed extras."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import trim_preview_bundle as trim  # noqa: E402


class TrimBundleTests(unittest.TestCase):
    def _bundle(self, directory: Path) -> Path:
        dist = directory / "dist"
        internal = dist / "_internal"
        required = [
            "PySide6/QtCore.pyd",
            "PySide6/QtGui.pyd",
            "PySide6/QtWidgets.pyd",
            "PySide6/Qt6Core.dll",
            "PySide6/Qt6Gui.dll",
            "PySide6/Qt6Widgets.dll",
            "PySide6/plugins/platforms/qwindows.dll",
            "PySide6/plugins/platforms/qoffscreen.dll",
        ]
        for relative in required:
            path = internal / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        extra = internal / "PySide6/Qt6Quick.dll"
        extra.write_bytes(b"y" * 100)
        plugin = internal / "PySide6/plugins/tls/qschannelbackend.dll"
        plugin.parent.mkdir(parents=True, exist_ok=True)
        plugin.write_bytes(b"z" * 50)
        return dist

    def test_removes_unused_and_keeps_required(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = self._bundle(Path(directory))
            result = trim.trim(dist)
            self.assertEqual(result["saved_bytes"], 150)
            internal = dist / "_internal"
            self.assertFalse((internal / "PySide6/Qt6Quick.dll").exists())
            self.assertFalse((internal / "PySide6/plugins/tls").exists())
            self.assertTrue((internal / "PySide6/QtWidgets.pyd").exists())
            self.assertTrue((internal / "PySide6/plugins/platforms/qwindows.dll").exists())

    def test_refuses_bundle_without_required_files(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory) / "dist"
            (dist / "_internal").mkdir(parents=True)
            with self.assertRaises(SystemExit):
                trim.trim(dist)


if __name__ == "__main__":
    unittest.main()
