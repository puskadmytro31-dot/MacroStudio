from PySide6.QtCore import Qt, Signal, QObject, QPoint, QRect
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton

from pynput import keyboard, mouse

from core.i18n import tr

_MODIFIER_NAMES = {
    "SHIFT", "SHIFT_L", "SHIFT_R", "CTRL", "CTRL_L", "CTRL_R",
    "ALT", "ALT_L", "ALT_R", "CMD", "CMD_L", "CMD_R",
}
# Display order + normalization (CMD -> WIN, matching hotkeys.normalize_hotkey).
_MODIFIER_ORDER = ["CTRL", "ALT", "SHIFT", "WIN"]
_ALLOWED_SYMBOL_CHARS = set("/.-'`[]\\")

# Mouse button -> hotkey token, matching core.hotkeys' MOUSE1-MOUSE5
# convention (1=left, 2=right, 3=middle, 4/5=the two side buttons).
_MOUSE_BUTTON_NAMES = {
    mouse.Button.left: "MOUSE1",
    mouse.Button.right: "MOUSE2",
    mouse.Button.middle: "MOUSE3",
}
if hasattr(mouse.Button, "x1"):
    _MOUSE_BUTTON_NAMES[mouse.Button.x1] = "MOUSE4"
if hasattr(mouse.Button, "x2"):
    _MOUSE_BUTTON_NAMES[mouse.Button.x2] = "MOUSE5"


def _base_name(name: str) -> str:
    name = name.replace("_L", "").replace("_R", "")
    return "WIN" if name == "CMD" else name


def _key_display_name(key):
    """A single physical key -> its plain display name, or None for
    anything we can't (or shouldn't) turn into a hotkey.

    Only plain English letters/digits/symbols are accepted — this also
    fixes Ctrl+<letter> combos: holding Ctrl makes pynput report a
    control character in `.char` (Ctrl+C -> chr(3), not 'C'), so when
    that happens we fall back to the key's virtual-key code instead,
    which stays a normal A-Z/0-9 value regardless of modifiers held (and
    is layout-independent, so non-English keyboard layouts still resolve
    to the physical English key)."""
    if isinstance(key, keyboard.KeyCode):
        ch = key.char
        if ch and ch.isprintable() and ch.isascii():
            ch = ch.upper()
            if ch.isalnum() or ch in _ALLOWED_SYMBOL_CHARS:
                return ch
            return None
        vk = getattr(key, "vk", None)
        if vk is not None and (65 <= vk <= 90 or 48 <= vk <= 57):
            return chr(vk)
        return None
    if isinstance(key, keyboard.Key):
        return _base_name(key.name.upper())
    return None


class _CaptureBridge(QObject):
    changed = Signal(str)


