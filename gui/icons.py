"""
Small line-icon set drawn with QPainter (no external image files, so it
never breaks in a packaged build). Style matches the reference screenshots
the app is chasing: clean 2px-ish rounded strokes, no fill, 24x24 grid.

Every function returns a QIcon rendered at a given pixel size + color, so
the same drawing code serves the sidebar, the top bar and the home cards.
"""

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor, QPainterPath


def _canvas(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    scale = size / 24.0
    p.scale(scale, scale)
    pen = QPen(QColor(_current_color))
    pen.setWidthF(2.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    return pix, p


_current_color = "#ffffff"


def _make(draw_fn, color, size):
    global _current_color
    _current_color = color
    pix, p = _canvas(size)
    draw_fn(p)
    p.end()
    return QIcon(pix)


def _icon(name, color="#ffffff", size=24):
    return _make(_DRAWERS[name], color, size)


# -- individual glyphs (24x24 viewbox) --------------------------------------

def _draw_chevron_left(p):
    p.drawPolyline([QPointF(15, 5), QPointF(8, 12), QPointF(15, 19)])


def _draw_chevron_right(p):
    p.drawPolyline([QPointF(9, 5), QPointF(16, 12), QPointF(9, 19)])


def _draw_more_vertical(p):
    pen = p.pen()
    pen.setWidthF(2.6)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    for cy in (5.5, 12, 18.5):
        p.drawPoint(QPointF(12, cy))


def _draw_home(p):
    p.drawPolyline([QPointF(4, 11), QPointF(12, 4), QPointF(20, 11)])
    p.drawLine(QPointF(6, 9.5), QPointF(6, 20))
    p.drawLine(QPointF(18, 9.5), QPointF(18, 20))
    p.drawLine(QPointF(6, 20), QPointF(18, 20))
    p.drawLine(QPointF(9.5, 20), QPointF(9.5, 14))
    p.drawLine(QPointF(14.5, 20), QPointF(14.5, 14))
    p.drawLine(QPointF(9.5, 14), QPointF(14.5, 14))


def _draw_file(p):
    path = QPainterPath()
    path.moveTo(6.5, 3.5)
    path.lineTo(14, 3.5)
    path.lineTo(18.5, 8)
    path.lineTo(18.5, 20.5)
    path.lineTo(6.5, 20.5)
    path.closeSubpath()
    p.drawPath(path)
    p.drawPolyline([QPointF(14, 3.5), QPointF(14, 8), QPointF(18.5, 8)])
    p.drawLine(QPointF(9.2, 13), QPointF(15.8, 13))
    p.drawLine(QPointF(9.2, 16.6), QPointF(15.8, 16.6))


def _draw_plus_square(p):
    p.drawRoundedRect(QRectF(3.5, 3.5, 17, 17), 5, 5)
    p.drawLine(QPointF(12, 8), QPointF(12, 16))
    p.drawLine(QPointF(8, 12), QPointF(16, 12))


def _draw_plus(p):
    p.drawLine(QPointF(12, 5), QPointF(12, 19))
    p.drawLine(QPointF(5, 12), QPointF(19, 12))


def _draw_folder(p):
    p.drawPolyline([QPointF(3, 8), QPointF(3, 19), QPointF(21, 19), QPointF(21, 8)])
    p.drawPolyline([QPointF(3, 8), QPointF(3, 5), QPointF(9.5, 5),
                    QPointF(11.5, 8), QPointF(21, 8)])


def _draw_gear(p):
    # A "sliders" glyph reads more clearly as Settings at small sizes
    # than a literal gear does — keeping the function/key name "gear"
    # since that's what every call site already asks for.
    p.drawLine(QPointF(4, 7), QPointF(20, 7))
    p.drawLine(QPointF(4, 12), QPointF(20, 12))
    p.drawLine(QPointF(4, 17), QPointF(20, 17))
    p.setBrush(QColor(_current_color))
    p.drawEllipse(QPointF(15, 7), 2.0, 2.0)
    p.drawEllipse(QPointF(9, 12), 2.0, 2.0)
    p.drawEllipse(QPointF(13, 17), 2.0, 2.0)
    p.setBrush(Qt.NoBrush)


def _draw_help_circle(p):
    p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
    path = QPainterPath()
    path.moveTo(9.4, 9.6)
    path.cubicTo(9.4, 7.2, 14.6, 7.0, 14.6, 9.8)
    path.cubicTo(14.6, 11.8, 12, 11.6, 12, 14.4)
    p.drawPath(path)
    pen = p.pen()
    pen.setWidthF(2.6)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawPoint(QPointF(12, 17.6))


def _draw_search(p):
    p.drawEllipse(QPointF(10.8, 10.8), 6.3, 6.3)
    p.drawLine(QPointF(15.3, 15.3), QPointF(20, 20))


def _draw_x(p):
    p.drawLine(QPointF(6, 6), QPointF(18, 18))
    p.drawLine(QPointF(18, 6), QPointF(6, 18))


def _draw_reset(p):
    # A counter-clockwise "undo/refresh" arrow.
    p.drawArc(QRectF(4.5, 4.5, 15, 15), 40 * 16, 260 * 16)
    p.drawPolyline([QPointF(4.3, 8.6), QPointF(4.3, 3.6), QPointF(9.3, 4.4)])


def _draw_play(p):
    """Filled triangle used on the Run button."""
    path = QPainterPath()
    path.moveTo(7.5, 4.8)
    path.lineTo(19, 12)
    path.lineTo(7.5, 19.2)
    path.closeSubpath()
    p.setBrush(QColor(_current_color))
    p.drawPath(path)
    p.setBrush(Qt.NoBrush)


def _draw_stop_square(p):
    """Filled rounded square used on the Stop button."""
    p.setBrush(QColor(_current_color))
    p.drawRoundedRect(QRectF(6, 6, 12, 12), 2.5, 2.5)
    p.setBrush(Qt.NoBrush)


def _draw_script_settings(p):
    """Three horizontal sliders at different positions — compact settings
    / adjustments glyph for the per-script settings button."""
    p.drawLine(QPointF(5, 6), QPointF(19, 6))
    p.drawLine(QPointF(5, 12), QPointF(19, 12))
    p.drawLine(QPointF(5, 18), QPointF(19, 18))
    p.setBrush(QColor(_current_color))
    p.drawEllipse(QPointF(17, 6), 2.4, 2.4)
    p.drawEllipse(QPointF(9, 12), 2.4, 2.4)
    p.drawEllipse(QPointF(13, 18), 2.4, 2.4)
    p.setBrush(Qt.NoBrush)


_DRAWERS = {
    "chevron_left": _draw_chevron_left,
    "chevron_right": _draw_chevron_right,
    "more_vertical": _draw_more_vertical,
    "home": _draw_home,
    "file": _draw_file,
    "plus_square": _draw_plus_square,
    "plus": _draw_plus,
    "folder": _draw_folder,
    "gear": _draw_gear,
    "help_circle": _draw_help_circle,
    "search": _draw_search,
    "x": _draw_x,
    "reset": _draw_reset,
    "play": _draw_play,
    "stop_square": _draw_stop_square,
    "script_settings": _draw_script_settings,
}


def icon(name, color="#ffffff", size=24):
    """Return a QIcon for `name` (see _DRAWERS keys), tinted `color`."""
    return _icon(name, color=color, size=size)


def pixmap(name, color="#ffffff", size=24):
    return icon(name, color, size).pixmap(size, size)
