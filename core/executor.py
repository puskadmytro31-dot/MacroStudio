"""
Executes a parsed MacroStudio v3 AST using pynput.

Node handling:
    Command(mode='hold') -> press, sleep(amount), release
    Command(mode='tap')  -> press+release `amount` times, ~0.01s apart
                             (or, if auto_seconds is set, as fast as
                             possible for that many seconds instead)
    Wait                 -> plain sleep
    Move                 -> cursor move (instant, or smoothly glided if
                             move_duration > 0)
    Text                 -> press+release each character once, in order
    NoOp                 -> does nothing (used for empty `row` bodies)
    Seq                  -> run children one after another, with an
                             automatic gap between them (configurable per
                             script as "Скорость выполнения" — this is
                             what lets scripts skip explicit `wait` calls
                             between steps; scripts that DO use `wait`
                             keep working unchanged, since this gap is
                             additional, not a replacement for it)
    Par (together)        -> run children in parallel threads, with a
                              `tap` centered inside the longest `hold`
    Repeat                -> run the wrapped node N times, with an
                              optional pause between iterations (not
                              after the last one) — used by paff("x"*10)

Corner failsafe:
    Used in place of an actual input blocker (see core/input_blocker.py's
    module docstring for why a real blocker was removed): if the cursor is
    ever seen sitting in any of the four screen corners while a script is
    running, the script aborts immediately, same as pressing the stop
    hotkey. Checked everywhere _check_stop() already is, so it's free
    coverage for every wait/hold/tap/move without extra polling. No hooks,
    no elevation — just reads the current cursor position, which always
    works.
"""

import sys
import threading
import time

from pynput.keyboard import Controller as KeyboardController, Key, KeyCode
from pynput.mouse import Controller as MouseController, Button

from .parser import Command, Wait, Move, Text, NoOp, Seq, Par, Repeat, RamProgram
from .estimator import estimate_seconds
from .timing import TAP_GAP, DEFAULT_CLICK_GAP_SECONDS
from .i18n import tr

_keyboard = KeyboardController()
_mouse = MouseController()

IS_WINDOWS = sys.platform.startswith("win")
_FAILSAFE_MARGIN = 8  # px from a corner that counts as "in" it

