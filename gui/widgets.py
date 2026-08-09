"""Small shared widgets used across multiple pages/dialogs."""

from PySide6.QtWidgets import QSlider


class NoWheelSlider(QSlider):
    """A QSlider that ignores mouse-wheel scrolling entirely.

    Every slider in the app should only move when the user actually
    drags the handle (or clicks the track) — a stray scroll while
    passing the mouse over a settings page must never silently change
    a value. Ignoring the event here (instead of accepting/handling it)
    also lets it bubble up to a parent QScrollArea, so scrolling the
    page still works normally when the cursor happens to be over a
    slider.
    """

    def wheelEvent(self, event):
        event.ignore()
