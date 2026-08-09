"""
Global hotkey manager.

Works even when the application window is minimized, because it installs
low-level OS hooks (WH_KEYBOARD_LL, and WH_MOUSE_LL for mouse-button
combos) directly via ctypes — the same mechanism core/input_blocker.py
already uses, and for the same reason: a plain pynput Listener only
*observes* events, it can't stop them from also reaching whatever window
has focus. That meant pressing a bound combo like "ALT+J" both fired the
hotkey AND typed "j" into Notepad (or whatever else was focused) — the
physical keypress was never actually consumed. Owning the hooks ourselves
lets the handler return 1 for the exact event that completes a registered
combo (swallowing it) while forwarding everything else — including the
modifier keys themselves — down the chain untouched, via CallNextHookEx.

Mouse buttons (MOUSE1-MOUSE5, matching the game-keybind convention of
1=left, 2=right, 3=middle, 4/5=the two side buttons) are matched through
the exact same _Combo/vk machinery as keyboard keys — a mouse button
event just resolves to one of the real Windows VK_*BUTTON virtual-key
codes instead of a keyboard vk — so a combo like "CTRL+MOUSE4" works
identically to "CTRL+F6" from the matching code's point of view.

Layout independence:
    Matching is done on the raw Windows virtual-key code from the hook
    event, never on the character a key produces — vk 0x42 is "the key
    where B sits on a US keyboard" no matter what input language is
    active, whereas the *character* that key types depends on the
    current layout (see _KEY_TO_VK in input_blocker.py, reused here).
    Char-based matching (pynput's own GlobalHotKeys) is what silently
    broke plain-letter hotkeys under a Cyrillic layout before this.

Hotkey overlap ("S" vs "Alt+S"):
    A combo only fires when its exact modifier set matches what's
    currently held (via GetAsyncKeyState), so "S" (mods=set()) and
    "Alt+S" (mods={"ALT"}) can never both match the same keypress.
"""

import ctypes
import os
import threading
import traceback
from ctypes import wintypes

from .settings import LOGS_DIR

_CRASH_LOG_PATH = None


def _log_hook_exception():
    """Best-effort record of an exception the hook callback swallowed —
    written straight to a plain file rather than through core.logger's
    Logger (which needs an app-provided instance this module has no
    reference to), since the point is to never let this call itself
    raise and undo the very crash protection it exists for."""
    global _CRASH_LOG_PATH
    try:
        if _CRASH_LOG_PATH is None:
            os.makedirs(LOGS_DIR, exist_ok=True)
            _CRASH_LOG_PATH = os.path.join(LOGS_DIR, "hook_errors.log")
        with open(_CRASH_LOG_PATH, "a", encoding="utf-8") as f:
            f.write("--- hotkey hook exception ---\n")
            traceback.print_exc(file=f)
    except Exception:
        pass

from .input_blocker import (
    IS_WINDOWS, _KEY_TO_VK, _MOD_VK,
)

if IS_WINDOWS:
    from .input_blocker import (
        _user32, _kernel32,
        HOOKPROC_KB, HOOKPROC_MS,
        WH_KEYBOARD_LL, WH_MOUSE_LL,
        WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP,
        WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP,
        WM_MBUTTONDOWN, WM_MBUTTONUP, WM_XBUTTONDOWN, WM_XBUTTONUP,
        XBUTTON1, XBUTTON2,
        LLKHF_INJECTED, LLMHF_INJECTED,
    )

    # vk for a WM_*BUTTONDOWN/UP event: the button messages carry no vk
    # code of their own (unlike keyboard messages), so this maps each one
    # to the real VK_*BUTTON constant instead — resolved lazily since it
    # needs _KEY_TO_VK's own mouse entries (input_blocker.py, "<mouseN>").
    _MOUSE_MSG_TO_VK = {
        WM_LBUTTONDOWN: _KEY_TO_VK["<mouse1>"], WM_LBUTTONUP: _KEY_TO_VK["<mouse1>"],
        WM_RBUTTONDOWN: _KEY_TO_VK["<mouse2>"], WM_RBUTTONUP: _KEY_TO_VK["<mouse2>"],
        WM_MBUTTONDOWN: _KEY_TO_VK["<mouse3>"], WM_MBUTTONUP: _KEY_TO_VK["<mouse3>"],
    }
    _XBUTTON_TO_VK = {
        XBUTTON1: _KEY_TO_VK["<mouse4>"], XBUTTON2: _KEY_TO_VK["<mouse5>"],
    }

