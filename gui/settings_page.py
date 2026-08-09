import os

from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QMessageBox,
    QButtonGroup, QFrame, QGridLayout, QSizePolicy
)

from core.hotkeys import normalize_hotkey
from core.i18n import tr, LANGUAGES
from core.settings import DEFAULT_SETTINGS, SCRIPTS_DIR
from . import scaling
from .key_capture import HotkeyPickerButton
from .overlay import ModalOverlay
from .widgets import NoWheelSlider

# Every row on the page — hotkey pickers, sliders, spinboxes, the
# language grid — shares this exact value-column width, so the whole
# page lines up at one right edge regardless of section.
FIELD_COLUMN_WIDTH = 260
_PICKER_WIDTH = 190
_CLEAR_BTN_SIZE = 34
_LABEL_WIDTH = 190
_VALUE_BADGE_WIDTH = 52

# (setting key, default, label key)
_HOTKEY_FIELDS = [
    ("hotkey_run", "F6", "hotkey_run_label"),
    ("hotkey_stop", "F7", "hotkey_stop_label"),
    ("hotkey_capture", "F8", "hotkey_capture_label"),
    ("hotkey_toggle_binds", "", "hotkey_toggle_binds_label"),
]

# Single source of truth for the scale range — gui.scaling owns it, since
# that's what actually enforces it when applying.
INTERFACE_SCALE_MIN = scaling.SCALE_MIN
INTERFACE_SCALE_MAX = scaling.SCALE_MAX
def _row(label_text, control, label_width=_LABEL_WIDTH):
    """One symmetric settings row: left-aligned label, fixed-width
    value column. Every section builds its rows the same way, so
    nothing on the page shifts or resizes differently from anything
    else. Left-aligned (not right-aligned) so every label on the page
    starts at the same x position regardless of its own text length —
    right-aligning them made a short label ("Размер интерфейса:") and a
    longer one ("Папка со скриптами:") start at two different x
    positions, which read as misaligned even though both columns were
    technically the same fixed width."""
    row = QWidget()
    row.setObjectName("settingsRow")
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(18)
    label = QLabel(label_text)
    scaling.fixed_width(label, label_width)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    layout.addWidget(label)
    wrap = QWidget()
    scaling.fixed_width(wrap, FIELD_COLUMN_WIDTH)
    wrap_layout = QHBoxLayout(wrap)
    wrap_layout.setContentsMargins(0, 0, 0, 0)
    wrap_layout.addWidget(control)
    layout.addWidget(wrap)
    layout.addStretch(1)
    return row, label


def _icon_text_button(icon_name, text, object_name="settingsActionButton", icon_color="#c7c8cc"):
    """A QPushButton whose icon+label are centered as one group via a real
    child layout, instead of relying on QSS `text-align` — Qt Style Sheets
    only ever move the *text*, not the icon, so once the button is wider
    than its content (every field on this page is stretched to
    FIELD_COLUMN_WIDTH) the icon stays pinned to the left edge while the
    label centers on its own, reading as lopsided."""
    btn = QPushButton()
    btn.setObjectName(object_name)
    btn.setCursor(Qt.PointingHandCursor)
    content = QHBoxLayout(btn)
    content.setContentsMargins(16, 7, 16, 7)
    content.setSpacing(8)
    content.setAlignment(Qt.AlignCenter)
    icon_label = QLabel()
    scaling.scaled_pixmap_label(icon_label, icon_name, icon_color, 15)
    text_label = QLabel(text)
    # Explicit per-widget vertical centering: a label's tight bounding box
    # runs lower than its geometric center whenever the text has
    # descenders ("р", "у", "ф"...), which reads as "the text sits a
    # little low" next to an icon that has no such asymmetry. Aligning
    # both to the row's vertical center is the correct, standard fix —
    # Qt's own text metrics (not a hand-picked pixel offset) decide the
    # actual baseline placement.
    content.addWidget(icon_label, 0, Qt.AlignVCenter)
    content.addWidget(text_label, 0, Qt.AlignVCenter)
    return btn


