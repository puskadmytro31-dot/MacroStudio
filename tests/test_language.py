"""
Tests for the MacroStudio v3 language (core.lexer + core.parser).

Run with: pytest tests/test_language.py -v
"""

import pytest

from core.parser import (
    parse_program, ParseError, Command, Wait, Move, Text, NoOp,
    Seq, Par, Repeat, RamProgram,
)


# ---------------------------------------------------------------------------
# Basic commands
# ---------------------------------------------------------------------------

def test_hold():
    ast = parse_program("hold W 20s")
    assert isinstance(ast, Command)
    assert ast.name == "W" and ast.mode == "hold" and ast.amount == 20.0


def test_hold_without_s_suffix_still_works():
    ast = parse_program("hold W 20")
    assert ast.amount == 20.0


def test_tap():
    ast = parse_program("tap SPACE 20")
    assert isinstance(ast, Command)
    assert ast.mode == "tap" and ast.amount == 20.0


def test_wait():
    ast = parse_program("wait 1.5s")
    assert isinstance(ast, Wait)
    assert ast.duration == 1.5


def test_move():
    ast = parse_program('move "1200,650"')
    assert isinstance(ast, Move)
    assert ast.coords == (1200.0, 650.0)


def test_action_with_at_coordinates():
    ast = parse_program('tap LMB 20 at "1200,650"')
    assert ast.coords == (1200.0, 650.0)
    assert ast.mode == "tap" and ast.amount == 20


def test_hold_with_at():
    ast = parse_program('hold RMB 0.5s at "800,400"')
    assert ast.coords == (800.0, 400.0)
    assert ast.mode == "hold" and ast.amount == 0.5


def test_digit_key_name():
    ast = parse_program("tap 9 10")
    assert ast.name == "9"


def test_any_key_works_with_at():
    ast = parse_program('hold E 2s at "800,400"')
    assert ast.name == "E"


def test_symbol_key_slash_works_everywhere():
    assert parse_program("hold / 0.1s").name == "/"
    assert parse_program("tap / 5").name == "/"
    ast = parse_program("together { hold / 0.1s; hold W 0.1s }")
    assert isinstance(ast, Par)
    ast = parse_program('row x = tap / 3\npaff("x")')
    assert ast.name == "/"


def test_tap_auto_on_mouse_buttons():
    ast = parse_program("tap RMB auto 10s")
    assert ast.mode == "tap"
    assert ast.auto_seconds == 10.0
    ast2 = parse_program("tap lmb auto 5s")
    assert ast2.auto_seconds == 5.0


def test_tap_auto_with_at_coordinates():
    ast = parse_program('tap lmb auto 5s at "800,400"')
    assert ast.auto_seconds == 5.0
    assert ast.coords == (800.0, 400.0)


def test_tap_auto_rejects_non_mouse_keys():
    with pytest.raises(ParseError):
        parse_program("tap W auto 10s")
    with pytest.raises(ParseError):
        parse_program("tap SPACE auto 5s")


def test_tap_auto_rejects_zero_or_negative_duration():
    with pytest.raises(ParseError):
        parse_program("tap RMB auto 0s")


# ---------------------------------------------------------------------------
# Sequencing
# ---------------------------------------------------------------------------

def test_multiple_lines_run_in_sequence():
    ast = parse_program("hold W 1s\nhold S 1s\ntap SPACE 5")
    assert isinstance(ast, Seq)
    assert len(ast.items) == 3


# ---------------------------------------------------------------------------
# together
# ---------------------------------------------------------------------------

def test_together_becomes_par():
    ast = parse_program("together { hold W 1s; hold D 1s }")
    assert isinstance(ast, Par)
    assert len(ast.items) == 2


def test_together_without_semicolons():
    ast = parse_program("together { hold W 1s\nhold D 1s }")
    assert isinstance(ast, Par)
    assert len(ast.items) == 2


def test_together_rejects_duplicate_key():
    with pytest.raises(ParseError):
        parse_program("together { hold W 1s; tap W 5 }")


def test_together_rejects_duplicate_key_through_row_paff():
    with pytest.raises(ParseError):
        parse_program('row combo = hold W 1s\ntogether { paff("combo"); tap W 5 }')


def test_together_allows_many_commands():
    ast = parse_program(
        "together { hold a 1s; hold b 1s; hold c 1s; hold d 1s; hold e 1s; hold f 1s }"
    )
    assert isinstance(ast, Par)
    assert len(ast.items) == 6


# ---------------------------------------------------------------------------
# row / paff variables
# ---------------------------------------------------------------------------

def test_row_and_paff():
    ast = parse_program('row intro = hold W 1s\npaff("intro")')
    assert isinstance(ast, Command)
    assert ast.name == "W"


