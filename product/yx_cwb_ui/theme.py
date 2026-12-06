"""Product theme for the workbench preview app. Presentation only."""

from __future__ import annotations

from PySide6.QtGui import QFont

FONT_FAMILIES = ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "sans-serif")
FONT_POINT_SIZE = 10

STYLESHEET = """
QWidget {
    background: #1b1c1f;
    color: #e8eaed;
    font-size: 13px;
}
QMainWindow, #workbenchRoot {
    background: #17181b;
}
QLabel#appTitle {
    font-size: 22px;
    font-weight: 600;
    color: #f5f6f7;
}
QLabel#appSubtitle {
    color: #8f959d;
    font-size: 12px;
}
QLabel#regionASummary {
    color: #c9cdd3;
    font-size: 12px;
    padding: 2px 4px;
}
QLabel#regionTitle {
    color: #c9cdd3;
    font-weight: 600;
}
QGroupBox {
    border: 1px solid #2c2f36;
    border-radius: 10px;
    margin-top: 14px;
    padding: 10px 10px 8px 10px;
    background: #1d1f23;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #c9cdd3;
    background: #17181b;
}
QListWidget {
    background: #202226;
    border: 1px solid #2c2f36;
    border-radius: 8px;
    padding: 4px;
    outline: 0;
}
QListWidget::item {
    padding: 7px 9px;
    border-radius: 5px;
}
QListWidget::item:selected {
    background: #2f6feb;
    color: #ffffff;
    border-left: 3px solid #8ab4ff;
}
QPushButton {
    background: #2a2d33;
    border: 1px solid #3a3e46;
    border-radius: 6px;
    padding: 6px 12px;
    min-height: 18px;
}
QPushButton:hover {
    background: #343841;
}
QPushButton:pressed {
    background: #22252a;
}
QPushButton#btnGradePreviewLoad,
QPushButton#btnGradeCommit {
    background: #2f6feb;
    border-color: #2f6feb;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#btnGradePreviewLoad:hover,
QPushButton#btnGradeCommit:hover {
    background: #3b7bf5;
}
QPushButton#btnGradePreviewExport {
    background: #2a2d33;
}
QComboBox, QDoubleSpinBox {
    background: #202226;
    border: 1px solid #3a3e46;
    border-radius: 5px;
    padding: 4px 8px;
    min-height: 18px;
}
QComboBox::drop-down {
    border: 0;
}
QCheckBox {
    spacing: 6px;
}
QGroupBox#sessionBox QCheckBox {
    background: #202226;
    border: 1px solid #343841;
    border-radius: 10px;
    padding: 3px 9px;
}
QGroupBox#sessionBox QCheckBox:hover {
    border-color: #4a4f57;
}
QGroupBox#sessionBox QCheckBox:checked {
    background: #1f3355;
    border-color: #2f6feb;
}
QLabel#gradePreviewImage {
    background: #121316;
    border: 1px solid #2c2f36;
    border-radius: 8px;
    color: #7f858c;
    padding: 6px;
}
QLabel#gradePreviewStatus, QLabel#statusHint {
    color: #9aa0a6;
}
QLabel#gradeHash, QLabel#gradeObsNote, QLabel#regionEFooter, QLabel#claimsLabel {
    color: #7f858c;
    font-size: 11px;
}
QScrollArea {
    border: 0;
}
"""
