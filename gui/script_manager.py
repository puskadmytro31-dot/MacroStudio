import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QScrollArea
)

from core.settings import SCRIPTS_DIR, ScriptSettingsManager
from core.script_registry import ScriptRegistry
from core.parser import parse_program, ParseError
from core.estimator import estimate_seconds, format_duration
from core.timing import click_gap_to_seconds, exec_speed_level_to_seconds, EXEC_SPEED_DEFAULT_LEVEL
from core.i18n import tr
from . import icons
from . import scaling


class ScriptCard(QWidget):
    """One saved-script row: name, estimated duration, hotkey badge (if
    bound), Open and Delete. Purely presentational + emits signals — all
    hotkey editing now happens in Settings → Scripts."""

    open_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(self, filename, lang, click_gap=None, action_gap=None, parent=None):
        super().__init__(parent)
        self.filename = filename
        self.lang = lang
        self.click_gap = click_gap
        self.action_gap = action_gap
        self.setObjectName("scriptCard")

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 14, 12)
        row.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        title = QLabel(os.path.splitext(filename)[0])
        title.setObjectName("scriptCardTitle")
        text_col.addWidget(title)

        duration = self._estimate_label()
        desc = QLabel(f"{tr('duration_label', lang)}: {duration}")
        desc.setObjectName("scriptCardDesc")
        text_col.addWidget(desc)
        row.addLayout(text_col, 1)

        registry = ScriptRegistry()
        bind = registry.get(filename)
        badge = QLabel(bind if bind else tr("no_bind", lang))
        badge.setObjectName("scriptBadge")
        row.addWidget(badge)

        open_btn = QPushButton(tr("open_in_tab", lang))
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.clicked.connect(lambda: self.open_requested.emit(self.filename))
        row.addWidget(open_btn)

        delete_btn = QPushButton()
        delete_btn.setObjectName("smallGhostButton")
        delete_btn.setIcon(icons.icon("x", "#c7c8cc", 12))
        scaling.icon_size(delete_btn, 12)
        delete_btn.setFixedSize(scaling.px(34), open_btn.sizeHint().height())
        delete_btn.setCursor(Qt.PointingHandCursor)
        delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.filename))
        row.addWidget(delete_btn)

    def _estimate_label(self):
        try:
            with open(os.path.join(SCRIPTS_DIR, self.filename), "r", encoding="utf-8") as f:
                text = f.read()
            ast = parse_program(text)
            return format_duration(estimate_seconds(ast, self.click_gap, self.action_gap))
        except (OSError, ParseError):
            return tr("parse_error_label", self.lang)


class ScriptsPage(QWidget):
    """Symmetric, card-based list of every saved .ms file. Lives inside
    the main window's central stack (not a dialog), matching the Home
    page's visual language."""

    open_requested = Signal(str)
    bindings_changed = Signal()

    def __init__(self, lang="ru", settings_manager=None, confirm_overlay=None, parent=None):
        super().__init__(parent)
        self.lang = lang
        self._settings = settings_manager
        # Shared with the rest of the window (MainWindow.confirm_overlay)
        # rather than a page-local ModalOverlay — a page-local one only
        # covers this page's own content area, not the sidebar, so the
        # scrim behind the card looked like a rendering glitch (dark only
        # over part of the window) instead of the same full-window dim
        # every other in-app card uses.
        self._confirm_overlay = confirm_overlay

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(4)

        self.title = QLabel(tr("scripts_page_title", lang))
        self.title.setObjectName("pageTitle")
        outer.addWidget(self.title)

        self.subtitle = QLabel(tr("scripts_page_subtitle", lang))
        self.subtitle.setObjectName("pageSubtitle")
        outer.addWidget(self.subtitle)
        outer.addSpacing(16)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        outer.addWidget(scroll, 1)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.setAlignment(Qt.AlignTop)
        scroll.setWidget(self.list_container)

        self.empty_label = QLabel(tr("scripts_page_empty", lang))
        self.empty_label.setObjectName("pageSubtitle")
        self.empty_label.setAlignment(Qt.AlignCenter)

        self.refresh()

    def retranslate(self, lang):
        self.lang = lang
        self.title.setText(tr("scripts_page_title", lang))
        self.subtitle.setText(tr("scripts_page_subtitle", lang))
        self.empty_label.setText(tr("scripts_page_empty", lang))
        self.refresh()

    def refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        ssm = ScriptSettingsManager()

        if not os.path.isdir(SCRIPTS_DIR):
            names = []
        else:
            # Accepts legacy .macro files too, so scripts saved before the
            # .ms rename don't just vanish from the list.
            names = sorted(f for f in os.listdir(SCRIPTS_DIR) if f.lower().endswith((".ms", ".macro")))

        if not names:
            self.list_layout.addWidget(self.empty_label)
            return

        for name in names:
            click_gap = click_gap_to_seconds(
                ssm.get(name, "click_gap_value", 10), ssm.get(name, "click_gap_unit", "ms"))
            action_gap = exec_speed_level_to_seconds(
                ssm.get(name, "exec_speed_level", EXEC_SPEED_DEFAULT_LEVEL))
            card = ScriptCard(name, self.lang, click_gap=click_gap, action_gap=action_gap)
            card.open_requested.connect(self.open_requested.emit)
            card.delete_requested.connect(self._delete_script)
            self.list_layout.addWidget(card)

    def _delete_script(self, filename):
        try:
            os.remove(os.path.join(SCRIPTS_DIR, filename))
        except OSError as e:
            QMessageBox.critical(self, tr("delete_script", self.lang), str(e))
            return
        registry = ScriptRegistry()
        registry.clear(filename)
        # Otherwise a deleted script's per-script settings (block input,
        # own mouse/click speed...) silently linger in
        # _script_settings.json and would resurface if a new script is
        # ever created with the exact same filename.
        ScriptSettingsManager().clear(filename)
        self.bindings_changed.emit()
        self.refresh()
