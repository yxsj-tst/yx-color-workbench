"""QApplication bootstrap for the workbench UI."""

from __future__ import annotations

import os
import sys

from .bridge import WorkbenchUiBridge
from .protocol import PYSIDE6_VERSION, require


def ensure_offscreen_if_requested() -> None:
    """Honor QT_QPA_PLATFORM; default to offscreen when YX_CWB_UI_OFFSCREEN=1."""
    if os.environ.get("YX_CWB_UI_OFFSCREEN") == "1":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def create_app(argv: list[str] | None = None):
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from .theme import FONT_FAMILIES, FONT_POINT_SIZE, STYLESHEET

    ensure_offscreen_if_requested()
    args = list(sys.argv if argv is None else argv)
    app = QApplication.instance()
    if app is None:
        app = QApplication(args)
    require(app is not None, "QApplication missing")
    app.setApplicationName("YX Color Workbench")
    app.setApplicationVersion(PYSIDE6_VERSION)
    font = QFont(FONT_FAMILIES[0], FONT_POINT_SIZE)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)
    return app


def create_main_window(bridge: WorkbenchUiBridge | None = None):
    from .window import WorkbenchMainWindow

    return WorkbenchMainWindow(bridge=bridge)


def run(argv: list[str] | None = None) -> int:
    app = create_app(argv)
    window = create_main_window()
    window.show()
    return int(app.exec())
