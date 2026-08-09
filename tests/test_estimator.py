"""Tests for core.estimator — the script execution time calculator (v3 language)."""

import pytest

from core.parser import parse_program
from core.estimator import estimate_seconds, format_duration
from core.timing import TAP_GAP


def test_hold_duration():
    ast = parse_program("hold W 2s")
    assert estimate_seconds(ast) == pytest.approx(2.0)


def test_tap_uses_gap_between_presses_not_after_last():
    ast = parse_program("tap SPACE 5")
    assert estimate_seconds(ast) == pytest.approx(TAP_GAP * 4)


def test_sequence_sums_durations_plus_auto_gap():
    ast = parse_program("hold W 1s\nhold S 1s")
    assert estimate_seconds(ast) == pytest.approx(2.0 + TAP_GAP)


def test_together_takes_the_slower_branch_not_the_sum():
    ast = parse_program("together { hold W 2s; hold D 0.5s }")
    assert estimate_seconds(ast) == pytest.approx(2.0)


def test_wait_counts_its_own_duration():
    ast = parse_program("wait 1.5s")
    assert estimate_seconds(ast) == pytest.approx(1.5)


def test_move_and_text_are_instant():
    assert estimate_seconds(parse_program('move "10,10"')) == pytest.approx(0.0)
    assert estimate_seconds(parse_program("text(A, B, C)")) == pytest.approx(0.0)


def test_tap_auto_duration_is_estimated_directly():
    ast = parse_program("tap RMB auto 10s")
    assert estimate_seconds(ast) == pytest.approx(10.0)


def test_paff_repeat_adds_gap_between_iterations():
    ast = parse_program('row x = hold W 1s\npaff("x"*5)')
    expected = 1.0 * 5 + TAP_GAP * 4
    assert estimate_seconds(ast) == pytest.approx(expected)


def test_nested_paff_repeat():
    ast = parse_program('row x = tap A 1\npaff(("x"*10)*10)')
    per_x = 0.0  # a single tap has no internal gap
    inner = per_x * 10 + TAP_GAP * 9
    outer = inner * 10 + TAP_GAP * 9
    assert estimate_seconds(ast) == pytest.approx(outer)


def test_ram_program_sums_all_blocks():
    ast = parse_program("ram1 { hold W 1s }\nram2 { hold S 2s }")
    assert estimate_seconds(ast) == pytest.approx(3.0)


@pytest.mark.parametrize("seconds,expected_prefix", [
    (0.05, "~50 мс"),
    (2.6, "~2.6 сек"),
    (125.0, "~2 мин"),
])
def test_format_duration_human_readable(seconds, expected_prefix):
    assert format_duration(seconds).startswith(expected_prefix)
