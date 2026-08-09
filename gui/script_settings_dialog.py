import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QWidget, QDoubleSpinBox, QComboBox,
    QMessageBox, QGraphicsDropShadowEffect,
)

from core.i18n import tr
from core.hotkeys import normalize_hotkey
from core.script_registry import ScriptRegistry
from core.timing import (
    MOUSE_SPEED_MAX_LEVEL, CLICK_UNIT_LABELS,
    EXEC_SPEED_MIN_LEVEL, EXEC_SPEED_MAX_LEVEL, EXEC_SPEED_DEFAULT_LEVEL,
)
from . import scaling
from .key_capture import HotkeyPickerButton
from .toggle_switch import ToggleRow
from .widgets import NoWheelSlider

# Same two-column shape as the main Settings page (see settings_page.py's
# _LABEL_WIDTH / FIELD_COLUMN_WIDTH / _PICKER_WIDTH / _CLEAR_BTN_SIZE /
# _VALUE_BADGE_WIDTH) — reusing those exact values here too, rather than
# inventing new ones, is what keeps a hotkey field or a clear button
# looking identical whichever of the two dialogs it's in.
# No per-row icons here (label only) and tighter padding throughout —
# keeps the card compact instead of the taller icon-led layout.
_LABEL_WIDTH = 190
_HEAD_WIDTH = _LABEL_WIDTH
_FIELD_WIDTH = 230
_CLEAR_BTN_SIZE = 30
_HOTKEY_PICKER_WIDTH = _FIELD_WIDTH - _CLEAR_BTN_SIZE - 8  # fills the rest of the column
_SLIDER_BADGE_WIDTH = 48
_UNIT_WIDTH = 70
_ROW_PAD = 18
_ROW_VPAD = 11
_CARD_WIDTH = _ROW_PAD * 2 + _HEAD_WIDTH + 14 + _FIELD_WIDTH  # 480


def _divider():
    """Full-bleed hairline between two rows: added straight onto the
    card's own zero-margin QVBoxLayout so it spans the whole card width,
    while the rows above/below it keep their own left/right padding
    (see _Row below) — the "divider touches the edges, content doesn't"
    look the reference layout uses throughout."""
    line = QFrame()
    line.setObjectName("scriptCardDivider")
    line.setFrameShape(QFrame.NoFrame)
    return line


class _Row(QWidget):
    """One label (left, fixed width, wraps if a language needs more
    room) / control (right, fixed width) settings line, no icon. Every
    field in the card — hotkey, both sliders, the action-speed field —
    is built from this one shape, so all controls' left edges line up
    under each other regardless of how wide their label text ends up
    being."""

    def __init__(self, text, control, parent=None):
        super().__init__(parent)
        self.setObjectName("cardTransparentRow")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(_ROW_PAD, _ROW_VPAD, _ROW_PAD, _ROW_VPAD)
        layout.setSpacing(14)

        self._text = QLabel(text)
        self._text.setObjectName("toggleLabel")
        self._text.setWordWrap(True)
        scaling.fixed_width(self._text, _HEAD_WIDTH)

        control_wrap = QWidget()
        control_wrap.setObjectName("cardTransparentRow")
        scaling.fixed_width(control_wrap, _FIELD_WIDTH)
        control_layout = QHBoxLayout(control_wrap)
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.addWidget(control)

        layout.addWidget(self._text, 0, Qt.AlignVCenter)
        layout.addWidget(control_wrap, 0, Qt.AlignVCenter)

    def setText(self, text):
        self._text.setText(text)


