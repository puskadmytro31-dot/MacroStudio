"""
Tests for core.executor.compute_together_delays — the pure scheduling
function behind `together { }` blocks. Pure function, no threads, no
pynput dependency, so it's fully testable in isolation.

Run with: pytest tests/test_together_scheduling.py -v
"""

import sys
import types

# executor.py imports pynput at module level; stub it out so this test
# file can run in environments without pynput installed.
if "pynput" not in sys.modules:
    fake_pynput = types.ModuleType("pynput")
    fake_kb = types.ModuleType("pynput.keyboard")
    fake_mouse = types.ModuleType("pynput.mouse")

    class _FakeController:
        def __init__(self):
            self.position = (0, 0)

        def press(self, k):
            pass

        def release(self, k):
            pass

    class _FakeKey:
        pass

    class _FakeKeyCode:
        def __init__(self, vk=None):
            self.vk = vk

        @classmethod
        def from_vk(cls, vk):
            return cls(vk=vk)

    for _name in (
        ["shift", "shift_l", "shift_r", "ctrl", "ctrl_l", "ctrl_r", "alt", "alt_l",
         "alt_r", "cmd", "tab", "esc", "enter", "space", "backspace", "delete",
         "insert", "home", "end", "page_up", "page_down", "up", "down", "left",
         "right", "caps_lock", "num_lock", "scroll_lock", "print_screen", "pause",
         "menu", "media_play_pause", "media_next", "media_previous",
         "media_volume_mute", "media_volume_up", "media_volume_down"]
        + [f"f{i}" for i in range(1, 25)]
    ):
        setattr(_FakeKey, _name, _name)

    class _FakeButton:
        left = "left"
        right = "right"
        middle = "middle"

    fake_kb.Controller = _FakeController
    fake_kb.Key = _FakeKey
    fake_kb.KeyCode = _FakeKeyCode
    fake_mouse.Controller = _FakeController
    fake_mouse.Button = _FakeButton
    fake_pynput.keyboard = fake_kb
    fake_pynput.mouse = fake_mouse
    sys.modules["pynput"] = fake_pynput
    sys.modules["pynput.keyboard"] = fake_kb
    sys.modules["pynput.mouse"] = fake_mouse

import pytest

from core.parser import parse_program
from core.executor import compute_together_delays
from core.timing import TAP_GAP


def test_tap_is_centered_inside_a_longer_hold():
    ast = parse_program("together { hold W 2s; tap LMB 5 }")
    delays = compute_together_delays(ast.items)
    hold_delay, tap_delay = delays
    tap_span = 4 * TAP_GAP  # 5 presses = 4 gaps between them
    assert hold_delay == pytest.approx(0.0)
    assert tap_delay == pytest.approx((2.0 - tap_span) / 2.0)


def test_no_hold_present_tap_starts_immediately():
    ast = parse_program("together { tap A 5; tap B 3 }")
    delays = compute_together_delays(ast.items)
    assert delays == [pytest.approx(0.0), pytest.approx(0.0)]


def test_two_holds_both_start_at_zero():
    ast = parse_program("together { hold W 1s; hold D 1s }")
    delays = compute_together_delays(ast.items)
    assert delays == [pytest.approx(0.0), pytest.approx(0.0)]


def test_wait_and_move_start_immediately_alongside_hold():
    ast = parse_program('together { hold W 2s; wait 1s }')
    delays = compute_together_delays(ast.items)
    assert delays == [pytest.approx(0.0), pytest.approx(0.0)]


def test_tap_longer_than_hold_still_starts_at_zero():
    # Centering only ever delays — never truncates. If the tap's own
    # span is already longer than every hold in the block, it simply
    # starts immediately (delay 0), same as everything else.
    ast = parse_program("together { hold W 0.01s; tap A 50 }")
    delays = compute_together_delays(ast.items)
    hold_delay, tap_delay = delays
    assert tap_delay == pytest.approx(0.0)


def test_auto_tap_is_centered_like_a_regular_tap():
    ast = parse_program("together { hold W 20s; tap RMB auto 5s }")
    delays = compute_together_delays(ast.items)
    hold_delay, auto_delay = delays
    assert hold_delay == pytest.approx(0.0)
    assert auto_delay == pytest.approx((20.0 - 5.0) / 2.0)
