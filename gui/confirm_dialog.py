from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox,
    QSizePolicy,
)

from core.i18n import tr
from . import scaling


class ConfirmCard(QFrame):
    """Shared Yes/No confirmation card, shown inside a ModalOverlay —
    same shape (width, margins, title/body/button styling) as every
    other in-app card (NewScriptCard, settings' reset-confirm card), so
    it can never drift out of sync with the app's own look the way a
    native QDialog/QMessageBox did (its own OS window chrome — title
    bar, borders — never quite lined up with our margins, however the
    inner layout was tuned). An optional "don't ask again" checkbox
    sits on the same row as the buttons, at the left.
    """

    confirmed = Signal()
    cancelled = Signal()

    def __init__(self, title, body, confirm_label, lang, dont_ask_label=None, parent=None):
        super().__init__(parent)
        self.setObjectName("newScriptCard")
        scaling.fixed_width(self, 440)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Maximum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(10)

        title_label = QLabel(title)
        title_label.setObjectName("dialogTitle")
        layout.addWidget(title_label)

        body_label = QLabel(body)
        body_label.setObjectName("pageSubtitle")
        body_label.setWordWrap(True)
        layout.addWidget(body_label)
        layout.addSpacing(10)

        bottom = QHBoxLayout()
        self.checkbox = None
        if dont_ask_label:
            self.checkbox = QCheckBox(dont_ask_label)
            bottom.addWidget(self.checkbox, 0, Qt.AlignVCenter)
        bottom.addStretch(1)
        self.cancel_btn = QPushButton(tr("cancel", lang))
        self.cancel_btn.clicked.connect(self.cancelled.emit)
        self.confirm_btn = QPushButton(confirm_label)
        self.confirm_btn.clicked.connect(self.confirmed.emit)
        bottom.addWidget(self.cancel_btn)
        bottom.addWidget(self.confirm_btn)
        layout.addLayout(bottom)

    def dont_ask_checked(self):
        return self.checkbox is not None and self.checkbox.isChecked()