_MODIFIERS = {
    "CTRL": "<ctrl>", "CONTROL": "<ctrl>",
    "ALT": "<alt>",
    "SHIFT": "<shift>",
    "WIN": "<cmd>", "SUPER": "<cmd>",
}

_MODIFIER_CANONICAL = ("CTRL", "ALT", "SHIFT", "WIN")


def normalize_hotkey(hotkey_str: str) -> str:
    """Turn 'CTRL+F6' into pynput's GlobalHotKeys format '<ctrl>+<f6>'.

    Only plain English key names are recognized (SHIFT, CTRL, ALT, TAB,
    F6, A-Z, 0-9, ...). The check is case-insensitive — 'shift', 'Shift'
    and 'SHIFT' are all equivalent. Cyrillic or any other non-Latin names
    are rejected outright, so they can never be (mis)recognized."""
    parts = [p.strip().upper() for p in hotkey_str.replace(" ", "").split("+") if p.strip()]
    if not parts:
        raise ValueError("Empty hotkey")
    normalized = []
    for p in parts:
        if not all(("A" <= ch <= "Z") or ch.isdigit() for ch in p):
            raise ValueError(f"Hotkey must consist of English letters/digits: '{p}'")
        if p in _MODIFIERS:
            normalized.append(_MODIFIERS[p])
        elif len(p) == 1:
            normalized.append(p.lower())
        else:
            normalized.append(f"<{p.lower()}>")
    return "+".join(normalized)


def _extract_base_key(normalized: str) -> str:
    """Return the non-modifier portion of a normalized hotkey.
    e.g. '<ctrl>+s' -> 's', '<f6>' -> '<f6>', 'a' -> 'a'."""
    parts = normalized.split("+")
    for p in parts:
        if p not in ("<ctrl>", "<alt>", "<shift>", "<cmd>"):
            return p
    return ""


def _parse_modifiers(normalized: str) -> set:
    """Return the set of modifier tags in a normalized hotkey."""
    mods = set()
    parts = normalized.split("+")
    for p in parts:
        if p == "<ctrl>":
            mods.add("CTRL")
        elif p == "<alt>":
            mods.add("ALT")
        elif p == "<shift>":
            mods.add("SHIFT")
        elif p == "<cmd>":
            mods.add("WIN")
    return mods


class _Combo:
    __slots__ = ("modifiers", "vk", "callback", "gated")

    def __init__(self, modifiers, vk, callback, gated=False):
        self.modifiers = modifiers
        self.vk = vk
        self.callback = callback
        # True for per-script binds: HotkeyManager.set_script_binds_enabled(False)
        # makes these fall all the way through (unsuppressed, not fired)
        # instead of the physical key/click being eaten for nothing. The
        # core hotkeys (run/stop/capture/toggle-binds) are never gated —
        # they need to keep working regardless of this flag.
        self.gated = gated