def _slider_field(minimum, maximum, value, suffix=""):
    """A slider + a fixed-width live value readout, e.g. '13px' or
    '100%' — the two together fill exactly FIELD_COLUMN_WIDTH so every
    slider row lines up with every other row on the page."""
    wrap = QWidget()
    layout = QHBoxLayout(wrap)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(10)

    slider = NoWheelSlider(Qt.Horizontal)
    slider.setObjectName("settingsSlider")
    slider.setMinimum(minimum)
    slider.setMaximum(maximum)
    slider.setValue(value)
    scaling.fixed_width(slider, FIELD_COLUMN_WIDTH - _VALUE_BADGE_WIDTH - 10)

    badge = QLabel(f"{value}{suffix}")
    badge.setObjectName("sliderBadge")
    scaling.fixed_width(badge, _VALUE_BADGE_WIDTH)
    badge.setAlignment(Qt.AlignCenter)

    slider.valueChanged.connect(lambda v: badge.setText(f"{v}{suffix}"))

    layout.addWidget(slider)
    layout.addWidget(badge)
    return wrap, slider


class _ResetConfirmCard(QFrame):
    confirmed = Signal()
    cancelled = Signal()

    def __init__(self, lang, parent=None):
        super().__init__(parent)
        self.setObjectName("newScriptCard")
        scaling.fixed_width(self, 440)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Maximum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(10)

        self.title = QLabel(tr("reset_settings_confirm_title", lang))
        self.title.setObjectName("dialogTitle")
        layout.addWidget(self.title)

        self.body = QLabel(tr("reset_settings_confirm_body", lang))
        self.body.setObjectName("pageSubtitle")
        self.body.setWordWrap(True)
        layout.addWidget(self.body)
        layout.addSpacing(6)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_btn = QPushButton(tr("cancel", lang))
        self.cancel_btn.clicked.connect(self.cancelled.emit)
        self.confirm_btn = QPushButton(tr("reset_settings", lang))
        self.confirm_btn.setObjectName("dangerButton")
        self.confirm_btn.clicked.connect(self.confirmed.emit)
        buttons.addWidget(self.cancel_btn)
        buttons.addWidget(self.confirm_btn)
        layout.addLayout(buttons)

    def retranslate(self, lang):
        self.title.setText(tr("reset_settings_confirm_title", lang))
        self.body.setText(tr("reset_settings_confirm_body", lang))
        self.cancel_btn.setText(tr("cancel", lang))
        self.confirm_btn.setText(tr("reset_settings", lang))


