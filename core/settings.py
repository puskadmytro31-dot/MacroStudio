import json
import os

from .timing import MOUSE_SPEED_MAX_LEVEL, EXEC_SPEED_DEFAULT_LEVEL

APP_DIR = os.path.join(os.path.expanduser("~"), ".macrostudio")
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
LOGS_DIR = os.path.join(APP_DIR, "logs")
SCRIPTS_DIR = os.path.join(APP_DIR, "scripts")
# Everything that isn't script *content* — per-script hotkey bindings and
# per-script settings — lives in this one file instead of two, keyed by
# filename: {"bindings": {...}, "settings": {...}}. Both ScriptRegistry and
# ScriptSettingsManager read/write only their own top-level key, so the two
# stay independent while sharing storage.
SCRIPT_DATA_PATH = os.path.join(SCRIPTS_DIR, "_script_data.json")
# Pre-v1.1 locations, only read once to migrate their contents into
# SCRIPT_DATA_PATH the first time the merged file doesn't exist yet.
_LEGACY_BINDINGS_PATH = os.path.join(SCRIPTS_DIR, "_bindings.json")
_LEGACY_SETTINGS_PATH = os.path.join(SCRIPTS_DIR, "_script_settings.json")


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _migrate_script_data():
    """One-time merge of the old _bindings.json / _script_settings.json
    into SCRIPT_DATA_PATH, so upgrading doesn't lose anyone's existing
    hotkeys or per-script settings. No-op once the merged file exists."""
    if os.path.exists(SCRIPT_DATA_PATH):
        return
    bindings = _load_json(_LEGACY_BINDINGS_PATH) or {}
    settings = _load_json(_LEGACY_SETTINGS_PATH) or {}
    if not bindings and not settings:
        return
    merged = {"bindings": bindings, "settings": settings}
    try:
        with open(SCRIPT_DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
    except OSError:
        return
    for legacy_path in (_LEGACY_BINDINGS_PATH, _LEGACY_SETTINGS_PATH):
        try:
            os.remove(legacy_path)
        except OSError:
            pass


def _read_script_data():
    _migrate_script_data()
    data = _load_json(SCRIPT_DATA_PATH)
    if not isinstance(data, dict):
        data = {}
    data.setdefault("bindings", {})
    data.setdefault("settings", {})
    return data


def _write_script_data(data):
    try:
        with open(SCRIPT_DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass

DEFAULT_SETTINGS = {
    "font_size": 13,
    "interface_scale": 100,
    "hotkey_run": "F6",
    "hotkey_stop": "F7",
    "hotkey_capture": "F8",
    "hotkey_toggle_binds": "",
    "language": "ru",
    "window_geometry": None,
}


class SettingsManager:
    def __init__(self):
        os.makedirs(LOGS_DIR, exist_ok=True)
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        self.data = dict(DEFAULT_SETTINGS)
        self.load()

    def load(self):
        """Load settings.json over the defaults, keeping only keys the app
        still understands.

        Settings that belonged to since-removed features (a global mouse
        speed, per-button click gaps, the old confirm hotkey...) used to be
        merged back in verbatim and then re-written on every save, so the
        file kept growing a tail of values nothing reads. Filtering against
        DEFAULT_SETTINGS drops them the first time the app starts, and
        can't lose anything real — every live setting has a default."""
        if os.path.exists(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
            except (OSError, json.JSONDecodeError):
                return self.data
            if isinstance(saved, dict):
                self.data.update(
                    {k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
        return self.data

    def save(self):
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()


class ScriptSettingsManager:
    """Per-script settings, stored under the "settings" key of
    SCRIPT_DATA_PATH (shared with ScriptRegistry's bindings). Each script
    is keyed by its filename (e.g. 'AutoFarm.ms'), with its own
    independent settings dict::

        {
            "AutoFarm.ms": {"mouse_speed_level": 5},
            "Builder.ms": {"mouse_speed_level": 8}
        }
    """

    DEFAULT_PER_SCRIPT = {
        # Corner failsafe: moving the real cursor into any screen corner
        # aborts this script instantly. On by default.
        "failsafe_enabled": True,
        # This script's own mouse/click speed — always in effect (there's
        # no separate global default to fall back to; every script just
        # has its own value, defaulting to a normal, fast pace below).
        "mouse_speed_level": MOUSE_SPEED_MAX_LEVEL,
        # Unified LMB/RMB/keyboard tap gap ("Скорость действий").
        "click_gap_value": 10,
        "click_gap_unit": "ms",
        # "Скорость выполнения" — automatic delay inserted after every
        # action (tap/hold/move/text/key press) in a sequence, so scripts
        # don't need explicit `wait` calls between steps. Defaults to the
        # fastest level, which reproduces the fixed gap every script used
        # before this setting existed, so old scripts keep their
        # original timing.
        "exec_speed_level": EXEC_SPEED_DEFAULT_LEVEL,
    }

    def __init__(self):
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        self._data = {}
        self.load()

    def load(self):
        self._data = _read_script_data()["settings"]
        return self._data

    def save(self):
        data = _read_script_data()
        data["settings"] = self._data
        _write_script_data(data)

    def get(self, filename, key, default=None):
        """Return the saved value for `key`, or a fallback when this
        script has never had it set.

        Callers may pass their own `default` (e.g. the *current* global
        Settings value, so a freshly-enabled per-script override starts
        by mirroring what the script is already doing) — that has to
        take priority over DEFAULT_PER_SCRIPT's generic value, or the
        caller's default is silently discarded whenever the key happens
        to already exist in DEFAULT_PER_SCRIPT (which is every key ever
        queried this way). Only fall back to DEFAULT_PER_SCRIPT when the
        caller didn't supply anything of its own."""
        entry = self._data.get(filename, {})
        if key in entry:
            return entry[key]
        if default is not None:
            return default
        return self.DEFAULT_PER_SCRIPT.get(key)

    def set(self, filename, key, value):
        entry = self._data.setdefault(filename, {})
        entry[key] = value
        self.save()

    def get_all(self, filename):
        """Return a copy of all settings for `filename`, merged with
        defaults so callers never have to check for missing keys."""
        result = dict(self.DEFAULT_PER_SCRIPT)
        result.update(self._data.get(filename, {}))
        return result

    def set_all(self, filename, settings_dict):
        """Replace all settings for `filename` at once (e.g. from a
        settings dialog that edited multiple fields)."""
        cleaned = {}
        for key, value in settings_dict.items():
            if key in self.DEFAULT_PER_SCRIPT:
                cleaned[key] = value
        if cleaned:
            self._data[filename] = cleaned
        else:
            self._data.pop(filename, None)
        self.save()

    def clear(self, filename):
        """Remove all per-script settings for `filename` (e.g. when the
        script itself is deleted)."""
        self._data.pop(filename, None)
        self.save()
