"""
Per-script hotkey bindings, stored under the "bindings" key of
SCRIPT_DATA_PATH (shared with ScriptSettingsManager's per-script settings):

    { "AutoFarm.ms": "F6", "Builder.ms": "F7" }
"""

from .settings import _read_script_data, _write_script_data


class ScriptRegistry:
    def __init__(self):
        self._bindings = {}  # filename -> hotkey string
        self.load()

    def load(self):
        self._bindings = _read_script_data()["bindings"]
        return self._bindings

    def save(self):
        data = _read_script_data()
        data["bindings"] = self._bindings
        _write_script_data(data)

    def get(self, filename):
        val = self._bindings.get(filename)
        # Support legacy format where a binding was stored as a dict
        # { "hotkey": "X", "block_input": true } instead of a flat string.
        if isinstance(val, dict):
            return val.get("hotkey") or ""
        return val

    def set(self, filename, hotkey):
        self._bindings[filename] = hotkey
        self.save()

    def clear(self, filename):
        if filename in self._bindings:
            del self._bindings[filename]
            self.save()

    def find_conflict(self, hotkey, exclude_filename=None):
        """Return the filename that already owns `hotkey`, or None."""
        hotkey_upper = hotkey.strip().upper()
        for filename, bound in self._bindings.items():
            if filename == exclude_filename:
                continue
            # Legacy dict format
            if isinstance(bound, dict):
                bound = bound.get("hotkey", "")
            if bound.strip().upper() == hotkey_upper:
                return filename
        return None

    def all_bindings(self):
        """Return {filename: hotkey} for every script that has one."""
        result = {}
        for filename, val in self._bindings.items():
            if isinstance(val, dict):
                hk = val.get("hotkey")
                if hk:
                    result[filename] = hk
            else:
                result[filename] = val
        return result