if IS_WINDOWS:
    import ctypes

    _SM_CXSCREEN = 0
    _SM_CYSCREEN = 1

    def _screen_corners():
        """The four corners of the primary monitor, in screen
        coordinates. Only the primary monitor — multi-monitor corners
        aren't covered."""
        w = ctypes.windll.user32.GetSystemMetrics(_SM_CXSCREEN)
        h = ctypes.windll.user32.GetSystemMetrics(_SM_CYSCREEN)
        return [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
else:
    def _screen_corners():
        return []

_SPECIAL_KEYS = {
    "SHIFT": Key.shift, "LSHIFT": Key.shift_l, "RSHIFT": Key.shift_r,
    "CTRL": Key.ctrl, "LCTRL": Key.ctrl_l, "RCTRL": Key.ctrl_r,
    "ALT": Key.alt, "LALT": Key.alt_l, "RALT": Key.alt_r,
    "WIN": Key.cmd, "TAB": Key.tab, "ESC": Key.esc, "ESCAPE": Key.esc,
    "ENTER": Key.enter, "RETURN": Key.enter, "SPACE": Key.space,
    "BACKSPACE": Key.backspace, "DELETE": Key.delete, "DEL": Key.delete,
    "INSERT": Key.insert, "HOME": Key.home, "END": Key.end,
    "PAGEUP": Key.page_up, "PAGEDOWN": Key.page_down,
    "UP": Key.up, "DOWN": Key.down, "LEFT": Key.left, "RIGHT": Key.right,
    "CAPSLOCK": Key.caps_lock, "NUMLOCK": Key.num_lock, "SCROLLLOCK": Key.scroll_lock,
    "PRINTSCREEN": Key.print_screen, "PAUSE": Key.pause, "MENU": Key.menu,
    "MEDIAPLAY": Key.media_play_pause, "MEDIANEXT": Key.media_next,
    "MEDIAPREV": Key.media_previous, "MEDIASTOP": Key.media_volume_mute,
    "VOLUMEUP": Key.media_volume_up, "VOLUMEDOWN": Key.media_volume_down,
    "VOLUMEMUTE": Key.media_volume_mute,
}
for i in range(1, 25):
    _SPECIAL_KEYS[f"F{i}"] = getattr(Key, f"f{i}", None)
_SPECIAL_KEYS = {k: v for k, v in _SPECIAL_KEYS.items() if v is not None}

_MOUSE_BUTTONS = {"LMB": Button.left, "RMB": Button.right, "MMB": Button.middle}
_NUMPAD = {f"NUM{i}": str(i) for i in range(10)}


class ExecutionError(Exception):
    pass


def resolve_key(name: str):
    """Return ('keyboard', key_obj) or ('mouse', button_obj) for a command
    name. `name` is already upper-cased by the lexer, so this is naturally
    case-insensitive."""
    name = name.upper()
    if name in _MOUSE_BUTTONS:
        return "mouse", _MOUSE_BUTTONS[name]
    if name in _SPECIAL_KEYS:
        return "keyboard", _SPECIAL_KEYS[name]
    if name in _NUMPAD:
        return "keyboard", _NUMPAD[name]
    if len(name) == 1 and name.isalpha():
        # By virtual-key code, not character: pynput's char-based press
        # (KeyCode.from_char) resolves through VkKeyScan against the
        # *currently active keyboard layout*, so under a Cyrillic layout
        # 'e' has no Latin mapping and silently falls back to a
        # KEYEVENTF_UNICODE synthetic event instead of a real key press.
        # Games (Minecraft/LWJGL included) read raw VK-coded key events
        # and ignore Unicode-text injection entirely, so the tap/hold
        # simply does nothing. Windows VK codes for A-Z equal the
        # uppercase ASCII value, so this is layout-independent and always
        # presses the physical key in that position, exactly like a real
        # keypress would.
        return "keyboard", KeyCode.from_vk(ord(name.upper()))
    if len(name) == 1:
        return "keyboard", name.lower()
    if name.isdigit():
        return "keyboard", name
    raise ExecutionError(f"Неизвестная клавиша или кнопка: '{name}'")


def compute_together_delays(items):
    """Return a list of per-item start delays (seconds), one per item in
    `items`, implementing the together/`{}` scheduling rules:

      - Every item starts at t=0 (fully simultaneous) — EXCEPT a bare
        `tap` action, which is centered inside the longest non-tap
        ("hold-like") action in the same block, per the language spec
        ("tap выполняется в середине hold").
      - wait/move/hold/text/nested groups all start immediately (delay
        0) — there is nothing special about them individually; they are
        simply left running on their own thread from the start.
      - If there is no hold-like action in the block (or the tap is
        longer than the longest one), the tap simply starts at t=0 too
        — centering only ever *delays*, it never truncates anything.

    This is a pure function (no threads, no time.sleep) so the
    scheduling logic itself can be unit-tested without pynput.
    """
    anchor = 0.0
    for item in items:
        if isinstance(item, Command) and item.mode == "tap":
            continue
        anchor = max(anchor, estimate_seconds(item))

    delays = []
    for item in items:
        if isinstance(item, Command) and item.mode == "tap":
            span = estimate_seconds(item)
            delays.append(max((anchor - span) / 2.0, 0.0))
        else:
            delays.append(0.0)
    return delays


class Executor:
    """Runs a parsed script tree, respecting a stop event for cancellation."""

    def __init__(self, on_log=None, on_finished=None, on_error=None, move_duration=0.0):
        self.on_log = on_log or (lambda msg, level="info": None)
        self.on_finished = on_finished or (lambda: None)
        self.on_error = on_error or (lambda msg: None)
        self._stop_event = threading.Event()
        self._thread = None
        # 0.0 = instant teleport (language default). Any positive value
        # makes the cursor glide there over that many seconds instead —
        # configurable in Settings, applies to every coordinate move.
        self.move_duration = move_duration
        # Unified pause between repeated presses of ANY key/button (LMB,
        # RMB, or keyboard) — configurable per script as "Скорость
        # действий". None = use the default 10ms gap.
        self.click_gap = None
        # "Скорость выполнения" — automatic delay inserted after every
        # action in a sequence, replacing the need for explicit `wait`
        # calls between steps. Defaults to TAP_GAP, matching the fixed
        # gap every script used before this setting existed.
        self.action_gap = TAP_GAP
        # Corner failsafe — see module docstring. On by default.
        self.failsafe_enabled = True
        self._failsafe_triggered = False
        # Drives which language on_log/on_error messages are emitted in —
        # set from Settings via set_lang(), same live-preview flow as the
        # rest of the UI (see MainWindow._preview_language).
        self.lang = "ru"

    def set_click_gap(self, seconds=None):
        self.click_gap = None if seconds is None else max(seconds, 0.0)

    def set_action_gap(self, seconds):
        self.action_gap = max(seconds, 0.0)

    def set_failsafe_enabled(self, enabled):
        self.failsafe_enabled = bool(enabled)

    def set_lang(self, lang):
        self.lang = lang

    def _click_gap_for(self, name):
        if self.click_gap is not None:
            return self.click_gap
        return DEFAULT_CLICK_GAP_SECONDS

    # -- public API ----------------------------------------------------
    def run(self, ast):
        if self._thread and self._thread.is_alive():
            self.on_log(tr("log_already_running", self.lang), "warn")
            return
        self._stop_event.clear()
        self._failsafe_triggered = False
        self._thread = threading.Thread(target=self._run_safe, args=(ast,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        self.on_log(tr("log_stopping", self.lang), "warn")

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def set_move_duration(self, seconds: float):
        self.move_duration = max(seconds, 0.0)

    # -- internal --------------------------------------------------------
    def _run_safe(self, ast):
        try:
            self.on_log(tr("log_script_start", self.lang), "info")
            self._release_stuck_modifiers()
            self._exec(ast)
            if self._failsafe_triggered:
                self.on_log(tr("log_failsafe_stop", self.lang), "warn")
            elif self._stop_event.is_set():
                self.on_log(tr("log_user_stop", self.lang), "warn")
            else:
                self.on_log(tr("log_script_finished", self.lang), "success")
        except ExecutionError as e:
            self.on_error(str(e))
            self.on_log(tr("log_exec_error", self.lang).format(msg=e), "error")
        except Exception as e:  # noqa: BLE001
            self.on_error(str(e))
            self.on_log(tr("log_unexpected_error", self.lang).format(msg=e), "error")
        finally:
            self.on_finished()

    def _release_stuck_modifiers(self):
        """A script launched via a modifier hotkey (e.g. "ALT+X" bound in
        доп. настройках) starts running while the user's finger is still
        physically holding that modifier down — HotkeyManager forwards
        the modifier keydown untouched (see core/hotkeys.py), it only
        suppresses the base key. If the script's first keystroke is Esc,
        the OS then sees a still-down real ALT combined with an injected
        Esc as ALT+ESC, a Windows shortcut that sends the foreground
        window to the back of the Z-order — which knocks an exclusive
        fullscreen game like Minecraft out of focus, looking exactly like
        it minimized. Sending a synthetic release for every modifier
        before the script's own input starts clears that stuck state; the
        user's real key is still down and generates its own (now
        redundant, harmless) key-up once they let go."""
        if not IS_WINDOWS:
            return
        for key in (Key.alt_l, Key.alt_r, Key.ctrl_l, Key.ctrl_r,
                    Key.shift_l, Key.shift_r, Key.cmd_l, Key.cmd_r):
            try:
                _keyboard.release(key)
            except Exception:
                pass

    def _check_stop(self):
        if self._stop_event.is_set():
            return True
        if self.failsafe_enabled and self._cursor_in_corner():
            self._failsafe_triggered = True
            self._stop_event.set()
            return True
        return False

    def _cursor_in_corner(self):
        try:
            x, y = _mouse.position
        except Exception:
            return False
        return any(
            abs(x - cx) <= _FAILSAFE_MARGIN and abs(y - cy) <= _FAILSAFE_MARGIN
            for cx, cy in _screen_corners()
        )

    def _exec(self, node):
        if self._check_stop():
            return
        if isinstance(node, Seq):
            for i, child in enumerate(node.items):
                if self._check_stop():
                    return
                self._exec(child)
                # An automatic delay between any two sequential actions
                # (not inside `together`, which is deliberately
                # simultaneous) — this is what lets scripts skip explicit
                # `wait` calls entirely: "Скорость выполнения" controls
                # its length, per script. Defaults to the same fixed gap
                # every script always had, so old scripts (with or
                # without their own `wait`s) keep running exactly as
                # before unless the slider is moved.
                if i < len(node.items) - 1:
                    self._sleep(self.action_gap)
        elif isinstance(node, Par):
            delays = compute_together_delays(node.items)
            threads = [
                threading.Thread(target=self._exec_delayed, args=(child, delay), daemon=True)
                for child, delay in zip(node.items, delays)
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        elif isinstance(node, Repeat):
            for i in range(node.count):
                if self._check_stop():
                    return
                self._exec(node.node)
                if node.gap > 0 and i < node.count - 1:
                    self._sleep(node.gap)
        elif isinstance(node, Wait):
            self._sleep(node.duration)
        elif isinstance(node, Move):
            self._move_to(node.coords)
        elif isinstance(node, Text):
            self._exec_text(node)
        elif isinstance(node, NoOp):
            pass
        elif isinstance(node, Command):
            self._exec_command(node)
        else:
            raise ExecutionError(f"Неизвестный узел дерева: {node!r}")

    def _exec_delayed(self, node, delay):
        """Used by a `together` block's threads: wait `delay` seconds
        (e.g. to center a `tap` inside a longer `hold`), then run the
        node normally — honoring Stop at every step."""
        if delay > 0:
            self._sleep(delay)
        if self._check_stop():
            return
        self._exec(node)

    def _sleep(self, duration):
        end = time.time() + max(duration, 0)
        while time.time() < end:
            if self._check_stop():
                return
            time.sleep(min(0.01, max(end - time.time(), 0)))

    def _move_to(self, coords):
        """Move the cursor to `coords`. Instant by default (move_duration
        == 0, matching the language spec exactly). If a positive
        move_duration is configured in Settings, glides there smoothly
        over that many seconds instead, in small steps."""
        x, y = int(coords[0]), int(coords[1])
        if self.move_duration <= 0:
            _mouse.position = (x, y)
            return
        start_x, start_y = _mouse.position
        steps = max(int(self.move_duration / 0.01), 2)
        for i in range(1, steps + 1):
            if self._check_stop():
                return
            t = i / steps
            nx = start_x + (x - start_x) * t
            ny = start_y + (y - start_y) * t
            _mouse.position = (int(nx), int(ny))
            time.sleep(self.move_duration / steps)

    def _exec_command(self, cmd: Command):
        kind, target = resolve_key(cmd.name)
        if cmd.coords is not None:
            self._move_to(cmd.coords)

        if cmd.mode == "hold":
            self._press(kind, target)
            self._sleep(cmd.amount)
            self._release(kind, target)
        elif cmd.auto_seconds is not None:
            gap = self._click_gap_for(cmd.name.upper())
            end = time.time() + cmd.auto_seconds
            while time.time() < end:
                if self._check_stop():
                    return
                self._press(kind, target)
                self._release(kind, target)
                self._sleep(gap)
        else:  # tap
            count = int(cmd.amount)
            gap = self._click_gap_for(cmd.name.upper())
            for i in range(count):
                if self._check_stop():
                    return
                self._press(kind, target)
                self._release(kind, target)
                if i < count - 1:
                    self._sleep(gap)

    def _exec_text(self, node: Text):
        for ch in node.chars:
            if self._check_stop():
                return
            kind, target = resolve_key(ch)
            self._press(kind, target)
            self._release(kind, target)

    @staticmethod
    def _press(kind, target):
        if kind == "keyboard":
            _keyboard.press(target)
        else:
            _mouse.press(target)

    @staticmethod
    def _release(kind, target):
        if kind == "keyboard":
            _keyboard.release(target)
        else:
            _mouse.release(target)


class RamExecutor:
    """Manages sequential execution of ram1 { }, ram2 { }, ... blocks.
    Each call to run_next() runs the next block in the list and advances
    the counter. stop() cancels the current block and resets the counter
    so the next call starts from ram1 again."""

    def __init__(self, on_log=None, on_finished=None, on_error=None, on_ram_index=None):
        self._blocks = []
        self._current_idx = 0
        self._inner = Executor(on_log=on_log, on_finished=self._on_inner_finished,
                               on_error=on_error)
        self._on_finished_cb = on_finished or (lambda: None)
        self._on_ram_index = on_ram_index or (lambda i, total: None)

    def load(self, ram_program: RamProgram):
        self._blocks = ram_program.blocks
        self._current_idx = 0

    def run_next(self):
        if not self._blocks:
            return
        if self._inner.is_running():
            return
        idx = self._current_idx
        block = self._blocks[idx]
        self._on_ram_index(idx + 1, len(self._blocks))
        self._current_idx = (idx + 1) % len(self._blocks)
        self._inner.run(block)

    def stop(self):
        self._inner.stop()
        self._current_idx = 0

    def is_running(self):
        return self._inner.is_running()

    def set_move_duration(self, seconds: float):
        self._inner.set_move_duration(seconds)

    def set_lang(self, lang):
        self._inner.set_lang(lang)

    def set_click_gap(self, seconds=None):
        self._inner.set_click_gap(seconds)

    def set_action_gap(self, seconds):
        self._inner.set_action_gap(seconds)

    def set_failsafe_enabled(self, enabled):
        self._inner.set_failsafe_enabled(enabled)

    def _on_inner_finished(self):
        self._on_finished_cb()