class SettingsPage(QWidget):
    """Every setting on one continuously scrollable page — no side
    navigation. Language sits near the top; a 'Reset settings' button
    sits at the very bottom. Lives inside the main window's central
    stack, exactly like Home and Scripts (never a popup window)."""

    saved = Signal()
    cancelled = Signal()
    # Fired only on a confirmed Reset (never on a plain Save) — lets
    # MainWindow restore runtime-only state that "Reset settings" is
    # supposed to cover but that isn't part of the persisted settings
    # dict (e.g. the in-session additional-binds toggle).
    reset_confirmed = Signal()

    def __init__(self, settings, lang="ru", on_language_preview=None,
                 reserved_hotkeys_provider=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.lang = lang
        self._on_language_preview = on_language_preview or (lambda lang: None)
        self._reserved_hotkeys_provider = reserved_hotkeys_provider or (lambda: {})
        self._original_lang = lang

        self._hotkey_buttons = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QVBoxLayout()
        header.setContentsMargins(28, 24, 28, 8)
        header.setSpacing(2)
        self.title = QLabel(tr("settings_title", lang))
        self.title.setObjectName("pageTitle")
        header.addWidget(self.title)
        outer.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        outer.addWidget(self.scroll, 1)

        footer_wrap = QWidget()
        footer_wrap.setObjectName("settingsFooter")
        footer = QHBoxLayout(footer_wrap)
        footer.setContentsMargins(28, 12, 28, 14)
        self.saved_hint = QLabel("")
        self.saved_hint.setObjectName("hintLabel")
        footer.addWidget(self.saved_hint)
        footer.addStretch(1)
        self.cancel_btn = QPushButton(tr("cancel", lang))
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.save_btn = QPushButton(tr("save", lang))
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._on_save)
        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.save_btn)
        outer.addWidget(footer_wrap)

        self._reset_overlay = ModalOverlay(self)

        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        """Reload every field from the current persisted settings, then
        rebuild — called when the page is navigated to, and after
        Cancel/Reset (i.e. whenever unsaved edits should be discarded)."""
        self.lang = self.settings.get("language", "ru")
        self._original_lang = self.lang
        self.saved_hint.setText("")
        self._rebuild()

    def _rebuild(self):
        """Redraw every section from self.lang / self.settings as they
        currently stand, without reloading either. Used for the live
        language preview: self.lang was just changed on purpose there,
        and refresh() would immediately overwrite it again."""
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 12, 28, 24)
        layout.setSpacing(4)

        layout.addLayout(self._build_language_section())
        layout.addSpacing(22)
        layout.addLayout(self._build_general_section())
        layout.addSpacing(22)
        layout.addLayout(self._build_hotkeys_section())
        layout.addSpacing(28)
        layout.addWidget(self._build_reset_row())
        layout.addStretch(1)

        self.scroll.setWidget(content)
        self.title.setText(tr("settings_title", self.lang))
        self.cancel_btn.setText(tr("cancel", self.lang))
        self.save_btn.setText(tr("save", self.lang))

    def _section_header(self, key):
        wrap = QVBoxLayout()
        wrap.setSpacing(2)
        title = QLabel(tr(key, self.lang))
        title.setObjectName("settingsSectionTitle")
        wrap.addWidget(title)
        line = QFrame()
        line.setObjectName("sidebarDivider")
        scaling.fixed_height(line, 1)
        wrap.addWidget(line)
        wrap.addSpacing(10)
        return wrap

    # -- Language (near the top, per spec) --------------------------------
    def _build_language_section(self):
        section = self._section_header("language_section")
        grid = QGridLayout()
        grid.setSpacing(8)
        self.lang_group = QButtonGroup(self)
        self.lang_group.setExclusive(True)
        self._lang_buttons = {}
        cols = 4
        # Equal column stretch so every column claims the same width
        # regardless of how long that column's language names happen to
        # be — without this, QGridLayout sizes each column to its own
        # widest button, so a column that happens to hold "Português"
        # visibly outgrows one that only ever holds "中文", and the grid
        # reads as randomly stretched rather than a uniform button grid.
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        for i, (code, name) in enumerate(LANGUAGES.items()):
            btn = QPushButton(name)
            btn.setObjectName("langPill")
            btn.setCheckable(True)
            btn.setChecked(code == self.lang)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.clicked.connect(lambda _=False, c=code: self._on_language_picked(c))
            self.lang_group.addButton(btn)
            self._lang_buttons[code] = btn
            grid.addWidget(btn, i // cols, i % cols)
        section.addLayout(grid)
        return section

    def _on_language_picked(self, code):
        self.lang = code
        self._on_language_preview(code)
        self._rebuild()

    # -- General: interface size + scripts folder ---------------------------
    def _build_general_section(self):
        section = self._section_header("general_section")

        # Applied on Save only, same as the hotkey fields below — not
        # previewed live while dragging, so every control on this page
        # behaves the same way.
        scale_wrap, self.interface_scale_slider = _slider_field(
            INTERFACE_SCALE_MIN, INTERFACE_SCALE_MAX,
            self.settings.get("interface_scale", scaling.SCALE_DEFAULT), "%")
        row, _ = _row(tr("interface_size_label", self.lang), scale_wrap)
        section.addWidget(row)
        section.addSpacing(6)

        open_folder_btn = _icon_text_button("folder", tr("open_scripts_folder", self.lang))
        open_folder_btn.setToolTip(tr("open_scripts_folder_tooltip", self.lang))
        open_folder_btn.clicked.connect(self._open_scripts_folder)
        folder_row, _ = _row(tr("scripts_folder_label", self.lang),
                             self._full_width_field(open_folder_btn))
        section.addWidget(folder_row)
        return section

    def _full_width_field(self, widget):
        """Wrap a single control so it fills the shared value column,
        keeping its right edge flush with every slider and picker above."""
        scaling.fixed_width(widget, FIELD_COLUMN_WIDTH)
        return widget

    def _open_scripts_folder(self):
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(SCRIPTS_DIR))

    # -- Hotkeys -----------------------------------------------------------
    def _build_hotkeys_section(self):
        section = self._section_header("hotkeys_section")
        self._hotkey_buttons = {}
        for setting_key, default, label_key in _HOTKEY_FIELDS:
            btn = HotkeyPickerButton(self.settings.get(setting_key, default), self.lang)
            self._hotkey_buttons[setting_key] = btn
            row, _ = _row(tr(label_key, self.lang).rstrip(":"), self._hotkey_field(btn))
            section.addWidget(row)
        return section

    def _hotkey_field(self, picker_btn):
        scaling.fixed_width(picker_btn, _PICKER_WIDTH)
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)
        clear_btn = QPushButton()
        scaling.scaled_icon(clear_btn, "x", "#c7c8cc", 14)
        clear_btn.setObjectName("clearBindButton")
        scaling.fixed_size(clear_btn, _CLEAR_BTN_SIZE, _CLEAR_BTN_SIZE)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(lambda: (setattr(picker_btn, "value", ""), picker_btn._refresh_text()))
        row_layout.addWidget(picker_btn)
        row_layout.addWidget(clear_btn)
        return row

    # -- Reset ---------------------------------------------------------------
    def _build_reset_row(self):
        """Sits in the same label/value grid as every row above it — a
        blank label column keeps its control starting at the same left
        edge as every hotkey field and slider, instead of floating
        centered on its own as a disconnected island."""
        self.reset_btn = QPushButton(tr("reset_settings", self.lang))
        self.reset_btn.setObjectName("dialogGhostButton")
        self.reset_btn.setCursor(Qt.PointingHandCursor)
        scaling.scaled_icon(self.reset_btn, "reset", "#c7c8cc", 15)
        self.reset_btn.clicked.connect(self._show_reset_confirm)
        row, _ = _row("", self.reset_btn)
        return row

    def _show_reset_confirm(self):
        card = _ResetConfirmCard(self.lang)
        card.confirmed.connect(self._on_reset_confirmed)
        card.cancelled.connect(self._reset_overlay.hide_overlay)
        self._reset_overlay.set_content(card)
        self._reset_overlay.show_overlay()

    def _on_reset_confirmed(self):
        self._reset_overlay.hide_overlay()
        for key, value in DEFAULT_SETTINGS.items():
            if key == "window_geometry":
                continue
            self.settings.set(key, value)
        if self.lang != self.settings.get("language", "ru"):
            self._on_language_preview(self.settings.get("language", "ru"))
        self.refresh()
        self.reset_confirmed.emit()
        self.saved.emit()
        self.saved_hint.setText(tr("reset_done", self.lang))

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    def discard_unsaved(self):
        """Revert the live language preview without emitting
        cancelled/saved. Called by MainWindow when the user navigates away
        from Settings via the sidebar/back-forward instead of pressing
        Save or Cancel — this is what used to let a language change stick
        around unsaved. The interface-size slider has nothing to revert:
        it only takes effect on Save, same as the hotkey fields."""
        if self.lang != self._original_lang:
            self._on_language_preview(self._original_lang)
        self.refresh()

    def _on_cancel(self):
        if self.lang != self._original_lang:
            self._on_language_preview(self._original_lang)
        self.refresh()
        self.cancelled.emit()

    def _on_save(self):
        run_hk = self._hotkey_buttons["hotkey_run"].value.strip() or "F6"
        stop_hk = self._hotkey_buttons["hotkey_stop"].value.strip() or "F7"
        capture_hk = self._hotkey_buttons["hotkey_capture"].value.strip() or "F8"
        toggle_hk = self._hotkey_buttons["hotkey_toggle_binds"].value.strip()
        required = (run_hk, stop_hk, capture_hk)
        optional = (toggle_hk,)
        for value in required + tuple(v for v in optional if v):
            try:
                normalize_hotkey(value)
            except ValueError as e:
                QMessageBox.warning(self, tr("invalid_hotkey_title", self.lang), str(e))
                return
        self.settings.set("hotkey_run", run_hk)
        self.settings.set("hotkey_stop", stop_hk)
        self.settings.set("hotkey_capture", capture_hk)
        self.settings.set("hotkey_toggle_binds", toggle_hk)
        scale_value = self.interface_scale_slider.value()
        self.settings.set("interface_scale", scale_value)
        self.settings.set("font_size", scaling.font_size_for(scale_value))
        self.settings.set("language", self.lang)
        self._original_lang = self.lang
        self.saved.emit()
        self.saved_hint.setText(tr("settings_saved", self.lang))
