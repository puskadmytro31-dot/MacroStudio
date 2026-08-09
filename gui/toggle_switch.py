"""A compact pill-style on/off switch used for the per-script boolean
options ("block input while running" / "override motion settings").

Drawn entirely in paintEvent rather than styled through QSS: giving a
QCheckBox a widget-level object-name rule (as the old "cardCheck" style
did) makes Qt paint an opaque styled background behind the *whole*
widget once no explicit background is set, which is what produced the
black boxes behind those two rows. A custom-painted QAbstractButton
sidesteps that class of bug entirely and also gives a nicer, animated
result than QSS checkbox indicators can.

Visually it follows the same monochrome "white fill = active" language
already used elsewhere in the app (primaryButton, langPill:checked)
rather than introducing a one-off accent color just for this control.
"""

from PySide6.QtCore import Qt, QRectF, QPropertyAnimation, QEasingCurve, Property
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget, QHBoxLayout, QLabel

from . import icons
from . import scaling

_W, _H = 38, 21
_MARGIN = 3.0


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        scaling.fixed_size(self, _W, _H)
        self._knob_pos = 0.0  # 0 = off (left), 1 = on (right)
        self._anim = QPropertyAnimation(self, b"knobPos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate_to)

    def _animate_to(self, checked):
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def getKnobPos(self):
        return self._knob_pos

    def setKnobPos(self, value):
        self._knob_pos = value
        self.update()

    knobPos = Property(float, getKnobPos, setKnobPos)

    def setChecked(self, checked):
        super().setChecked(checked)
        self._knob_pos = 1.0 if checked else 0.0
        self.update()

    def sizeHint(self):
        return self.size()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    @staticmethod
    def _lerp(c1, c2, t):
        return QColor(
            int(c1.red() + (c2.red() - c1.red()) * t),
            int(c1.green() + (c2.green() - c1.green()) * t),
            int(c1.blue() + (c2.blue() - c1.blue()) * t),
        )

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2
        enabled = self.isEnabled()
        hovered = self.underMouse() and enabled
        t = self._knob_pos

        off_bg = QColor("#26272b" if hovered else "#1c1d20")
        on_bg = QColor("#f2f2f3")
        off_border = QColor("#5a5c63" if hovered else "#3a3b40")
        on_border = on_bg

        if enabled:
            track = self._lerp(off_bg, on_bg, t)
            border = self._lerp(off_border, on_border, t)
            off_knob = QColor("#9a9ca3" if hovered else "#7a7c82")
            knob_color = self._lerp(off_knob, QColor("#131416"), t)
        else:
            track = QColor("#1e1f22")
            border = QColor("#2c2d31")
            knob_color = QColor("#4a4b52")

        p.setPen(QPen(border, 1))
        p.setBrush(track)
        p.drawRoundedRect(rect, radius, radius)

        d = rect.height() - _MARGIN * 2
        x = rect.left() + _MARGIN + (rect.width() - _MARGIN * 2 - d) * t
        p.setPen(Qt.NoPen)
        p.setBrush(knob_color)
        p.drawEllipse(QRectF(x, rect.top() + _MARGIN, d, d))


class ToggleRow(QWidget):
    """Optional icon + label (left, elides never — wraps via the card's
    own width) + switch (right). Clicking anywhere in the row toggles
    it, not just the switch itself, matching how most settings lists
    behave.

    The label is set transparent to mouse events on purpose: a plain
    QLabel that receives a click just swallows it (QWidget's default
    mousePressEvent ignores the event without forwarding it to the
    parent), so without this the row's own mousePressEvent below would
    only ever fire for clicks landing on the thin gap between the label
    and the switch — "clicking anywhere" would silently only work on a
    few stray pixels."""

    def __init__(self, text, checked=False, icon_name=None, parent=None,
                 label_width=None, content_margins=(0, 0, 0, 0)):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        # Plain QWidget subclass shown directly on a card: without this it
        # would inherit the app's base QWidget background rule and paint an
        # opaque rectangle behind itself that doesn't match the card
        # underneath — the same "black box" bug described above for the
        # switch itself, reintroduced one level up by this row wrapper.
        self.setObjectName("cardTransparentRow")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(*content_margins)
        # 8px icon-to-label gap matches _Row's _ICON_GAP in
        # script_settings_dialog.py, so icon+label together are exactly
        # as wide there as here — otherwise the switch would land a few
        # pixels off from the field/slider/hotkey controls above and
        # below it.
        layout.setSpacing(8)

        if icon_name:
            self.icon_label = QLabel()
            self.icon_label.setPixmap(icons.pixmap(icon_name, "#a9abb1", 16))
            scaling.fixed_size(self.icon_label, 16, 16)
            self.icon_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            layout.addWidget(self.icon_label, 0, Qt.AlignTop if label_width else 0)
        else:
            self.icon_label = None

        self.label = QLabel(text)
        self.label.setObjectName("toggleLabel")
        self.label.setWordWrap(True)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.switch = ToggleSwitch()
        self.switch.setChecked(checked)

        # With a fixed label_width (the card's shared label column, same
        # as every other row's — see script_settings_dialog.py's _Row) the
        # switch is pushed out to the row's right edge by an explicit
        # stretch instead of the label's own stretch factor, so it lands
        # under the field/slider/hotkey control in the row above/below it.
        # Without one (unused elsewhere today, kept for older callers) the
        # label just grows to fill the row as it always did.
        if label_width:
            scaling.fixed_width(self.label, label_width)
            layout.addWidget(self.label, 0, Qt.AlignVCenter)
            layout.addStretch(1)
        else:
            layout.addWidget(self.label, 1)
        layout.addWidget(self.switch, 0, Qt.AlignVCenter | Qt.AlignRight)

    def isChecked(self):
        return self.switch.isChecked()

    def setChecked(self, checked):
        self.switch.setChecked(checked)

    def setText(self, text):
        self.label.setText(text)

    def setToolTip(self, tip):
        super().setToolTip(tip)
        self.label.setToolTip(tip)
        self.switch.setToolTip(tip)

    @property
    def toggled(self):
        return self.switch.toggled

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.switch.toggle()
        super().mousePressEvent(event)
