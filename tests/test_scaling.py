"""Interface-scale tests.

The scale slider's whole job is that text and the boxes around it grow
*together*. These lock down both halves: the stylesheet rewrite and the
live re-application of Python-side fixed sizes.
"""

import pytest

from gui import scaling


@pytest.fixture(autouse=True)
def _reset_scale():
    """Every test starts and ends at 100% — the scale is module-global."""
    scaling.set_scale(100)
    yield
    scaling.set_scale(100)


# -- px() ---------------------------------------------------------------

def test_px_is_identity_at_100_percent():
    assert scaling.px(40) == 40


def test_px_scales_up_and_down():
    scaling.set_scale(150)
    assert scaling.px(40) == 60
    scaling.set_scale(80)
    assert scaling.px(40) == 32


def test_px_never_collapses_a_hairline_to_zero():
    """A 1px divider scaled by 0.8 rounds to 1, not 0 — a 0px widget
    silently disappears from the layout."""
    scaling.set_scale(80)
    assert scaling.px(1) == 1


def test_set_scale_clamps_to_the_supported_range():
    scaling.set_scale(10_000)
    assert scaling.scale_factor() == scaling.SCALE_MAX / 100
    scaling.set_scale(1)
    assert scaling.scale_factor() == scaling.SCALE_MIN / 100


# -- stylesheet rewriting ------------------------------------------------

def test_qss_is_untouched_at_100_percent():
    qss = "QPushButton { font-size: 13px; padding: 6px 14px; }"
    assert scaling.scale_qss(qss) == qss


def test_qss_scales_font_and_the_box_around_it():
    """The original bug: only font-size scaled, so bigger text ended up
    clipped inside same-size padding and min-width."""
    qss = "QPushButton { font-size: 12px; padding: 6px 14px; min-width: 72px; border-radius: 7px; }"
    scaling.set_scale(150)
    out = scaling.scale_qss(qss)
    assert "font-size: 18px" in out
    assert "padding: 9px 21px" in out
    assert "min-width: 108px" in out
    # 7 * 1.5 == 10.5, and round() is banker's rounding -> 10.
    assert "border-radius: 10px" in out


def test_qss_leaves_border_widths_alone():
    """Hairlines stay crisp at 1px instead of blurring to 2px."""
    scaling.set_scale(150)
    out = scaling.scale_qss("QFrame { border: 1px solid #2c2d31; }")
    assert "border: 1px solid" in out


def test_qss_preserves_negative_offsets():
    scaling.set_scale(150)
    out = scaling.scale_qss("QTabWidget::pane { top: -1px; }")
    assert "top: -1px" in out


def test_qss_zero_stays_zero():
    scaling.set_scale(150)
    out = scaling.scale_qss("QPushButton { padding: 0px 20px; }")
    assert "padding: 0px 30px" in out


# -- live re-application -------------------------------------------------

def test_registered_widget_follows_a_later_scale_change(qapp):
    from PySide6.QtWidgets import QPushButton
    btn = QPushButton()
    scaling.fixed_height(btn, 32)
    assert btn.height() == 32

    scaling.set_scale(150)
    assert btn.height() == 48
    scaling.set_scale(80)
    assert btn.height() == 26


def test_registered_icon_button_rerenders_at_the_new_size(qapp):
    from PySide6.QtWidgets import QPushButton
    btn = QPushButton()
    scaling.scaled_icon(btn, "x", "#ffffff", 10)
    assert btn.iconSize().width() == 10

    scaling.set_scale(150)
    assert btn.iconSize().width() == 15


def test_deleted_widgets_are_pruned_from_the_registry(qapp):
    """The Settings page rebuilds itself on every language click, so the
    registry has to shed dead widgets or it grows without bound."""
    from PySide6.QtWidgets import QPushButton
    import shiboken6

    before = len(scaling._registry)
    doomed = QPushButton()
    scaling.fixed_height(doomed, 20)
    assert len(scaling._registry) == before + 1

    shiboken6.delete(doomed)
    scaling.set_scale(120)  # walks and prunes
    assert len(scaling._registry) == before


# -- editor font ---------------------------------------------------------

def test_font_size_tracks_the_scale():
    assert scaling.font_size_for(100) == 13
    assert scaling.font_size_for(150) == 20
    assert scaling.font_size_for(80) == 10


def test_font_size_is_clamped_to_something_readable():
    assert scaling.font_size_for(1) >= 8
    assert scaling.font_size_for(10_000) <= 32
