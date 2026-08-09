"""Settings persistence and per-script hotkey binding behaviour.

Covers the two things that are easy to get subtly wrong and impossible to
notice by clicking around once: what settings.json keeps across restarts,
and whether Cancel on the per-script settings card really cancels.
"""

import json

import pytest


@pytest.fixture
def app_dir(tmp_path, monkeypatch):
    """Point every settings/registry path at a throwaway directory.

    These modules resolve their paths at import time, so the constants
    have to be patched in each module that already grabbed a copy."""
    from core import settings as core_settings

    scripts = tmp_path / "scripts"
    scripts.mkdir()
    monkeypatch.setattr(core_settings, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(core_settings, "SETTINGS_PATH", str(tmp_path / "settings.json"))
    monkeypatch.setattr(core_settings, "SCRIPTS_DIR", str(scripts))
    monkeypatch.setattr(core_settings, "LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(
        core_settings, "SCRIPT_DATA_PATH", str(scripts / "_script_data.json"))
    monkeypatch.setattr(
        core_settings, "_LEGACY_BINDINGS_PATH", str(scripts / "_bindings.json"))
    monkeypatch.setattr(
        core_settings, "_LEGACY_SETTINGS_PATH", str(scripts / "_script_settings.json"))
    return tmp_path


@pytest.fixture
def no_modal_dialogs(monkeypatch):
    """Stub out QMessageBox.warning.

    The card raises it to explain a rejected hotkey, and a real modal
    would block the test run forever with nobody there to dismiss it."""
    from PySide6.QtWidgets import QMessageBox

    calls = []
    monkeypatch.setattr(
        QMessageBox, "warning",
        staticmethod(lambda *a, **kw: calls.append(a) or QMessageBox.Ok))
    return calls


# -- settings.json hygiene ----------------------------------------------

def test_unknown_keys_are_dropped_on_load(app_dir):
    """Settings belonging to removed features used to be merged back in and
    re-written forever, so the file grew a tail nothing reads."""
    from core.settings import SettingsManager, SETTINGS_PATH

    (app_dir / "settings.json").write_text(json.dumps({
        "language": "en",
        "mouse_move_speed_level": 25,   # from a since-removed global setting
        "click_gap_lmb_value": 10,      # ditto
        "command_gap_ms": 104,          # ditto
    }), encoding="utf-8")

    sm = SettingsManager()
    assert sm.get("language") == "en"          # real setting survives
    assert sm.get("mouse_move_speed_level") is None
    assert "command_gap_ms" not in sm.data

    sm.save()
    written = json.loads(open(SETTINGS_PATH, encoding="utf-8").read())
    assert "click_gap_lmb_value" not in written


def test_known_settings_round_trip(app_dir):
    from core.settings import SettingsManager

    sm = SettingsManager()
    sm.set("interface_scale", 130)
    sm.set("hotkey_run", "F9")
    assert SettingsManager().get("interface_scale") == 130
    assert SettingsManager().get("hotkey_run") == "F9"


def test_corrupt_settings_file_falls_back_to_defaults(app_dir):
    from core.settings import SettingsManager

    (app_dir / "settings.json").write_text("{ not json", encoding="utf-8")
    assert SettingsManager().get("hotkey_run") == "F6"


# -- per-script settings -------------------------------------------------

def test_caller_default_wins_over_the_generic_default(app_dir):
    from core.settings import ScriptSettingsManager

    ssm = ScriptSettingsManager()
    # Never set for this script -> the caller's own default must come back,
    # not DEFAULT_PER_SCRIPT's value for the same key.
    assert ssm.get("x.ms", "mouse_speed_level", 7) == 7


def test_set_all_replaces_rather_than_merges(app_dir):
    from core.settings import ScriptSettingsManager

    ssm = ScriptSettingsManager()
    ssm.set("x.ms", "mouse_speed_level", 1)
    ssm.set_all("x.ms", {"click_gap_value": 5})
    assert ssm.get_all("x.ms")["click_gap_value"] == 5
    # mouse_speed_level falls back to its default, it isn't left stuck on 1
    assert ssm.get_all("x.ms")["mouse_speed_level"] != 1


def test_unknown_keys_are_not_persisted(app_dir):
    from core.settings import ScriptSettingsManager

    ssm = ScriptSettingsManager()
    ssm.set_all("x.ms", {"mouse_speed_level": 3, "bogus_key": 1})
    assert "bogus_key" not in ssm.get_all("x.ms")


# -- hotkey registry -----------------------------------------------------

def test_conflict_detection_ignores_the_script_itself(app_dir):
    from core.script_registry import ScriptRegistry

    reg = ScriptRegistry()
    reg.set("a.ms", "F9")
    reg.set("b.ms", "F10")
    assert reg.find_conflict("F9", exclude_filename="a.ms") is None
    assert reg.find_conflict("F9", exclude_filename="b.ms") == "a.ms"


def test_conflict_detection_is_case_insensitive(app_dir):
    from core.script_registry import ScriptRegistry

    reg = ScriptRegistry()
    reg.set("a.ms", "alt+b")
    assert reg.find_conflict("ALT+B") == "a.ms"


def test_legacy_dict_bindings_still_resolve(app_dir):
    """Bindings were once stored as {"hotkey": ..., <other per-script
    settings that used to live alongside it>}."""
    from core.script_registry import ScriptRegistry
    from core.settings import SCRIPT_DATA_PATH

    with open(SCRIPT_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump({"bindings": {"old.ms": {"hotkey": "F9", "extra_flag": True}}}, f)
    reg = ScriptRegistry()
    assert reg.get("old.ms") == "F9"
    assert reg.all_bindings() == {"old.ms": "F9"}


def test_legacy_files_are_migrated_into_shared_script_data(app_dir):
    """Upgrading from the two-file layout shouldn't drop existing hotkeys
    or per-script settings — they get merged into SCRIPT_DATA_PATH the
    first time anything touches it."""
    from core.settings import _LEGACY_BINDINGS_PATH, _LEGACY_SETTINGS_PATH

    with open(_LEGACY_BINDINGS_PATH, "w", encoding="utf-8") as f:
        json.dump({"old.ms": "F9"}, f)
    with open(_LEGACY_SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump({"old.ms": {"mouse_speed_level": 3}}, f)

    from core.script_registry import ScriptRegistry
    from core.settings import ScriptSettingsManager

    reg = ScriptRegistry()
    settings = ScriptSettingsManager()
    assert reg.get("old.ms") == "F9"
    assert settings.get("old.ms", "mouse_speed_level") == 3


# -- the card's Save/Cancel contract -------------------------------------

def _make_card(filename, app_dir, qapp):
    from core.settings import ScriptSettingsManager
    from core.script_registry import ScriptRegistry
    from gui.script_settings_dialog import ScriptSettingsCard

    registry = ScriptRegistry()
    card = ScriptSettingsCard(
        filename, ScriptSettingsManager(), lang="en",
        reserved_hotkeys_provider=lambda: {}, script_registry=registry)
    return card, registry


def test_capturing_a_valid_hotkey_persists_immediately(app_dir, qapp):
    """No more Save/Cancel step — a validated capture writes straight
    through to the registry (and to disk)."""
    from core.script_registry import ScriptRegistry

    reg = ScriptRegistry()
    reg.set("a.ms", "F9")

    card, registry = _make_card("a.ms", app_dir, qapp)
    card.hotkey_btn.value = "F10"
    card._on_hotkey_captured()

    assert registry.get("a.ms") == "F10"
    assert ScriptRegistry().get("a.ms") == "F10"   # reached disk too


def test_clearing_the_hotkey_removes_the_binding_immediately(app_dir, qapp):
    from core.script_registry import ScriptRegistry

    ScriptRegistry().set("a.ms", "F9")
    card, _ = _make_card("a.ms", app_dir, qapp)
    card._on_hotkey_cleared()
    assert ScriptRegistry().get("a.ms") in (None, "")


def test_a_conflicting_hotkey_is_bounced_back(app_dir, qapp, no_modal_dialogs):
    from core.script_registry import ScriptRegistry

    reg = ScriptRegistry()
    reg.set("a.ms", "F9")
    reg.set("b.ms", "F10")

    card, _ = _make_card("b.ms", app_dir, qapp)
    card.hotkey_btn.value = "F9"                   # already owned by a.ms
    card._on_hotkey_captured()
    assert card.hotkey_btn.value == "F10"          # reverted to its own
    assert no_modal_dialogs, "the clash should have been explained to the user"


def test_a_reserved_hotkey_is_bounced_back(app_dir, qapp, no_modal_dialogs):
    from core.settings import ScriptSettingsManager
    from core.script_registry import ScriptRegistry
    from gui.script_settings_dialog import ScriptSettingsCard

    ScriptRegistry().set("a.ms", "F10")
    card = ScriptSettingsCard(
        "a.ms", ScriptSettingsManager(), lang="en",
        reserved_hotkeys_provider=lambda: {"F6": "Run"},
        script_registry=ScriptRegistry())
    card.hotkey_btn.value = "F6"
    card._on_hotkey_captured()
    assert card.hotkey_btn.value == "F10"
    assert no_modal_dialogs


# -- the Settings page's Save/Cancel contract ----------------------------
#
# The interface-size slider applies only on Save, same as every hotkey
# field on the page — it used to preview live while dragging, but that
# made it the only control on the page that behaved that way, which read
# as inconsistent rather than helpful.

def _settings_page(app_dir, qapp):
    from core.settings import SettingsManager
    from gui.settings_page import SettingsPage

    sm = SettingsManager()
    sm.set("hotkey_toggle_binds", "ALT+B")
    sm.set("interface_scale", 100)
    page = SettingsPage(sm, lang="ru")
    return sm, page


def test_dragging_the_scale_slider_does_not_apply_it(app_dir, qapp):
    from gui import scaling

    scaling.set_scale(100)
    try:
        _, page = _settings_page(app_dir, qapp)
        page.interface_scale_slider.setValue(150)
        assert scaling.scale_factor() == 1.0, \
            "the slider must not touch the live scale until Save is pressed"
    finally:
        scaling.set_scale(100)


def test_cancel_writes_nothing(app_dir, qapp):
    import json
    from core.settings import SETTINGS_PATH

    _, page = _settings_page(app_dir, qapp)
    page.interface_scale_slider.setValue(150)
    page._on_cancel()

    on_disk = json.load(open(SETTINGS_PATH, encoding="utf-8"))
    assert on_disk["interface_scale"] == 100
    assert on_disk["hotkey_toggle_binds"] == "ALT+B"


def test_save_persists_scale_and_derived_font_size(app_dir, qapp):
    from core.settings import SettingsManager
    from gui import scaling

    sm, page = _settings_page(app_dir, qapp)
    page.interface_scale_slider.setValue(140)
    page._on_save()

    reloaded = SettingsManager()
    assert reloaded.get("interface_scale") == 140
    assert reloaded.get("font_size") == scaling.font_size_for(140)
    # ...and the untouched hotkey survives the round trip
    assert reloaded.get("hotkey_toggle_binds") == "ALT+B"


# -- layout regressions (captions removed, buttons re-aligned) -----------

def test_hotkey_rows_have_no_caption_beneath_them(app_dir, qapp):
    """Per-row hint text under each hotkey field was removed — it read as
    a mismatched addition to the page's design."""
    from PySide6.QtWidgets import QLabel

    _, page = _settings_page(app_dir, qapp)
    captions = [w for w in page.findChildren(QLabel)
                if w.objectName() == "settingsRowCaption"]
    assert captions == []


def test_reset_button_is_not_a_special_ghost_style(app_dir, qapp):
    """Reset used to be its own one-off "dangerGhostButton" look; it now
    reuses the same ghost-button style as Cancel elsewhere in the app."""
    _, page = _settings_page(app_dir, qapp)
    assert page.reset_btn.objectName() == "dialogGhostButton"


def test_open_folder_button_is_not_left_hugged(app_dir, qapp):
    """The folder button used to share hotkeyFieldButton's text-align:left
    (meant for value displays), leaving a big empty gap on its right."""
    from PySide6.QtWidgets import QPushButton

    _, page = _settings_page(app_dir, qapp)
    buttons = [w for w in page.findChildren(QPushButton)
               if w.objectName() == "settingsActionButton"]
    assert len(buttons) == 1


def test_home_cards_stop_growing_past_a_sane_width(qapp):
    from gui.main_window import HomeCard
    from gui import scaling

    card = HomeCard("Title", "Description", icon_name="file")
    assert card.maximumWidth() == scaling.px(360)


def test_home_page_margins_stay_symmetric_when_maximized(qapp):
    """Regression: the card row used to grow past its combined max width
    with nowhere for the leftover space to go but the right edge (no
    partner stretch item), so a maximized window left the cards bunched
    on the left with a big lopsided gap after them. The page now widens
    its own left/right content margins in lockstep on resize instead."""
    from gui.main_window import _HomePage
    from PySide6.QtGui import QResizeEvent
    from PySide6.QtWidgets import QVBoxLayout

    page = _HomePage()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(_HomePage.BASE_MARGIN, 40, _HomePage.BASE_MARGIN, 32)

    def resize_to(width, height):
        old = page.size()
        page.resize(width, height)
        page.resizeEvent(QResizeEvent(page.size(), old))

    # Narrower than the cards' combined max width: margins stay at the base
    # value, i.e. cards get to fill the row instead of being squeezed by a
    # margin that was never earned.
    resize_to(900, 600)
    m = layout.contentsMargins()
    assert m.left() == m.right() == _HomePage.BASE_MARGIN

    # Wider than the cards' combined max width: the excess is split evenly
    # between the two sides rather than left as a one-sided gap.
    resize_to(_HomePage.CARDS_MAX_WIDTH + 2 * _HomePage.BASE_MARGIN + 200, 600)
    m = layout.contentsMargins()
    assert m.left() == m.right()
    assert m.left() > _HomePage.BASE_MARGIN