class HotkeyManager:
    """Maintains a global hotkey -> callback mapping that can be rebound
    at runtime. Matches raw vk-coded key events from its own low-level
    keyboard hook, so it can both stay layout-independent and suppress
    only the exact keypress that completes a registered combo."""

    def __init__(self):
        self._combos = []
        self._active = set()  # indices into self._combos currently "down"
        self._thread = None
        self._thread_id = 0
        self._kb_hook = None
        self._ms_hook = None
        self.__kb_proc = None
        self.__ms_proc = None
        # Independent of self._combos (survives set_hotkeys() rebuilds,
        # e.g. from a Settings save) — see _Combo.gated.
        self._script_binds_enabled = True

    def set_hotkeys(self, bindings: dict, gated_keys=None):
        """bindings: { 'CTRL+F6': callable, ... }. gated_keys: the subset
        of bindings' raw keys (e.g. per-script binds) that should respect
        set_script_binds_enabled() rather than always being active."""
        self.stop()
        gated_keys = gated_keys or ()
        combos = []
        for raw, cb in bindings.items():
            try:
                n = normalize_hotkey(raw)
            except ValueError:
                continue
            mods = _parse_modifiers(n)
            base_token = _extract_base_key(n)
            vk = _KEY_TO_VK.get(base_token)
            if vk is not None:
                combos.append(_Combo(mods, vk, cb, gated=raw in gated_keys))
        self._combos = combos

        if not IS_WINDOWS or not self._combos:
            return
        self._active = set()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set_script_binds_enabled(self, enabled: bool):
        """Flips whether *gated* combos (per-script binds) actually
        suppress/fire their matching key or mouse-button event. A plain
        flag flip — no hook rebuild — so it's instant and can't race
        with the hook thread, same reasoning as the toggle hotkey
        elsewhere using a flag instead of a full set_hotkeys() call."""
        self._script_binds_enabled = bool(enabled)

    def stop(self):
        if self._thread is not None:
            try:
                # WM_QUIT (0x0012), not 0 (WM_NULL) — GetMessageW only
                # returns 0 (ending the loop in _run) for an actual
                # WM_QUIT. Posting message 0 delivered WM_NULL instead,
                # which GetMessageW happily returns and dispatches like
                # any other message, so the loop never noticed a stop was
                # requested — every call sat out the full 1s join timeout
                # waiting for a thread that was never actually going to
                # exit, which is exactly the ~1s stall on every hotkey
                # re-registration (e.g. every per-script settings change).
                _WM_QUIT = 0x0012
                _user32.PostThreadMessageW(self._thread_id, _WM_QUIT, 0, 0)
            except Exception:
                pass
            if self._thread.is_alive():
                self._thread.join(timeout=1.0)
            self._thread = None
        self._combos = []
        self._active = set()

    # -- modifier check ------------------------------------------------
    @staticmethod
    def _held_modifiers():
        held = set()
        for name in _MODIFIER_CANONICAL:
            if any(_user32.GetAsyncKeyState(vk) & 0x8000 for vk in _MOD_VK.get(name, ())):
                held.add(name)
        return held

    # -- combo matching, shared by the keyboard and mouse handlers -------
    def _try_down(self, vk):
        """A physical vk (keyboard or mouse-button) just went down —
        fire the first still-inactive combo it completes, if any. Returns
        True if one fired (caller should suppress the event).

        A *gated* combo (per-script bind) whose set_script_binds_enabled()
        is currently False is skipped entirely — not suppressed, not
        fired, not added to self._active — so the physical key/click
        falls straight through to whatever it would normally do. Without
        this, binding a script to e.g. a plain right-click made every
        right-click anywhere (including this app's own dialogs) get
        eaten the instant it was bound, regardless of whether "доп.
        бинды" was ever turned on."""
        held = self._held_modifiers()
        for i, combo in enumerate(self._combos):
            if i in self._active:
                continue
            if combo.vk != vk or combo.modifiers != held:
                continue
            if combo.gated and not self._script_binds_enabled:
                continue
            self._active.add(i)
            combo.callback()
            return True
        return False

    def _try_up(self, vk):
        """The matching vk just went up — clear its combo(s) from
        self._active. Returns True if any matched (caller should
        suppress the event, same as the down side)."""
        fired = False
        for i in list(self._active):
            if self._combos[i].vk == vk:
                self._active.discard(i)
                fired = True
        return fired

    # -- hook thread -----------------------------------------------------
    def _run(self):
        self._thread_id = _kernel32.GetCurrentThreadId()
        try:
            self.__kb_proc = HOOKPROC_KB(self._kb_handler)
            self._kb_hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self.__kb_proc, None, 0)
            self.__ms_proc = HOOKPROC_MS(self._ms_handler)
            self._ms_hook = _user32.SetWindowsHookExW(WH_MOUSE_LL, self.__ms_proc, None, 0)
            if not self._kb_hook and not self._ms_hook:
                return
            msg = wintypes.MSG()
            while True:
                rc = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if rc <= 0:
                    break
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            pass
        finally:
            if self._kb_hook:
                _user32.UnhookWindowsHookEx(self._kb_hook)
                self._kb_hook = None
            if self._ms_hook:
                _user32.UnhookWindowsHookEx(self._ms_hook)
                self._ms_hook = None

    def _kb_handler(self, nCode, wParam, lParam):
        # Windows invokes this directly (it's a real WH_KEYBOARD_LL
        # callback, not something reached through our own message loop),
        # so a Python exception escaping this function unwinds straight
        # into ntdll with nothing able to catch it — the OS terminates
        # the whole process on the spot (STATUS_FATAL_USER_CALLBACK_EXCEPTION,
        # 0xc000041d), no traceback, no log line, just a silent crash the
        # instant a matching key gets pressed. Every code path below has
        # to stay exception-safe because of that, but a bound script's
        # callback can still do arbitrary things (parse a script, hit the
        # filesystem, ...), so this try/except is the actual backstop.
        try:
            return self._kb_handler_impl(nCode, wParam, lParam)
        except Exception:
            _log_hook_exception()
            try:
                return _user32.CallNextHookEx(self._kb_hook, nCode, wParam, lParam)
            except Exception:
                return 0

    def _kb_handler_impl(self, nCode, wParam, lParam):
        if nCode < 0:
            return _user32.CallNextHookEx(self._kb_hook, nCode, wParam, lParam)

        kb = lParam[0]
        # The executor's own simulated key presses (via pynput/SendInput)
        # pass through this same hook — never treat them as a hotkey
        # press, and never suppress them.
        if kb.flags & LLKHF_INJECTED:
            return _user32.CallNextHookEx(self._kb_hook, nCode, wParam, lParam)

        if wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
            if self._try_down(kb.vkCode):
                return 1  # swallow: this key must not reach the focused app
        elif wParam in (WM_KEYUP, WM_SYSKEYUP):
            if self._try_up(kb.vkCode):
                return 1  # swallow the matching key-up too

        return _user32.CallNextHookEx(self._kb_hook, nCode, wParam, lParam)

    # -- mouse hook: same matching logic as the keyboard hook above, just
    # resolving a vk from the WM_*BUTTON* message instead of reading it
    # straight off the event struct (button messages don't carry one) ---
    def _ms_handler(self, nCode, wParam, lParam):
        # Same crash-proofing reasoning as _kb_handler above.
        try:
            return self._ms_handler_impl(nCode, wParam, lParam)
        except Exception:
            _log_hook_exception()
            try:
                return _user32.CallNextHookEx(self._ms_hook, nCode, wParam, lParam)
            except Exception:
                return 0

    def _ms_handler_impl(self, nCode, wParam, lParam):
        if nCode < 0:
            return _user32.CallNextHookEx(self._ms_hook, nCode, wParam, lParam)

        ms = lParam[0]
        if ms.flags & LLMHF_INJECTED:
            # The executor's own simulated clicks (via pynput/SendInput) —
            # never treated as a hotkey press, same reasoning as the
            # keyboard side.
            return _user32.CallNextHookEx(self._ms_hook, nCode, wParam, lParam)

        vk = _MOUSE_MSG_TO_VK.get(wParam)
        if vk is None and wParam in (WM_XBUTTONDOWN, WM_XBUTTONUP):
            # High-order word of mouseData tells XBUTTON1 (MOUSE4) apart
            # from XBUTTON2 (MOUSE5) — both share the same WM_XBUTTON*
            # message.
            vk = _XBUTTON_TO_VK.get((ms.mouseData >> 16) & 0xFFFF)
        if vk is None:
            # Not a button we bind (e.g. WM_MOUSEMOVE, wheel) — pass through.
            return _user32.CallNextHookEx(self._ms_hook, nCode, wParam, lParam)

        is_down = wParam in (
            WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN, WM_XBUTTONDOWN)
        if is_down:
            if self._try_down(vk):
                return 1  # swallow: this click must not reach the focused app
        else:
            if self._try_up(vk):
                return 1  # swallow the matching button-up too

        return _user32.CallNextHookEx(self._ms_hook, nCode, wParam, lParam)
