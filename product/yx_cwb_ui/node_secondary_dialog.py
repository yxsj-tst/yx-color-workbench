"""Dialog that edits a single node-level secondary layer."""

from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from .secondary_panel import SecondaryPanel


class NodeSecondaryDialog(QDialog):
    layer_changed = Signal(object)

    def __init__(self, layer: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("节点二级：窗口 / mask")
        self.resize(520, 760)
        layout = QVBoxLayout(self)
        self.panel = SecondaryPanel()
        self.panel.set_layers([copy.deepcopy(layer)], True)
        for button in (
            self.panel.add_btn,
            self.panel.remove_btn,
            self.panel.move_up_btn,
            self.panel.move_down_btn,
        ):
            button.setVisible(False)
        self.panel.layers_changed.connect(self._on_layers)
        layout.addWidget(self.panel, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_layers(self, layers) -> None:
        if layers:
            self.layer_changed.emit(layers[0])
