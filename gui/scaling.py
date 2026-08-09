"""
Interface scaling (the "Размер интерфейса" slider).

Why this module exists
----------------------
Scaling the app used to mean one thing only: rewriting every
``font-size: Npx`` in the stylesheet. Text got bigger, but nothing that
holds text did — every ``setFixedHeight`` / ``setFixedWidth`` /
``setFixedSize`` / ``setIconSize`` call in the GUI is a raw pixel number
baked in at build time, and QSS ``padding`` / ``min-width`` /
``border-radius`` were left alone too. At 150% that meant 19px text inside
a 28px-tall pill with 6px padding: clipped labels, cut-off buttons, a
sidebar too narrow for its own nav items. At 80% it meant the opposite —
small text rattling around in full-size chrome.

So sizes have to scale together with text, and they have to do it *live*,
without restarting or rebuilding the widget tree.

How it works
------------
Every fixed dimension in the GUI goes through one of the helpers below
instead of calling the Qt setter directly. Each helper records the widget
plus its **base** (100%) value in a registry and then applies the scaled
value. Changing the scale re-walks that registry and re-applies every
entry, so one call updates the whole window at once.

Base values are always authored at 100% — read the call sites as ordinary
pixel sizes and let this module do the arithmetic.

Widgets destroyed on the C++ side (the Settings page rebuilds itself on
every language click, for instance) are pruned from the registry the next
time it is walked, so it does not grow without bound.
"""

import re

from PySide6.QtCore import QSize

try:  # ships with PySide6; the fallback keeps this module importable alone
    from shiboken6 import isValid as _is_alive
except ImportError:  # pragma: no cover - defensive
    def _is_alive(_obj):
        return True


SCALE_MIN = 80
SCALE_MAX = 150
SCALE_DEFAULT = 100

# The editor's font size follows the same slider rather than being its own
# setting, anchored so 100% still means the historical default of 13px
# (matches DEFAULT_SETTINGS["font_size"]). Clamped because the editor stops
# being usable outside this range even if the slider range grows later.
_BASE_FONT_SIZE = 13
_FONT_SIZE_MIN = 8
_FONT_SIZE_MAX = 32


def font_size_for(scale_percent):
    """Editor font size (px) for a given interface scale percentage."""
    size = round(_BASE_FONT_SIZE * scale_percent / 100)
    return max(_FONT_SIZE_MIN, min(_FONT_SIZE_MAX, size))

_scale = 1.0
# [(widget, apply_fn)] — apply_fn takes the widget and re-applies its own
# scaled dimension. Strong references, pruned via _is_alive (see module
# docstring); a weakref would be wrong here because PySide6 can drop the
# Python wrapper of a widget whose C++ side is still very much alive.
_registry = []


def scale_factor():
    return _scale


def px(value):
    """Scale one base (100%) pixel value. Never returns 0 — a scaled-away
    border or divider would silently vanish from the layout."""
    return max(1, round(value * _scale))


def set_scale(percent):
    """Set the interface scale and immediately re-apply every registered
    dimension. Safe to call with the value already in effect."""
    global _scale
    percent = max(SCALE_MIN, min(SCALE_MAX, int(percent)))
    _scale = percent / 100.0
    _reapply()


def _register(widget, apply_fn):
    _registry.append((widget, apply_fn))
    apply_fn(widget)


def _reapply():
    alive = []
    for widget, apply_fn in _registry:
        if not _is_alive(widget):
            continue
        try:
            apply_fn(widget)
        except RuntimeError:
            # C++ object went away between the isValid check and the call.
            continue
        alive.append((widget, apply_fn))
    _registry[:] = alive


# -- the setter helpers ------------------------------------------------
# Each takes base (100%) values. The apply function deliberately receives
# the widget as an argument rather than closing over it, so the registry
# holds exactly one reference per entry and pruning actually frees it.

def fixed_height(widget, height):
    _register(widget, lambda w: w.setFixedHeight(px(height)))


def fixed_width(widget, width):
    _register(widget, lambda w: w.setFixedWidth(px(width)))


def fixed_size(widget, width, height):
    _register(widget, lambda w: w.setFixedSize(px(width), px(height)))


def minimum_height(widget, height):
    _register(widget, lambda w: w.setMinimumHeight(px(height)))


def maximum_width(widget, width):
    _register(widget, lambda w: w.setMaximumWidth(px(width)))


def icon_size(widget, size):
    _register(widget, lambda w: w.setIconSize(QSize(px(size), px(size))))


def scaled_icon(widget, name, color, size):
    """Icon buttons need both the QIcon *and* the icon size rescaled —
    a QIcon rendered at 15px and then displayed at 22px is visibly soft,
    so the pixmap is re-rendered at the new size rather than stretched."""
    from . import icons

    def apply(w):
        s = px(size)
        w.setIcon(icons.icon(name, color, s))
        w.setIconSize(QSize(s, s))

    _register(widget, apply)


def scaled_pixmap_label(label, name, color, size):
    """Same idea for a QLabel showing an icon pixmap (the Home cards)."""
    from . import icons

    def apply(w):
        w.setPixmap(icons.pixmap(name, color, px(size)))

    _register(label, apply)


# -- stylesheet ---------------------------------------------------------
# Properties whose px values must grow with the text they surround. A pill
# whose font goes 13px -> 19px but keeps 6px of padding and a 72px min-width
# ends up with clipped text, so padding/radius/min-max box sizes all scale.
#
# Deliberately NOT here:
#   border      - hairlines read best at 1px at every scale
#   top/left    - used only for 1px seam nudges (QTabWidget::pane)
#   letter-spacing - sub-pixel values that don't survive rounding
_SCALED_QSS_PROPS = (
    "font-size",
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left",
    "border-radius",
    "border-top-left-radius", "border-top-right-radius",
    "border-bottom-left-radius", "border-bottom-right-radius",
    "min-width", "max-width", "min-height", "max-height",
    "width", "height",
)

_QSS_RULE = re.compile(
    r"\b(" + "|".join(p.replace("-", r"\-") for p in _SCALED_QSS_PROPS) + r")\s*:\s*([^;{}]+)"
)
_QSS_PX = re.compile(r"(-?\d+)px")


def scale_qss(qss):
    """Return `qss` with every scalable px length multiplied by the current
    scale. A no-op at 100%, so the stylesheet is passed through untouched
    in the common case."""
    if _scale == 1.0:
        return qss

    def scale_value(match):
        prop, value = match.group(1), match.group(2)
        return f"{prop}: {_QSS_PX.sub(_scale_px, value)}"

    def _scale_px(m):
        raw = int(m.group(1))
        scaled = round(raw * _scale)
        # Preserve sign and never collapse a non-zero length to nothing.
        if raw and scaled == 0:
            scaled = 1 if raw > 0 else -1
        return f"{scaled}px"

    return _QSS_RULE.sub(scale_value, qss)
