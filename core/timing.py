"""
Timing constants shared by the executor, the time estimator and the
dry-run engine.
"""

# Automatic pause: between repeated taps/paff-repeats (per the language
# spec), and between any two sequential commands (to prevent dropped or
# merged key/mouse events when they land back-to-back).
TAP_GAP = 0.01

# Mouse move speed, set manually in Settings as a plain number 0-30.
# 0 = very slow, MOUSE_SPEED_MAX_LEVEL = instant teleport (language
# default, matches the spec exactly — this is why the *default* setting
# value is MOUSE_SPEED_MAX_LEVEL, not 0). Each unit below the max adds a
# small glide duration, so lower = slower.
MOUSE_SPEED_SECONDS_PER_LEVEL = 0.02  # level 0 -> 0.6s full glide
MOUSE_SPEED_MAX_LEVEL = 30


def mouse_speed_level_to_seconds(level: int) -> float:
    level = max(0, min(int(level), MOUSE_SPEED_MAX_LEVEL))
    # The top level used to mean a literal 0s glide (instant SetCursorPos
    # teleport) — that turned out to be fast enough to drop/misfire clicks
    # in some scripts. The max level now glides at the same speed the
    # level just below it used to (MOUSE_SPEED_MAX_LEVEL - 1's old value),
    # and that former level is nudged very slightly faster than the new
    # max so the top of the slider doesn't collapse into one flat step.
    effective = min(level, MOUSE_SPEED_MAX_LEVEL - 1)
    seconds = (MOUSE_SPEED_MAX_LEVEL - effective) * MOUSE_SPEED_SECONDS_PER_LEVEL
    if level == MOUSE_SPEED_MAX_LEVEL - 1:
        seconds *= 0.95
    return seconds


# Click-speed units offered in Settings for the unified LMB/RMB/keyboard
# auto-tap gap (the pause between each press/release when using
# `tap X auto Ns` or a plain repeated `tap X N` — X being any button or
# key, per the "Скорость действий" merged setting).
CLICK_UNIT_TO_SECONDS = {"ms": 0.001, "s": 1.0, "h": 3600.0}
CLICK_UNIT_LABELS = {"ms": "мс", "s": "сек", "h": "ч"}
DEFAULT_CLICK_GAP_SECONDS = TAP_GAP


def click_gap_to_seconds(value: float, unit: str) -> float:
    factor = CLICK_UNIT_TO_SECONDS.get(unit, CLICK_UNIT_TO_SECONDS["ms"])
    return max(float(value), 0.0) * factor


# "Скорость выполнения" (execution speed) — a 30-level per-script slider
# that replaces the need to sprinkle `wait` between every action: the
# executor now inserts this delay automatically after each action
# (tap/hold/move/text/key press) in a sequence. Level EXEC_SPEED_MAX_LEVEL
# (the default for every script that hasn't set its own level yet) maps
# to exactly TAP_GAP — the same fixed gap the executor always used before
# this setting existed — so old scripts run at identical speed until the
# user deliberately moves the slider. Lower levels linearly increase the
# gap up to EXEC_SPEED_GAP_MAX seconds at level 1 (slowest).
EXEC_SPEED_MIN_LEVEL = 1
EXEC_SPEED_MAX_LEVEL = 30
EXEC_SPEED_DEFAULT_LEVEL = EXEC_SPEED_MAX_LEVEL
EXEC_SPEED_GAP_MIN_SECONDS = TAP_GAP
EXEC_SPEED_GAP_MAX_SECONDS = 1.0


def exec_speed_level_to_seconds(level: int) -> float:
    level = max(EXEC_SPEED_MIN_LEVEL, min(int(level), EXEC_SPEED_MAX_LEVEL))
    # Same top-of-scale fix as mouse_speed_level_to_seconds above: the max
    # level used to map to EXEC_SPEED_GAP_MIN_SECONDS (TAP_GAP, 10ms) flat,
    # which was tight enough to cause dropped/merged actions in some
    # scripts. The max level now uses the gap the level just below it used
    # to have, and that level is nudged very slightly faster than the new
    # max so the slider's top end isn't two identical steps.
    effective = min(level, EXEC_SPEED_MAX_LEVEL - 1)
    span = EXEC_SPEED_MAX_LEVEL - EXEC_SPEED_MIN_LEVEL
    frac = (EXEC_SPEED_MAX_LEVEL - effective) / span if span else 0.0
    seconds = EXEC_SPEED_GAP_MIN_SECONDS + frac * (EXEC_SPEED_GAP_MAX_SECONDS - EXEC_SPEED_GAP_MIN_SECONDS)
    if level == EXEC_SPEED_MAX_LEVEL - 1:
        seconds *= 0.95
    return seconds
