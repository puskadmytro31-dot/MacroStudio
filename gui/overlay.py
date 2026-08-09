from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame


class ModalOverlay(QWidget):
    """A translucent scrim + centered card, drawn on top of the window's
    own content instead of opening a separate top-level window. Used for
    short interactions (naming a new script, confirming a reset) that
    used to be QDialog popups.

    Usage:
        overlay = ModalOverlay(host_widget)
        overlay.set_content(some_card_widget)
        overlay.show_overlay()
        ...
        overlay.hide_overlay()
    """

    def __init__(self, host: QWidget):
        super().__init__(host)
        self._host = host
        self.setObjectName("modalScrim")
        self.setAutoFillBackground(False)
        self.hide()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addStretch(1)

        # The card sits in a content-height row. The former nested vertical
        # layout expanded that row to the overlay's full height, making both
        # modal cards look like full-screen panels.
        card_row = QHBoxLayout()
        card_row.addStretch(1)
        self._card_slot = QVBoxLayout()
        self._card_slot.setSizeConstraint(QVBoxLayout.SetFixedSize)
        card_row.addLayout(self._card_slot)
        card_row.addStretch(1)
        outer.addLayout(card_row)
        outer.addStretch(1)

        self._card = None
        host.installEventFilter(self)

    def set_content(self, card: QFrame):
        if self._card is not None:
            self._card_slot.removeWidget(self._card)
            self._card.setParent(None)
        self._card = card
        self._card_slot.addWidget(card)

    def show_overlay(self):
        self.setGeometry(self._host.rect())
        self.raise_()
        self.show()
        if self._card is not None:
            self._card.setFocus()

    def hide_overlay(self):
        self.hide()

    def eventFilter(self, obj, event):
        if obj is self._host and event.type() == event.Type.Resize:
            if self.isVisible():
                self.setGeometry(self._host.rect())
        return False

    def mousePressEvent(self, event):
        # Click on the scrim (outside the card) dismisses, same as a
        # dialog losing focus — but never eat clicks meant for the card.
        if self._card is not None and not self._card.geometry().contains(event.pos()):
            self.hide_overlay()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        # Escape dismisses, same as clicking the scrim. A key event only
        # reaches here once the focused child widget inside the card has
        # declined it (Qt's normal unhandled-key propagation up the
        # parent chain), so this never steals Escape from something that
        # wants it itself (e.g. a popup already using it to close).
        if event.key() == Qt.Key_Escape:
            self.hide_overlay()
            return
        super().keyPressEvent(event)
