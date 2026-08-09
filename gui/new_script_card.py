from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy

from core.i18n import tr
from . import scaling


class NewScriptCard(QFrame):
    """The 'name your new script' card shown inside a ModalOverlay —
    stays inside the main window instead of opening a popup window.
    Validates as you type: spaces aren't allowed in a script name, so
    the error shows up immediately instead of after submitting."""

    create_requested = Signal(str)
    cancel_requested = Signal()

    def __init__(self, lang="ru", parent=None):
        super().__init__(parent)
        self.lang = lang
        self.setObjectName("newScriptCard")
        scaling.fixed_width(self, 420)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Maximum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(10)

        self.title = QLabel(tr("new_script", lang))
        self.title.setObjectName("dialogTitle")
        layout.addWidget(self.title)

        self.subtitle = QLabel(tr("new_script_name_prompt", lang))
        self.subtitle.setObjectName("pageSubtitle")
        layout.addWidget(self.subtitle)
        layout.addSpacing(6)

        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("overlayNameEdit")
        self.name_edit.returnPressed.connect(self._on_confirm)
        self.name_edit.textEdited.connect(self._on_text_edited)
        layout.addWidget(self.name_edit)

        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)
        layout.addSpacing(6)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        self.cancel_btn = QPushButton(tr("cancel", lang))
        self.cancel_btn.clicked.connect(self.cancel_requested.emit)
        self.create_btn = QPushButton(tr("create", lang))
        self.create_btn.setDefault(True)
        self.create_btn.setObjectName("primaryButton")
        self.create_btn.clicked.connect(self._on_confirm)
        buttons.addWidget(self.cancel_btn)
        buttons.addWidget(self.create_btn)
        layout.addLayout(buttons)

    def reset(self):
        self.name_edit.clear()
        self.error_label.setVisible(False)
        self.name_edit.setProperty("invalid", False)
        self.name_edit.style().unpolish(self.name_edit)
        self.name_edit.style().polish(self.name_edit)

    def retranslate(self, lang):
        self.lang = lang
        self.title.setText(tr("new_script", lang))
        self.subtitle.setText(tr("new_script_name_prompt", lang))
        self.cancel_btn.setText(tr("cancel", lang))
        self.create_btn.setText(tr("create", lang))

    def setFocus(self):  # noqa: N802 (Qt override)
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    def _on_text_edited(self, _text):
        if self.error_label.isVisible():
            self._set_error(None)

    def _set_error(self, message):
        if message:
            self.error_label.setText(message)
            self.error_label.setVisible(True)
            self.name_edit.setProperty("invalid", True)
        else:
            self.error_label.setVisible(False)
            self.name_edit.setProperty("invalid", False)
        self.name_edit.style().unpolish(self.name_edit)
        self.name_edit.style().polish(self.name_edit)

    def show_error(self, message):
        """Called back by MainWindow for checks it alone can make (e.g.
        a script with this name already exists on disk)."""
        self._set_error(message)

    def _on_confirm(self):
        name = self.name_edit.text().strip()
        if not name:
            name = tr("untitled_script", self.lang)
        if " " in name:
            self._set_error(tr("new_script_name_no_spaces", self.lang))
            return
        self.create_requested.emit(name)