def test_paff_with_repeat():
    ast = parse_program('row x = hold W 1s\npaff("x"*10)')
    assert isinstance(ast, Repeat)
    assert ast.count == 10
    assert ast.gap == 0.01


def test_paff_nested_repeat_is_100():
    ast = parse_program('row x = tap A 1\npaff(("x"*10)*10)')
    assert isinstance(ast, Repeat)
    assert ast.count == 10
    assert isinstance(ast.node, Repeat)
    assert ast.node.count == 10


def test_paff_inline_command():
    ast = parse_program("paff(hold A 20s)")
    assert isinstance(ast, Command)
    assert ast.name == "A" and ast.amount == 20.0


def test_paff_unknown_row_is_an_error():
    with pytest.raises(ParseError):
        parse_program('paff("nope")')


def test_row_containing_paff_is_an_error():
    with pytest.raises(ParseError):
        parse_program('row a = hold W 1s\nrow b = paff("a")')


def test_row_case_insensitive_lookup():
    ast = parse_program('row MyAction = hold W 1s\npaff("MYACTION")')
    assert isinstance(ast, Command)


def test_empty_row_body_is_noop():
    ast = parse_program('row x =\npaff("x")')
    assert isinstance(ast, NoOp)


# ---------------------------------------------------------------------------
# text
# ---------------------------------------------------------------------------

def test_text_presses_each_character_once():
    ast = parse_program("text(A, B, C)")
    assert isinstance(ast, Text)
    assert ast.chars == ["A", "B", "C"]


def test_text_accepts_named_keys_like_space():
    ast = parse_program("text(H, e, l, l, o, SPACE, W)")
    assert isinstance(ast, Text)
    assert ast.chars == ["H", "E", "L", "L", "O", "SPACE", "W"]


def test_text_accepts_symbol_keys():
    ast = parse_program("text(/, /, /)")
    assert ast.chars == ["/", "/", "/"]


# ---------------------------------------------------------------------------
# comments and blank lines
# ---------------------------------------------------------------------------

def test_comment_is_ignored():
    ast = parse_program("hold W 1s # this is a comment")
    assert isinstance(ast, Command)


def test_comment_only_line_is_skipped():
    ast = parse_program("# just a comment\nhold W 1s")
    assert isinstance(ast, Command)


def test_blank_lines_produce_no_extra_nodes():
    ast = parse_program("hold W 1s\n\n\nhold S 1s")
    assert isinstance(ast, Seq)
    assert len(ast.items) == 2


# ---------------------------------------------------------------------------
# ram blocks
# ---------------------------------------------------------------------------

def test_ram_blocks_parsed_in_order():
    ast = parse_program("ram1 { hold W 1s }\nram2 { hold S 1s }\nram3 { tap SPACE 5 }")
    assert isinstance(ast, RamProgram)
    assert len(ast.blocks) == 3
    assert ast.blocks[0].name == "W"
    assert ast.blocks[1].name == "S"


def test_ram_blocks_must_be_contiguous():
    with pytest.raises(ParseError):
        parse_program("ram1 { hold W 1s }\nram3 { hold S 1s }")


def test_ram_blocks_can_use_row_and_paff():
    ast = parse_program('row x = hold W 1s\nram1 { paff("x") }\nram2 { paff("x"*3) }')
    assert isinstance(ast, RamProgram)
    assert len(ast.blocks) == 2


def test_ram_blocks_case_insensitive_keyword():
    ast = parse_program("RAM1 { hold W 1s }\nRAM2 { hold S 1s }")
    assert isinstance(ast, RamProgram)
    assert len(ast.blocks) == 2


# ---------------------------------------------------------------------------
# Invisible-character hardening (smart quotes, NBSP)
# ---------------------------------------------------------------------------

def test_smart_quotes_are_normalized():
    ast = parse_program('tap lmb 1 at \u201c749,816\u201d')
    assert ast.coords == (749.0, 816.0)


def test_nbsp_is_treated_as_whitespace():
    ast = parse_program("together\u00a0{ hold d 2s ; tap rmb auto 2s }")
    assert isinstance(ast, Par)


# ---------------------------------------------------------------------------
# Friendly errors
# ---------------------------------------------------------------------------

def test_missing_amount_is_a_friendly_error():
    with pytest.raises(ParseError) as exc_info:
        parse_program("hold W")
    assert exc_info.value.suggestion


def test_unclosed_together_block_is_an_error():
    with pytest.raises(ParseError):
        parse_program("together { hold W 1s")


def test_empty_script_is_an_error():
    with pytest.raises(ParseError):
        parse_program("")
    with pytest.raises(ParseError):
        parse_program("   \n\n  ")


def test_error_reports_correct_line():
    script = "hold W 1s\nhold D\nhold S 1s\n"  # missing amount on line 2
    with pytest.raises(ParseError) as exc_info:
        parse_program(script)
    assert exc_info.value.line == 2
