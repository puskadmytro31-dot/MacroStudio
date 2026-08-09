import os
import sys

import pytest

# Make sure "core" and "gui" are importable when pytest is run from the
# project root (this is the standard layout — no separate src/ folder).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session")
def qapp():
    """One offscreen QApplication for the whole run.

    Widget tests need a live QApplication, but CI (and a plain `pytest`
    on a machine with no display) has no screen to draw on — the
    offscreen platform plugin gives real widget geometry without one.
    Qt allows only a single QApplication per process, hence session
    scope."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
