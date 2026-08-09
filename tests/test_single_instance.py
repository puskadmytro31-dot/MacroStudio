"""
core.single_instance — the previous-launch-gets-killed-on-next-launch
mechanism. Never terminates a real unrelated process in these tests:
_terminate/_image_path are monkeypatched, and the one "real PID" used
(os.getpid(), i.e. the test runner itself) is only ever checked, never
handed to a real TerminateProcess call.
"""

import os

import core.single_instance as single_instance
from core.single_instance import ensure_single_instance


def test_first_run_just_records_its_own_pid(tmp_path, monkeypatch):
    monkeypatch.setattr(single_instance, "_LOCK_PATH", str(tmp_path / "instance.pid"))
    monkeypatch.setattr(single_instance, "APP_DIR", str(tmp_path))
    terminated = []
    monkeypatch.setattr(single_instance, "_terminate", lambda pid: terminated.append(pid))

    ensure_single_instance()

    assert terminated == []
    with open(single_instance._LOCK_PATH) as f:
        assert int(f.read().strip()) == os.getpid()


def test_terminates_previous_pid_when_image_path_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(single_instance, "_LOCK_PATH", str(tmp_path / "instance.pid"))
    monkeypatch.setattr(single_instance, "APP_DIR", str(tmp_path))
    with open(single_instance._LOCK_PATH, "w") as f:
        f.write("4242")

    own_path = os.path.normcase(os.path.abspath(single_instance.sys.executable))
    monkeypatch.setattr(single_instance, "_image_path", lambda pid: own_path if pid == 4242 else None)
    terminated = []
    monkeypatch.setattr(single_instance, "_terminate", lambda pid: terminated.append(pid))

    ensure_single_instance()

    assert terminated == [4242]


def test_never_terminates_when_image_path_does_not_match(tmp_path, monkeypatch):
    """A reused PID belonging to some unrelated process must survive —
    this is the whole point of checking the image path at all."""
    monkeypatch.setattr(single_instance, "_LOCK_PATH", str(tmp_path / "instance.pid"))
    monkeypatch.setattr(single_instance, "APP_DIR", str(tmp_path))
    with open(single_instance._LOCK_PATH, "w") as f:
        f.write("4242")

    monkeypatch.setattr(single_instance, "_image_path", lambda pid: r"C:\Windows\explorer.exe")
    terminated = []
    monkeypatch.setattr(single_instance, "_terminate", lambda pid: terminated.append(pid))

    ensure_single_instance()

    assert terminated == []


def test_corrupt_lock_file_is_ignored_not_fatal(tmp_path, monkeypatch):
    monkeypatch.setattr(single_instance, "_LOCK_PATH", str(tmp_path / "instance.pid"))
    monkeypatch.setattr(single_instance, "APP_DIR", str(tmp_path))
    with open(single_instance._LOCK_PATH, "w") as f:
        f.write("not-a-pid")
    terminated = []
    monkeypatch.setattr(single_instance, "_terminate", lambda pid: terminated.append(pid))

    ensure_single_instance()  # must not raise

    assert terminated == []
    with open(single_instance._LOCK_PATH) as f:
        assert int(f.read().strip()) == os.getpid()
