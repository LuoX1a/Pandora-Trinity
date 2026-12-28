"""Compact exclusive-choice selector for the classic New Horizons palette."""
from __future__ import annotations
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QButtonGroup


class SegmentedSelector(QFrame):
    changed = Signal(str)

    def __init__(self, options, selected=None, parent=None):
        super().__init__(parent)
        self.setObjectName('pandoraSegmentedSelector')
        self._buttons = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)
        for value, label in options:
            button = QPushButton(str(label), self)
            button.setCheckable(True)
            button.setMinimumHeight(29)
            button.setCursor(Qt.PointingHandCursor)
            self._group.addButton(button)
            self._buttons[str(value)] = button
            layout.addWidget(button)
            button.clicked.connect(lambda checked=False, v=str(value): self.changed.emit(v))
        self._style = ''
        self.select(selected or next(iter(self._buttons)), emit=False)


    def select(self, value, emit=False):
        button = self._buttons.get(str(value))
        if button is None:
            return
        old = self.value()
        button.setChecked(True)
        if emit and old != str(value):
            self.changed.emit(str(value))

    def value(self):
        for value, button in self._buttons.items():
            if button.isChecked():
                return value
        return ''

    def set_palette(self, bg, border, active, text, active_text):
        self.setStyleSheet(
            'QFrame#pandoraSegmentedSelector {'
            f'background: {bg}; border: 1px solid {border}; border-radius: 11px; }}'
            'QFrame#pandoraSegmentedSelector QPushButton {'
            f'color: {text}; background: transparent; border: 0; border-radius: 9px;'
            'font-weight: 700; padding: 4px 12px; }'
            'QFrame#pandoraSegmentedSelector QPushButton:checked {'
            f'background: {active}; color: {active_text}; }}'
        )
