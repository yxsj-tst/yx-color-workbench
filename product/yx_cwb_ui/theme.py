"""Product theme for the workbench preview app. Presentation only."""

from __future__ import annotations

from PySide6.QtGui import QFont

FONT_FAMILIES = ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "sans-serif")
FONT_POINT_SIZE = 10

STYLESHEET = """
QWidget {
    background: #0f1012;
    color: #e8eaed;
    font-size: 13px;
}
QMainWindow, #workbenchRoot {
    background: #0c0d0f;
}
QLabel#appTitle {
    font-size: 20px;
    font-weight: 600;
    color: #f0c674;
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
    border: 1px solid #26282e;
    border-radius: 10px;
    margin-top: 14px;
    padding: 10px 10px 8px 10px;
    background: #15161a;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #c9cdd3;
    background: #0f1012;
}
QListWidget {
    background: #16171b;
    border: 1px solid #26282e;
    border-radius: 8px;
    padding: 4px;
    outline: 0;
}
QListWidget::item {
    padding: 7px 9px;
    border-radius: 5px;
}
QListWidget::item:selected {
    background: #2a2317;
    color: #f0c674;
    border-left: 3px solid #d8a84e;
}
QPushButton {
    background: #202227;
    border: 1px solid #34363d;
    border-radius: 6px;
    padding: 6px 12px;
    min-height: 18px;
}
QPushButton:hover {
    background: #2a2c33;
}
QPushButton:pressed {
    background: #191a1e;
}
QPushButton#btnGradePreviewLoad,
QPushButton#btnGradeCommit {
    background: #d8a84e;
    border-color: #d8a84e;
    color: #17181b;
    font-weight: 600;
}
QPushButton#btnGradePreviewLoad:hover,
QPushButton#btnGradeCommit:hover {
    background: #e6bd6a;
}
QComboBox, QDoubleSpinBox {
    background: #16171b;
    border: 1px solid #34363d;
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
    background: #16171b;
    border: 1px solid #303239;
    border-radius: 10px;
    padding: 3px 9px;
}
QGroupBox#sessionBox QCheckBox:hover {
    border-color: #4a4f57;
}
QGroupBox#sessionBox QCheckBox:checked {
    background: #2a2317;
    border-color: #d8a84e;
    color: #f0c674;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #2a2c32;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #d8a84e;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 12px;
    margin: -5px 0;
    border-radius: 6px;
    background: #e8eaed;
    border: 1px solid #8a8f96;
}
QLabel#gradePreviewImage {
    background: #0a0b0d;
    border: 1px solid #26282e;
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
QLabel#wheelTitle {
    color: #c9cdd3;
    font-size: 12px;
}
QLabel#wheelPos {
    color: #8f959d;
    font-size: 11px;
}
QLabel#wheelHint {
    color: #6f757d;
    font-size: 10px;
}
QMenuBar {
    background: #0c0d0f;
    color: #c9cdd3;
    border-bottom: 1px solid #26282e;
    padding: 2px 6px;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
}
QMenuBar::item:selected {
    background: #2a2317;
    color: #f0c674;
}
QMenu {
    background: #15161a;
    border: 1px solid #2c2f36;
    padding: 4px;
}
QMenu::item {
    padding: 6px 22px 6px 16px;
}
QMenu::item:selected {
    background: #2a2317;
    color: #f0c674;
}
QScrollArea {
    border: 0;
}
"""


def apply_theme(app) -> None:
    font = QFont()
    for family in FONT_FAMILIES:
        font.setFamily(family)
        if font.exactMatch():
            break
    font.setPointSize(FONT_POINT_SIZE)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)