class ScriptSettingsCard(QFrame):
    """Per-script settings card shown inside a ModalOverlay, opened from
    the button next to the "+" (new script) tab.

    Every row is a label on the left, control on the right, all on one
    line, with a hairline divider between rows — see _Row/_divider
    above. No icons and no Save/Cancel footer: every field persists the
    moment it changes, so there's nothing to commit or discard. Closing
    the card is a small X in the header, clicking outside it (the
    ModalOverlay's scrim), or Escape.

    Fields:
      - hotkey (HotkeyPickerButton + clear button): assign/change/clear
        this script's hotkey. Validated and written the moment it's
        captured (reserved keys + conflicts with other scripts).
      - mouse_speed (slider): how fast the cursor glides to a target
        position ("Скорость движения мыши") — always editable.
      - action_speed (spin + unit): the shared pause between repeated
        LMB/RMB/keyboard presses ("Скорость действий") — always editable.
      - exec_speed (slider, 30 levels): "Скорость выполнения" — the
        automatic delay the executor inserts after every action in this
        script, so it never needs an explicit `wait` between steps.
        Higher = faster (shorter delay), lower = slower. Scripts that
        already use `wait` keep working exactly as before, since this
        delay is additional, not a replacement.
      - failsafe (toggle switch): moving the real cursor into a screen
        corner aborts this script instantly. On by default, per script.
    """

    settings_changed = Signal()
    close_requested = Signal()

    def __init__(self, script_filename, script_settings_manager, lang="ru",
                 reserved_hotkeys_provider=None,
                 script_registry=None, parent=None):
        super().__init__(parent)
        self._filename = script_filename
        self._ssm = script_settings_manager
        self.lang = lang
        # Share the caller's ScriptRegistry instance when given one —
        # main_window.py keeps its own long-lived instance for
        # _apply_hotkeys()/all_bindings(), and a hotkey saved here through
        # a *second*, independent ScriptRegistry() would write the same
        # file to disk but never update that already-loaded instance's
        # in-memory bindings dict, so the new hotkey would silently never
        # actually fire until the next full app restart.
        self._registry = script_registry if script_registry is not None else ScriptRegistry()
        self._reserved_hotkeys_provider = reserved_hotkeys_provider or (lambda: {})

        self.setObjectName("scriptSettingsCard")
        scaling.fixed_width(self, _CARD_WIDTH)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Maximum)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 14)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(shadow)

        # Zero-margin outer layout: every section below supplies its own
        # left/right content padding, and the dividers between them are
        # added with none at all, so the hairlines run edge to edge.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Header (title only) -------------------------------------
        header = QWidget()
        header.setObjectName("cardTransparentRow")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(_ROW_PAD, 14, _ROW_PAD, 12)
        short = os.path.splitext(script_filename)[0]
        # Script name folded into the title itself instead of a separate
        # subtitle line — one less line of text repeating the same info.
        self.title = QLabel(f'{tr("script_settings_title", lang)} \u2014 {short}')
        self.title.setObjectName("dialogTitle")
        self.title.setWordWrap(True)
        header_layout.addWidget(self.title, 1)
        self.close_btn = QPushButton()
        self.close_btn.setObjectName("clearBindButton")
        scaling.scaled_icon(self.close_btn, "x", "#c7c8cc", 14)
        scaling.fixed_size(self.close_btn, _CLEAR_BTN_SIZE, _CLEAR_BTN_SIZE)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self.close_requested.emit)
        header_layout.addWidget(self.close_btn, 0, Qt.AlignTop)
        outer.addWidget(header)
        outer.addWidget(_divider())

        # ---- Hotkey -----------------------------------------------------
        bind = self._registry.get(script_filename) or ""
        self.hotkey_btn = HotkeyPickerButton(bind, lang)
        scaling.fixed_width(self.hotkey_btn, _HOTKEY_PICKER_WIDTH)
        self.hotkey_btn.clicked.connect(self._on_hotkey_captured)
        self.clear_btn = QPushButton()
        scaling.scaled_icon(self.clear_btn, "x", "#c7c8cc", 14)
        self.clear_btn.setObjectName("clearBindButton")
        scaling.fixed_size(self.clear_btn, _CLEAR_BTN_SIZE, _CLEAR_BTN_SIZE)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._on_hotkey_cleared)
        self.hotkey_row = _Row(
            tr("script_hotkey_label", lang),
            self._hpack(self.hotkey_btn, self.clear_btn))
        outer.addWidget(self.hotkey_row)
        outer.addWidget(_divider())

        # ---- Execution speed ----------------------------------------------
        exec_control, self.exec_speed_slider, _ = self._slider_control(
            EXEC_SPEED_MIN_LEVEL, EXEC_SPEED_MAX_LEVEL,
            self._ssm.get(script_filename, "exec_speed_level", EXEC_SPEED_DEFAULT_LEVEL))
        self.exec_speed_row = _Row(tr("exec_speed_label", lang), exec_control)
        outer.addWidget(self.exec_speed_row)
        outer.addWidget(_divider())

        # ---- Mouse-move speed (always editable) ---------------------------
        mouse_control, self.mouse_speed_slider, _ = self._slider_control(
            0, MOUSE_SPEED_MAX_LEVEL,
            self._ssm.get(script_filename, "mouse_speed_level", MOUSE_SPEED_MAX_LEVEL))
        self.mouse_speed_row = _Row(tr("mouse_speed_label", lang), mouse_control)
        outer.addWidget(self.mouse_speed_row)
        outer.addWidget(_divider())

        # ---- Action speed (unified LMB/RMB/keyboard tap gap; always
        # editable) ----------------------------------------------------------
        self.action_speed_spin, self.action_speed_unit = self._click_fields(
            self._ssm.get(script_filename, "click_gap_value", 10),
            self._ssm.get(script_filename, "click_gap_unit", "ms"))
        self.action_speed_row = _Row(
            tr("action_speed_label", lang),
            self._click_pack(self.action_speed_spin, self.action_speed_unit))
        outer.addWidget(self.action_speed_row)
        outer.addWidget(_divider())

        # ---- Corner failsafe (cursor to a screen corner stops the script) ---
        self.failsafe_row = ToggleRow(
            tr("failsafe_label", lang),
            self._ssm.get(script_filename, "failsafe_enabled", True),
            label_width=_LABEL_WIDTH,
            content_margins=(_ROW_PAD, _ROW_VPAD, _ROW_PAD, _ROW_VPAD))
        outer.addWidget(self.failsafe_row)
        outer.addSpacing(6)

        # Every field saves itself the moment it changes — no separate
        # Save/Cancel step. Closing the card (click outside, on the
        # ModalOverlay's scrim) just stops editing; nothing to discard.
        self.exec_speed_slider.valueChanged.connect(lambda _v: self._auto_save())
        self.mouse_speed_slider.valueChanged.connect(lambda _v: self._auto_save())
        self.action_speed_spin.valueChanged.connect(lambda _v: self._auto_save())
        self.action_speed_unit.currentIndexChanged.connect(lambda _i: self._auto_save())
        self.failsafe_row.toggled.connect(lambda _c: self._auto_save())

    # -- small helpers to pack a control's own sub-widgets together,
    # sized to exactly fill _FIELD_WIDTH so every row's control column
    # lines up regardless of what's inside it. ---------------------------
    def _hpack(self, *widgets, spacing=8):
        wrap = QWidget()
        wrap.setObjectName("cardTransparentRow")
        wrap_layout = QHBoxLayout(wrap)
        wrap_layout.setContentsMargins(0, 0, 0, 0)
        wrap_layout.setSpacing(spacing)
        for w in widgets:
            wrap_layout.addWidget(w)
        return wrap

    # -- slider + live value badge, e.g. the mouse-speed and exec-speed
    # rows: same shape, so both are built through this one helper. ------
    def _slider_control(self, minimum, maximum, value):
        slider = NoWheelSlider(Qt.Horizontal)
        slider.setObjectName("settingsSlider")
        slider.setMinimum(minimum)
        slider.setMaximum(maximum)
        slider.setValue(value)
        scaling.fixed_width(slider, _FIELD_WIDTH - _SLIDER_BADGE_WIDTH - 10)
        badge = QLabel(str(value))
        badge.setObjectName("sliderBadge")
        scaling.fixed_width(badge, _SLIDER_BADGE_WIDTH)
        badge.setAlignment(Qt.AlignCenter)
        slider.valueChanged.connect(lambda v: badge.setText(str(v)))
        return self._hpack(slider, badge, spacing=10), slider, badge

    def _click_fields(self, value, unit):
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 999999.0)
        spin.setDecimals(3)
        spin.setValue(value)
        unit_combo = QComboBox()
        for code, label in CLICK_UNIT_LABELS.items():
            unit_combo.addItem(label, code)
        idx = unit_combo.findData(unit)
        unit_combo.setCurrentIndex(idx if idx >= 0 else 0)
        return spin, unit_combo

    def _click_pack(self, spin, unit_combo):
        scaling.fixed_width(unit_combo, _UNIT_WIDTH)
        scaling.fixed_width(spin, _FIELD_WIDTH - _UNIT_WIDTH - 6)
        return self._hpack(spin, unit_combo, spacing=6)

    # -- hotkey: validated and persisted the moment it's captured ----------
    def _on_hotkey_captured(self):
        """Check the freshly captured combo and either keep+persist it, or
        bounce it back to the previous value."""
        hotkey = self.hotkey_btn.value.strip()
        previous = self._registry.get(self._filename) or ""
        if not hotkey or hotkey == previous:
            return
        try:
            normalize_hotkey(hotkey)
        except ValueError as e:
            QMessageBox.warning(self, tr("invalid_key_title", self.lang), str(e))
            self._revert_hotkey(previous)
            return
        reserved_label = self._reserved_hotkeys_provider().get(hotkey.upper())
        if reserved_label:
            QMessageBox.warning(
                self, tr("key_taken_title", self.lang),
                tr("key_taken_reserved_body", self.lang).format(key=hotkey, label=reserved_label),
            )
            self._revert_hotkey(previous)
            return
        conflict = self._registry.find_conflict(hotkey, exclude_filename=self._filename)
        if conflict:
            conflict_label = os.path.splitext(conflict)[0]
            QMessageBox.warning(
                self, tr("key_taken_title", self.lang),
                tr("key_taken_body", self.lang).format(key=hotkey, name=conflict_label),
            )
            self._revert_hotkey(previous)
            return
        self._registry.set(self._filename, hotkey)
        self.settings_changed.emit()

    def _revert_hotkey(self, previous):
        self.hotkey_btn.value = previous
        self.hotkey_btn._refresh_text()

    def _on_hotkey_cleared(self):
        self.hotkey_btn.value = ""
        self.hotkey_btn._refresh_text()
        self._registry.clear(self._filename)
        self.settings_changed.emit()

    @property
    def script_filename(self):
        return self._filename

    def retranslate(self, lang):
        self.lang = lang
        short = os.path.splitext(self._filename)[0]
        self.title.setText(f'{tr("script_settings_title", lang)} \u2014 {short}')
        self.hotkey_row.setText(tr("script_hotkey_label", lang))
        self.exec_speed_row.setText(tr("exec_speed_label", lang))
        self.mouse_speed_row.setText(tr("mouse_speed_label", lang))
        self.action_speed_row.setText(tr("action_speed_label", lang))
        self.failsafe_row.setText(tr("failsafe_label", lang))
        self.hotkey_btn.retranslate(lang)

    def _auto_save(self):
        self._ssm.set_all(self._filename, {
            "exec_speed_level": self.exec_speed_slider.value(),
            "mouse_speed_level": self.mouse_speed_slider.value(),
            "click_gap_value": self.action_speed_spin.value(),
            "click_gap_unit": self.action_speed_unit.currentData(),
            "failsafe_enabled": self.failsafe_row.isChecked(),
        })
        self.settings_changed.emit()
