"""Tests for core.dryrun — the "what would happen" text report (v3 language)."""

from core.parser import parse_program
from core.dryrun import dry_run


def test_dry_run_lists_each_command():
    ast = parse_program("hold W 2s\nwait 0.5s\ntap SPACE 5")
    report = dry_run(ast)
    assert "удержание 2 сек" in report
    assert "Пауза 0.5 сек" in report
    assert "5 нажатий" in report
    assert "Итого:" in report


def test_dry_run_does_not_expand_large_repeats():
    ast = parse_program('row x = hold W 0.05s\npaff("x"*100)')
    report = dry_run(ast)
    assert report.count("удержание 0.05 сек") == 1
    assert "× 100 раз" in report


def test_dry_run_marks_together_branches():
    ast = parse_program("together { hold W 1s; hold D 1s }")
    report = dry_run(ast)
    assert "Одновременно:" in report
    assert "W — удержание 1 сек" in report
    assert "D — удержание 1 сек" in report


def test_dry_run_shows_coordinates():
    ast = parse_program('tap LMB 3 at "1200,650"')
    report = dry_run(ast)
    assert "в точке (1200, 650)" in report


def test_dry_run_shows_move():
    ast = parse_program('move "500,400"')
    report = dry_run(ast)
    assert "Курсор → (500, 400)" in report


def test_dry_run_shows_ram_blocks():
    ast = parse_program("ram1 { hold W 1s }\nram2 { tap SPACE 5 }")
    report = dry_run(ast)
    assert "ram1:" in report
    assert "ram2:" in report
    assert "Всего ram-блоков: 2" in report


def test_dry_run_shows_auto_click():
    ast = parse_program("tap RMB auto 10s")
    report = dry_run(ast)
    assert "автоклик 10 сек" in report


def test_dry_run_ends_with_total_time_for_normal_scripts():
    report = dry_run(parse_program("hold W 1s"))
    assert report.strip().endswith("сек") or report.strip().endswith("мс")