class KeyCaptureDialog(QDialog):
    """Press-to-capture hotkey picker — no typing required.

    Hold any modifiers (Ctrl/Alt/Shift/Win) and press a key or a mouse
    button (MOUSE1-MOUSE5 — left/right/middle/side1/side2): the combo is
    shown live as you go. The modifier doesn't need to be re-pressed to
    try a different second key — just keep it held and tap another key or
    click a mouse button, the preview updates each time. Nothing is
    finalized until "Сохранить" is pressed, so mistakes are free to
    correct.
    """

    def __init__(self, parent=None, lang: str = "ru"):
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr("key_capture_title", lang))
        self.setFixedSize(420, 240)
        self.result_hotkey = None
        self._held_modifiers = set()
        self._current_combo = None
        # Global-screen rects of Save/Cancel, refreshed from the GUI
        # thread (showEvent/moveEvent below) and only ever read (never
        # touched via a QWidget call) from the mouse listener thread in
        # _on_click — see _point_on_own_buttons for why this exists: a
        # real click confirming/cancelling the dialog is itself a mouse
        # button press, and without this guard it got captured as the
        # new combo instead of just clicking the button, which both
        # silently overwrote whatever had actually been picked (e.g.
        # MOUSE2) with MOUSE1 right as Save was pressed, and made a
        # plain "MOUSE1" (or ALT+MOUSE1 etc.) combo impossible to ever
        # save at all, since confirming it required a left click too.
        self._save_btn_rect = None
        self._cancel_btn_rect = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(10)

        self.prompt = QLabel(tr("key_capture_prompt", lang))
        self.prompt.setAlignment(Qt.AlignCenter)
        self.prompt.setObjectName("hintLabel")
        layout.addWidget(self.prompt)

        self.preview = QLabel("—")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setObjectName("dialogTitle")
        self.preview.setStyleSheet("font-size: 22px; padding: 14px;")
        layout.addWidget(self.preview, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.cancel_btn = QPushButton(tr("cancel", lang))
        self.save_btn = QPushButton(tr("save", lang))
        self.save_btn.setEnabled(False)
        self.save_btn.setDefault(True)
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self._on_save)
        buttons.addWidget(self.cancel_btn)
        buttons.addWidget(self.save_btn)
        layout.addLayout(buttons)

        self._bridge = _CaptureBridge()
        self._bridge.changed.connect(self._on_combo_changed)
        self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._listener.start()
        self._mouse_listener = mouse.Listener(on_click=self._on_click)
        self._mouse_listener.start()

    # -- pynput callbacks (run on the listener thread) --------------------
    def _on_click(self, x, y, button, pressed):
        if not pressed:
            return
        if self._point_on_own_buttons(x, y):
            return
        name = _MOUSE_BUTTON_NAMES.get(button)
        if name:
            combo = "+".join(sorted(self._held_modifiers, key=_MODIFIER_ORDER.index) + [name])
            self._bridge.changed.emit(combo)

    def _point_on_own_buttons(self, x, y):
        for rect in (self._save_btn_rect, self._cancel_btn_rect):
            if rect is not None and rect.contains(int(x), int(y)):
                return True
        return False

    def _on_press(self, key):
        if isinstance(key, keyboard.Key):
            raw = key.name.upper()
            if raw in _MODIFIER_NAMES:
                self._held_modifiers.add(_base_name(raw))
                self._bridge.changed.emit(self._format_combo(pending=True))
                return
        name = _key_display_name(key)
        if name:
            combo = "+".join(sorted(self._held_modifiers, key=_MODIFIER_ORDER.index) + [name])
            self._bridge.changed.emit(combo)

    def _on_release(self, key):
        if isinstance(key, keyboard.Key):
            raw = key.name.upper()
            if raw in _MODIFIER_NAMES:
                self._held_modifiers.discard(_base_name(raw))

    def _format_combo(self, pending=False):
        mods = sorted(self._held_modifiers, key=_MODIFIER_ORDER.index)
        suffix = "+..." if pending else ""
        return "+".join(mods) + suffix if mods else "..."

    # -- Qt main thread ----------------------------------------------------
    def _on_combo_changed(self, combo: str):
        self.preview.setText(combo)
        if not combo.endswith("..."):
            self._current_combo = combo
            self.save_btn.setEnabled(True)

    def _on_save(self):
        if self._current_combo:
            self.result_hotkey = self._current_combo
            self.accept()

    def _refresh_button_rects(self):
        self._save_btn_rect = QRect(
            self.save_btn.mapToGlobal(QPoint(0, 0)), self.save_btn.size())
        self._cancel_btn_rect = QRect(
            self.cancel_btn.mapToGlobal(QPoint(0, 0)), self.cancel_btn.size())

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_button_rects()

    def moveEvent(self, event):
        super().moveEvent(event)
        self._refresh_button_rects()

    def _stop_listener(self):
        if self._listener.running:
            self._listener.stop()
        if self._mouse_listener.running:
            self._mouse_listener.stop()

    def closeEvent(self, event):
        self._stop_listener()
        super().closeEvent(event)

    def done(self, result):
        self._stop_listener()
        super().done(result)


class HotkeyPickerButton(QPushButton):
    """Button showing the current hotkey; click it and press the desired
    key combo — no typing required. Used for both global hotkeys
    (Settings) and per-script binds (script manager)."""

    def __init__(self, value: str, lang: str, parent=None):
        super().__init__(parent)
        self.lang = lang
        self.value = value or ""
        self.setObjectName("hotkeyFieldButton")
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._capture)
        self._refresh_text()

    def _refresh_text(self):
        self.setText(self.value if self.value else tr("hotkey_optional_placeholder", self.lang))

    def _capture(self):
        dlg = KeyCaptureDialog(self.window(), lang=self.lang)
        if dlg.exec() and dlg.result_hotkey:
            self.value = dlg.result_hotkey
            self._refresh_text()

    def retranslate(self, lang: str):
        self.lang = lang
        self._refresh_text()
