"""
core.hotkeys — normalization helpers, and the low-level hook's key
matching/suppression logic exercised directly (no real hook installed:
_kb_handler is called with a synthetic KBDLLHOOKSTRUCT pointer, the same
way Windows itself would invoke it).
"""

import ctypes

import pytest

from core.hotkeys import HotkeyManager, normalize_hotkey, _extract_base_key, _parse_modifiers
from core.input_blocker import KBDLLHOOKSTRUCT, WM_KEYDOWN, WM_KEYUP, LLKHF_INJECTED


def _kb_ptr(vk, injected=False):
    s = KBDLLHOOKSTRUCT()
    s.vkCode = vk
    s.scanCode = 0
    s.flags = LLKHF_INJECTED if injected else 0
    s.time = 0
    s.dwExtraInfo = 0
    return ctypes.pointer(s)


# -- normalize_hotkey / parsing helpers ----------------------------------

def test_normalize_hotkey_formats_modifier_combo():
    assert normalize_hotkey("ALT+J") == "<alt>+j"
    assert normalize_hotkey("ctrl+shift+F6") == "<ctrl>+<shift>+<f6>"


def test_normalize_hotkey_rejects_non_latin():
    with pytest.raises(ValueError):
        normalize_hotkey("АЛЬТ+Й")


def test_extract_base_key_and_modifiers():
    n = normalize_hotkey("CTRL+ALT+S")
    assert _extract_base_key(n) == "s"
    assert _parse_modifiers(n) == {"CTRL", "ALT"}


# -- HotkeyManager: registration resolves to vk codes, not characters ----

def test_set_hotkeys_resolves_letters_to_vk_codes():
    hm = HotkeyManager()
    hm.set_hotkeys({"ALT+J": lambda: None})
    assert len(hm._combos) == 1
    combo = hm._combos[0]
    assert combo.modifiers == {"ALT"}
    assert combo.vk == ord("J")  # Windows VK_J == ord('J'), layout-independent
    hm.stop()


# -- _kb_handler: matching combo fires and suppresses --------------------

def test_matching_combo_fires_and_suppresses_keydown_and_keyup():
    hm = HotkeyManager()
    fired = []
    hm._combos = [_combo_stub({"ALT"}, ord("J"), lambda: fired.append(True))]
    hm._active = set()
    hm._held_modifiers = lambda: {"ALT"}

    result = hm._kb_handler(0, WM_KEYDOWN, _kb_ptr(ord("J")))
    assert result == 1
    assert fired == [True]

    result_up = hm._kb_handler(0, WM_KEYUP, _kb_ptr(ord("J")))
    assert result_up == 1


def test_non_matching_key_passes_through_and_does_not_fire():
    hm = HotkeyManager()
    fired = []
    hm._combos = [_combo_stub({"ALT"}, ord("J"), lambda: fired.append(True))]
    hm._active = set()
    hm._held_modifiers = lambda: set()  # Alt not held

    result = hm._kb_handler(0, WM_KEYDOWN, _kb_ptr(ord("J")))
    assert result != 1
    assert fired == []


def test_injected_key_never_fires_or_is_suppressed():
    """The executor's own simulated presses (SendInput) must never be
    mistaken for the user's own key presses and fire a bound hotkey."""
    hm = HotkeyManager()
    fired = []
    hm._combos = [_combo_stub({"ALT"}, ord("J"), lambda: fired.append(True))]
    hm._active = set()
    hm._held_modifiers = lambda: {"ALT"}

    result = hm._kb_handler(0, WM_KEYDOWN, _kb_ptr(ord("J"), injected=True))
    assert result != 1
    assert fired == []


def test_plain_key_does_not_fire_when_a_modifier_combo_is_also_registered():
    """"S" and "Alt+S" registered together: pressing Alt+S must only
    match the Alt+S combo, never the plain one too."""
    hm = HotkeyManager()
    plain_fired, combo_fired = [], []
    hm._combos = [
        _combo_stub(set(), ord("S"), lambda: plain_fired.append(True)),
        _combo_stub({"ALT"}, ord("S"), lambda: combo_fired.append(True)),
    ]
    hm._active = set()
    hm._held_modifiers = lambda: {"ALT"}

    hm._kb_handler(0, WM_KEYDOWN, _kb_ptr(ord("S")))
    assert combo_fired == [True]
    assert plain_fired == []


def _combo_stub(modifiers, vk, callback):
    from core.hotkeys import _Combo
    return _Combo(modifiers, vk, callback)
