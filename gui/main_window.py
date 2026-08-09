import os
import time

from PySide6.QtCore import Qt, Signal, QObject, QPoint
from PySide6.QtGui import (
    QIcon, QTextCursor, QPixmap, QColor, QGuiApplication,
    QTextCharFormat, QFont, QShortcut, QKeySequence,
)
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPlainTextEdit, QTabWidget, QTabBar, QLabel, QFileDialog, QMessageBox, QSystemTrayIcon,
    QMenu, QPushButton, QApplication, QLineEdit,
    QStackedWidget, QButtonGroup, QFrame
)
from pynput.mouse import Controller as MouseController

from core.parser import parse_program, ParseError, RamProgram
from core.executor import Executor, RamExecutor
from core.estimator import estimate_seconds, format_duration
from core.hotkeys import HotkeyManager
from core.logger import Logger
from core.settings import SettingsManager, LOGS_DIR, SCRIPTS_DIR, ScriptSettingsManager
from core.i18n import tr
from core.script_registry import ScriptRegistry
from core.timing import (
    mouse_speed_level_to_seconds, click_gap_to_seconds,
    exec_speed_level_to_seconds, MOUSE_SPEED_MAX_LEVEL, EXEC_SPEED_DEFAULT_LEVEL,
)

from .confirm_dialog import ConfirmCard
from . import icons
from . import scaling
from .editor import CodeEditor
from .help_page import HelpPage
from .settings_page import SettingsPage
from .script_manager import ScriptsPage
from .overlay import ModalOverlay
from .new_script_card import NewScriptCard
from .script_settings_dialog import ScriptSettingsCard

APP_NAME = "MacroStudio"
APP_VERSION = "v1.0"

# Console tab line styling per log level: (fixed-width tag, tag text
# color, tag chip background, message color). Console only ever shows
# info/success/warn — errors are routed straight to the Errors tab (see
# _log_error / _render_compile_error) — but the dict is keyed by level
# rather than hardcoded so _append_log stays a one-line-per-call helper.
# Grayscale except for the tag chip's "loudness", which climbs from a
# barely-there INFO tag up to a filled white WARN chip.
LEVEL_STYLE = {
    "info": ("INFO", "#9a9ca3", "#1e1f22", "#c7c8cc"),
    "success": ("OK", "#f2f2f3", "#2c2d31", "#c7c8cc"),
    "warn": ("WARN", "#f2f2f3", "#4a4b52", "#e3e4e7"),
}

PAGE_HOME, PAGE_SCRIPTS, PAGE_EDITOR, PAGE_SETTINGS, PAGE_HELP = range(5)


_LOGO_MASTER = None


def _logo_master():
    """The MS logo (white rounded square, black monogram) loaded once from
    resources/logo.png and reused as the source for every scaled pixmap —
    used as the app/tray/taskbar icon and the sidebar brand mark."""
    global _LOGO_MASTER
    if _LOGO_MASTER is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base_dir, "resources", "logo.png")
        _LOGO_MASTER = QPixmap(path)
    return _LOGO_MASTER


def _draw_ms_logo(size):
    master = _logo_master()
    if master.isNull():
        return QPixmap(size, size)
    return master.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def make_icon():
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_draw_ms_logo(size))
    return icon


class Bridge(QObject):
    """Relays callbacks that fire on worker/listener threads into the Qt
    main thread, via queued signal-slot connections."""
    log_signal = Signal(str, str)
    error_signal = Signal(str)
    coords_signal = Signal(int, int)
    run_requested = Signal()
    stop_requested = Signal()
    run_bound_script = Signal(str)
    ram_index_signal = Signal(int, int)
    toggle_binds_requested = Signal()


def _nav_icon(name):
    """Two-tone icon for a checkable sidebar button: dim when the page
    isn't active, dark (to sit on the white checked pill) when it is —
    Qt swaps between them automatically based on the button's checked
    state, so no manual repainting is needed."""
    ic = QIcon()
    ic.addPixmap(icons.pixmap(name, "#a9abb1", 17), QIcon.Normal, QIcon.Off)
    ic.addPixmap(icons.pixmap(name, "#131416", 17), QIcon.Normal, QIcon.On)
    return ic


class NavButton(QPushButton):
    """One entry in the left sidebar."""
    def __init__(self, text, icon_name=None, checkable=False, parent=None):
        super().__init__(text, parent)
        self.setObjectName("navButton")
        self.setCheckable(checkable)
        self.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self, 38)
        if icon_name:
            self.setIcon(_nav_icon(icon_name))
            scaling.icon_size(self, 17)


class IconButton(QPushButton):
    """Square icon-style button used in the top bar (back/forward/more).
    No tooltip — anything worth explaining lives in Help instead."""
    def __init__(self, icon_name, parent=None, icon_size=19, color="#d8d9dc"):
        super().__init__(parent)
        self.setObjectName("iconButton")
        scaling.fixed_size(self, 40, 40)
        self.setCursor(Qt.PointingHandCursor)
        self._icon_name = icon_name
        self._icon_color = color
        self._icon_px = icon_size
        scaling.scaled_icon(self, icon_name, color, icon_size)

    def set_enabled_look(self, enabled):
        self.setEnabled(enabled)
        color = self._icon_color if enabled else "#45464b"
        self.setIcon(icons.icon(self._icon_name, color, scaling.px(self._icon_px)))


class HomeCard(QPushButton):
    """A big tappable card on the Home page (Open / New / Settings) with
    a large outline icon on the trailing edge, like a proper feature
    card instead of bare text."""
    def __init__(self, title, desc, icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName("homeCard")
        self.setCursor(Qt.PointingHandCursor)
        scaling.minimum_height(self, 132)
        # Capped so the three cards stop growing into oversized boxes with
        # a lone icon adrift in a corner once the window is maximized or
        # just wide — everything else on this page (title, subtitle) stays
        # left-anchored at its natural size, and these should too.
        scaling.maximum_width(self, 360)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 18, 18, 18)
        outer.setSpacing(10)

        text_col = QVBoxLayout()
        text_col.setSpacing(8)
        t = QLabel(title)
        t.setObjectName("homeCardTitle")
        d = QLabel(desc)
        d.setObjectName("homeCardDesc")
        d.setWordWrap(True)
        text_col.addWidget(t)
        text_col.addWidget(d)
        text_col.addStretch(1)
        outer.addLayout(text_col, 1)

        if icon_name:
            icon_label = QLabel()
            icon_label.setObjectName("homeCardIcon")
            scaling.scaled_pixmap_label(icon_label, icon_name, "#4a4b52", 34)
            icon_label.setAlignment(Qt.AlignTop | Qt.AlignRight)
            outer.addWidget(icon_label, 0, Qt.AlignTop)

        self._title_label = t
        self._desc_label = d

    def set_texts(self, title, desc):
        self._title_label.setText(title)
        self._desc_label.setText(desc)


class _HomePage(QWidget):
    """The Home page's own content margins grow symmetrically once the
    window is wider than the three cards' combined max width, instead of
    the cards simply hitting their cap and dumping all the leftover
    space on the right — QHBoxLayout stretch factors don't reliably
    reproduce "fill first, then center" once a widget's own maximumWidth
    is involved, so this computes the margin directly on resize instead
    of fighting the layout's stretch distribution for it."""

    BASE_MARGIN = 32
    CARDS_MAX_WIDTH = 3 * 360 + 2 * 16  # 3 cards + 2 gaps between them

    def resizeEvent(self, event):
        super().resizeEvent(event)
        layout = self.layout()
        if layout is None:
            return
        extra = max(0, self.width() - self.CARDS_MAX_WIDTH - 2 * self.BASE_MARGIN)
        side = self.BASE_MARGIN + extra // 2
        m = layout.contentsMargins()
        layout.setContentsMargins(side, m.top(), side, m.bottom())


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = SettingsManager()
        self.lang = self.settings.get("language", "ru")
        self.logger = Logger(LOGS_DIR, on_record=lambda *a: None)

        self.bridge = Bridge()
        self.bridge.log_signal.connect(self._append_log)
        self.bridge.error_signal.connect(self._on_run_error)
        self.bridge.coords_signal.connect(self._on_coords_captured)
        self.bridge.run_requested.connect(self.run_script)
        self.bridge.stop_requested.connect(self.stop_script)
        self.bridge.run_bound_script.connect(self._run_bound_script)
        self.bridge.ram_index_signal.connect(self._on_ram_index)
        self.bridge.toggle_binds_requested.connect(self._toggle_script_bindings)
        self._mouse_probe = MouseController()

        self.executor = Executor(
            on_log=lambda msg, level="info": self.bridge.log_signal.emit(msg, level),
            on_error=lambda msg: self.bridge.error_signal.emit(msg),
        )
        self.executor.set_lang(self.lang)
        self._script_bindings_enabled = False
        self._bound_ram_state = {}  # path -> {"text": str, "executor": RamExecutor}

        self.hotkeys = HotkeyManager()
        self.script_registry = ScriptRegistry()
        self.script_settings_manager = ScriptSettingsManager()
        # Needs script_settings_manager above: mouse/click/execution speed
        # are now purely per-script settings (see _motion_for), so this
        # has to run after it exists.
        self._apply_motion_settings()

        self.app_icon = make_icon()
        self._untitled_counter = 0
        self._unread_errors = 0
        self._nav_history = []
        self._nav_pointer = -1
        self._navigating = False

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(self.app_icon)
        self.resize(1280, 800)

        self._build_ui()
        self._save_shortcut = QShortcut(QKeySequence.Save, self)
        self._save_shortcut.activated.connect(self.save_file)
        self._build_tray()
        self._apply_hotkeys()
        self._restore_geometry()
        self.apply_theme()
        self._navigate(PAGE_HOME)
        self._update_status_bar()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)
        right_col.addWidget(self._build_top_bar())

        self.stack = QStackedWidget()
        right_col.addWidget(self.stack, 1)

        right_wrap = QWidget()
        right_wrap.setLayout(right_col)
        root.addWidget(right_wrap, 1)

        # Built before any page can create a tab, so status-bar labels
        # always exist by the time the first tab-changed signal fires.
        self._build_status_bar()

        # Created before ScriptsPage so it can be shared with it (the
        # delete-script confirmation) — one full-window scrim+card
        # instance for every confirmation in the app, not a page-local
        # one that would only dim its own page's content area.
        self.confirm_overlay = ModalOverlay(central)

        self.home_page = self._build_home_page()
        self.scripts_page = ScriptsPage(
            lang=self.lang, settings_manager=self.settings,
            confirm_overlay=self.confirm_overlay)
        self.scripts_page.open_requested.connect(self._open_saved_script)
        self.scripts_page.bindings_changed.connect(self._on_script_binding_deleted)
        self.editor_page = self._build_editor_page()
        self.settings_page = SettingsPage(
            self.settings, lang=self.lang,
            on_language_preview=self._preview_language,
            reserved_hotkeys_provider=self._reserved_hotkeys,
        )
        self.settings_page.saved.connect(self._on_settings_saved)
        self.settings_page.cancelled.connect(lambda: self._navigate(PAGE_HOME))
        self.settings_page.reset_confirmed.connect(self._on_settings_reset)
        self.help_page = HelpPage(lang=self.lang)

        self.stack.addWidget(self.home_page)       # PAGE_HOME
        self.stack.addWidget(self.scripts_page)     # PAGE_SCRIPTS
        self.stack.addWidget(self.editor_page)      # PAGE_EDITOR
        self.stack.addWidget(self.settings_page)    # PAGE_SETTINGS
        self.stack.addWidget(self.help_page)        # PAGE_HELP

        # "New script" naming happens on an overlay drawn on top of the
        # whole window, never a separate popup — covers the sidebar too.
        self.new_script_overlay = ModalOverlay(central)
        self.new_script_card = NewScriptCard(lang=self.lang)
        self.new_script_card.create_requested.connect(self._on_new_script_confirmed)
        self.new_script_card.cancel_requested.connect(self.new_script_overlay.hide_overlay)
        self.new_script_overlay.set_content(self.new_script_card)

        self.script_settings_overlay = ModalOverlay(central)
        self._script_settings_card = None

    # -- sidebar ----------------------------------------------------------
    def _build_sidebar(self):
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        scaling.fixed_width(sidebar, 220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        avatar = QLabel()
        avatar.setObjectName("brandAvatar")
        scaling.fixed_size(avatar, 28, 28)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setPixmap(_draw_ms_logo(scaling.px(28)))
        brand_row.addWidget(avatar)
        brand_name = QLabel(APP_NAME)
        brand_name.setObjectName("sidebarBrandName")
        brand_row.addWidget(brand_name)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)
        layout.addSpacing(18)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.nav_home = NavButton(tr("nav_home", self.lang), icon_name="home", checkable=True)
        self.nav_scripts = NavButton(tr("nav_scripts", self.lang), icon_name="file", checkable=True)
        self.nav_new = NavButton(tr("nav_new_script", self.lang), icon_name="plus_square")
        self.nav_group.addButton(self.nav_home)
        self.nav_group.addButton(self.nav_scripts)

        self.nav_home.clicked.connect(lambda: self._navigate(PAGE_HOME))
        self.nav_scripts.clicked.connect(lambda: self._navigate(PAGE_SCRIPTS))
        self.nav_new.clicked.connect(self.new_script)

        layout.addWidget(self.nav_home)
        layout.addWidget(self.nav_scripts)
        layout.addWidget(self.nav_new)

        divider = QFrame()
        divider.setObjectName("sidebarDivider")
        divider.setFixedHeight(1)
        layout.addSpacing(8)
        layout.addWidget(divider)
        layout.addSpacing(8)

        self.nav_settings = NavButton(tr("settings", self.lang), icon_name="gear", checkable=True)
        self.nav_help = NavButton(tr("nav_help", self.lang), icon_name="help_circle", checkable=True)
        self.nav_group.addButton(self.nav_settings)
        self.nav_group.addButton(self.nav_help)
        self.nav_settings.clicked.connect(self._open_settings)
        self.nav_help.clicked.connect(self._open_help)
        layout.addWidget(self.nav_settings)
        layout.addWidget(self.nav_help)

        layout.addStretch(1)

        footer = QWidget()
        footer.setObjectName("sidebarFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(10, 8, 10, 8)
        footer_layout.setSpacing(8)
        f_avatar = QLabel()
        f_avatar.setObjectName("brandAvatar")
        scaling.fixed_size(f_avatar, 30, 30)
        f_avatar.setAlignment(Qt.AlignCenter)
        f_avatar.setPixmap(_draw_ms_logo(scaling.px(30)))
        footer_layout.addWidget(f_avatar)
        f_text = QVBoxLayout()
        f_text.setSpacing(0)
        f_title = QLabel(f"{APP_NAME} beta")
        f_title.setObjectName("brandTitle")
        f_version = QLabel(APP_VERSION)
        f_version.setObjectName("brandVersion")
        f_text.addWidget(f_title)
        f_text.addWidget(f_version)
        footer_layout.addLayout(f_text)
        footer_layout.addStretch(1)
        layout.addWidget(footer)

        return sidebar

    # -- top bar ------------------------------------------------------------
    def _build_top_bar(self):
        bar = QWidget()
        bar.setObjectName("topBar")
        scaling.fixed_height(bar, 58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(10)

        self.back_btn = IconButton("chevron_left", icon_size=20)
        self.forward_btn = IconButton("chevron_right", icon_size=20)
        self.back_btn.clicked.connect(self._go_back)
        self.forward_btn.clicked.connect(self._go_forward)
        layout.addWidget(self.back_btn)
        layout.addWidget(self.forward_btn)

        self.search_box = QLineEdit()
        self.search_box.setObjectName("searchBox")
        scaling.fixed_height(self.search_box, 40)
        self.search_box.setPlaceholderText(tr("search_placeholder", self.lang))
        self.search_box.addAction(icons.icon("search", "#6a6c72", scaling.px(15)), QLineEdit.LeadingPosition)
        self.search_box.returnPressed.connect(self._on_search_next)
        self.search_box.textChanged.connect(self._on_search_text_changed)
        layout.addWidget(self.search_box, 1)

        self.run_btn = QPushButton(tr("run", self.lang))
        self.run_btn.setObjectName("runButton")
        self.run_btn.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self.run_btn, 40)
        scaling.scaled_icon(self.run_btn, "play", "#131416", 12)
        self.run_btn.clicked.connect(self.run_script)
        layout.addWidget(self.run_btn)

        self.stop_btn = QPushButton(tr("stop", self.lang))
        self.stop_btn.setObjectName("stopButton")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self.stop_btn, 40)
        scaling.scaled_icon(self.stop_btn, "stop_square", "#e4e5e8", 12)
        self.stop_btn.clicked.connect(self.stop_script)
        layout.addWidget(self.stop_btn)

        # Run/Stop sit side by side and read as one pair, so they share a
        # single width (the wider of the two, per the active language)
        # instead of each hugging its own text — that's what actually made
        # the row feel lopsided before.
        self._sync_run_stop_width()

        # The overflow ("more") button is the one deliberate exception to
        # the shared pill shape above — it stays a plain square icon
        # button, same height as the rest so it still sits level in the row.
        self.more_btn = IconButton("more_vertical", icon_size=21)
        self.more_btn.clicked.connect(self._show_more_menu)
        layout.addWidget(self.more_btn)

        return bar

    def _sync_run_stop_width(self):
        """Run and Stop are a pair, not two independent buttons — keep
        them locked to the same (wider-of-the-two) width so switching
        language never leaves one narrower than the other."""
        self.run_btn.setMinimumWidth(0)
        self.stop_btn.setMinimumWidth(0)
        pair_width = max(self.run_btn.sizeHint().width(), self.stop_btn.sizeHint().width())
        self.run_btn.setFixedWidth(pair_width)
        self.stop_btn.setFixedWidth(pair_width)

    def _show_more_menu(self):
        menu = QMenu(self)
        save_action = menu.addAction(tr("menu_save", self.lang))
        save_as_action = menu.addAction(tr("menu_save_as", self.lang))
        close_tab_action = menu.addAction(tr("menu_close_tab", self.lang))
        menu.addSeparator()
        binds_action = menu.addAction(tr("hotkey_toggle_binds_label", self.lang).rstrip(":"))
        save_action.triggered.connect(self.save_file)
        save_as_action.triggered.connect(lambda: self.save_file(force_dialog=True))
        close_tab_action.triggered.connect(lambda: self._close_tab(self.file_tabs.currentIndex()))
        binds_action.triggered.connect(self._toggle_script_bindings)
        self._popup_menu_within_window(menu, self.more_btn)

    def _popup_menu_within_window(self, menu, anchor_btn):
        """Anchor a popup menu to `anchor_btn`, but always keep it fully
        inside this window's own bounds — otherwise, on a small/resized
        window, the menu can spill out past the app's edge and look like
        a detached, broken floating box."""
        menu_size = menu.sizeHint()
        btn_bottom_right = anchor_btn.mapToGlobal(anchor_btn.rect().bottomRight())
        btn_top_right = anchor_btn.mapToGlobal(anchor_btn.rect().topRight())
        win_top_left = self.mapToGlobal(self.rect().topLeft())
        win_bottom_right = self.mapToGlobal(self.rect().bottomRight())

        x = btn_bottom_right.x() - menu_size.width()
        x = max(win_top_left.x() + 4, min(x, win_bottom_right.x() - menu_size.width() - 4))

        y = btn_bottom_right.y() + 2
        if y + menu_size.height() > win_bottom_right.y() - 4:
            y = btn_top_right.y() - menu_size.height() - 2

        menu.exec(QPoint(x, y))

    # -- home page ------------------------------------------------------------
    def _build_home_page(self):
        page = _HomePage()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(_HomePage.BASE_MARGIN, 40, _HomePage.BASE_MARGIN, 32)
        layout.setSpacing(6)

        self.home_title = QLabel(tr("home_title", self.lang))
        self.home_title.setObjectName("pageTitle")
        self.home_title.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        layout.addWidget(self.home_title)

        self.home_subtitle = QLabel(tr("home_subtitle", self.lang))
        self.home_subtitle.setObjectName("pageSubtitle")
        self.home_subtitle.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        layout.addWidget(self.home_subtitle)
        layout.addSpacing(24)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)

        self.home_card_open = HomeCard(tr("home_card_open_title", self.lang), tr("home_card_open_desc", self.lang), icon_name="file")
        self.home_card_new = HomeCard(tr("home_card_new_title", self.lang), tr("home_card_new_desc", self.lang), icon_name="plus_square")
        self.home_card_settings = HomeCard(tr("home_card_settings_title", self.lang), tr("home_card_settings_desc", self.lang), icon_name="gear")
        self.home_card_open.clicked.connect(lambda: self._navigate(PAGE_SCRIPTS))
        self.home_card_new.clicked.connect(self.new_script)
        self.home_card_settings.clicked.connect(self._open_settings)

        for card in (self.home_card_open, self.home_card_new, self.home_card_settings):
            cards_row.addWidget(card, 1)
        layout.addLayout(cards_row)
        layout.addStretch(1)

        return page

    # -- editor page (tabs + console + local status row) --------------------
    def _build_editor_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(6)
        layout.addWidget(splitter, 1)

        self.file_tabs = QTabWidget()
        self.file_tabs.setObjectName("fileTabs")
        self.file_tabs.setTabsClosable(False)  # custom close buttons — see _make_tab_close_button
        # Reordering tabs by dragging outside the tab bar could make a tab
        # disappear on some Qt/Windows combinations. Tabs stay in a stable
        # order until that interaction can be made fully safe.
        self.file_tabs.setMovable(False)
        self.file_tabs.currentChanged.connect(self._on_current_tab_changed)

        corner = QWidget()
        corner_layout = QHBoxLayout(corner)
        corner_layout.setContentsMargins(0, 0, 8, 0)
        corner_layout.setSpacing(6)

        add_tab_btn = QPushButton()
        add_tab_btn.setObjectName("addTabButton")
        scaling.scaled_icon(add_tab_btn, "plus", "#d4d5d8", 15)
        scaling.fixed_size(add_tab_btn, 30, 30)
        add_tab_btn.setCursor(Qt.PointingHandCursor)
        add_tab_btn.setToolTip(tr("nav_new_script", self.lang))
        add_tab_btn.clicked.connect(self.new_script)
        corner_layout.addWidget(add_tab_btn)

        self.script_settings_btn = QPushButton()
        self.script_settings_btn.setObjectName("addTabButton")
        scaling.scaled_icon(self.script_settings_btn, "script_settings", "#d4d5d8", 15)
        scaling.fixed_size(self.script_settings_btn, 30, 30)
        self.script_settings_btn.setCursor(Qt.PointingHandCursor)
        self.script_settings_btn.setToolTip(tr("script_settings_tooltip", self.lang))
        self.script_settings_btn.clicked.connect(self._open_script_settings)
        corner_layout.addWidget(self.script_settings_btn)

        self.file_tabs.setCornerWidget(corner, Qt.TopRightCorner)

        splitter.addWidget(self.file_tabs)
        splitter.addWidget(self._build_console_panel())
        splitter.setSizes([560, 190])

        # No tab is created here on purpose — the editor page starts
        # empty and the first tab appears only once the person actually
        # creates or opens a script (previously a blank "Untitled.ms"
        # tab was always created up front, which then sat around
        # alongside whatever the person opened next).
        return page

    def _make_tab_close_button(self, editor):
        btn = QPushButton()
        btn.setObjectName("tabCloseButton")
        scaling.scaled_icon(btn, "x", "#8b8d93", 10)
        scaling.fixed_size(btn, 20, 20)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self._close_tab(self.file_tabs.indexOf(editor)))
        return btn

    def _build_console_panel(self):
        panel = QWidget()
        panel.setObjectName("consolePanel")
        layout = QVBoxLayout(panel)
        # Top margin trimmed down from the bottom one on purpose — pulls
        # the switches/Clear row up closer to the splitter instead of
        # leaving it floating in the middle of its allotted space.
        layout.setContentsMargins(14, 2, 14, 10)
        layout.setSpacing(8)

        # Everything below — the Console/Errors switches, the log view,
        # and the command line — lives inside one bordered surface, so
        # the outline runs continuously from the menu at the top down
        # to the command row at the bottom instead of stopping partway.
        self.console_surface = QWidget()
        self.console_surface.setObjectName("consoleSurface")
        surface_layout = QVBoxLayout(self.console_surface)
        surface_layout.setContentsMargins(0, 0, 0, 0)
        surface_layout.setSpacing(0)

        menu_bar = QWidget()
        menu_bar.setObjectName("consoleMenuBar")
        header = QHBoxLayout(menu_bar)
        # Same horizontal inset as the log view's own padding below, so the
        # switches/clear button line up with the text instead of sitting
        # slightly narrower than it.
        # Top and bottom padding deliberately uneven: buttons sit high
        # (small top gap), but the divider line below them gets more
        # breathing room (bigger bottom gap) so it doesn't crowd the pills.
        header.setContentsMargins(12, 4, 12, 9)
        header.setSpacing(10)

        # Plain text switches, no icons — matches the tab bar in the output
        # panel of editors like VS Code, where Console/Errors/Output are
        # distinguished by label alone rather than a small icon each.
        self.console_switch_group = QButtonGroup(self)
        self.console_switch_group.setExclusive(True)
        self.console_btn = QPushButton(tr("console_tab", self.lang))
        self.console_btn.setObjectName("consoleSwitch")
        self.console_btn.setCheckable(True)
        self.console_btn.setChecked(True)
        self.console_btn.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self.console_btn, 32)
        self.errors_btn = QPushButton(tr("errors_tab", self.lang))
        self.errors_btn.setObjectName("consoleSwitch")
        self.errors_btn.setCheckable(True)
        self.errors_btn.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self.errors_btn, 32)
        self.console_switch_group.addButton(self.console_btn)
        self.console_switch_group.addButton(self.errors_btn)
        header.addWidget(self.console_btn)
        header.addWidget(self.errors_btn)

        # Small unread-error dot, right after "Ошибки" — same proven
        # pattern as self.binds_indicator in the status bar (plain layout
        # item, color set directly via setStyleSheet on the instance,
        # nothing overlaid or manually positioned). The earlier attempts
        # tried to overlay it on the button's corner via absolute
        # positioning / negative layout spacing, which never actually
        # rendered — trading the "sits right on the corner" look for
        # something that reliably shows up at all.
        self.error_dot = QLabel()
        self.error_dot.setFixedSize(8, 8)
        self.error_dot.setStyleSheet("background-color: #ef4444; border-radius: 4px;")
        self.error_dot.setVisible(False)
        header.addWidget(self.error_dot, 0, Qt.AlignVCenter)
        header.addStretch(1)

        # Plain text, no icon — same pill family as Консоль/Ошибки rather
        # than a distinct icon-ghost button, so the header reads as one
        # consistent row of buttons instead of two different styles.
        self.clear_console_btn = QPushButton(tr("clear_console_btn", self.lang))
        self.clear_console_btn.setObjectName("clearConsoleButton")
        self.clear_console_btn.setCursor(Qt.PointingHandCursor)
        scaling.fixed_height(self.clear_console_btn, 32)
        self.clear_console_btn.setToolTip(tr("clear_console_tooltip", self.lang))
        self.clear_console_btn.clicked.connect(self._clear_console)
        header.addWidget(self.clear_console_btn, 0, Qt.AlignVCenter)
        surface_layout.addWidget(menu_bar)

        self.console_stack = QStackedWidget()
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("consoleView")
        self.log_view.setReadOnly(True)
        self.error_view = QPlainTextEdit()
        self.error_view.setObjectName("consoleView")
        self.error_view.setReadOnly(True)
        self.console_stack.addWidget(self.log_view)
        self.console_stack.addWidget(self.error_view)
        surface_layout.addWidget(self.console_stack, 1)
        layout.addWidget(self.console_surface, 1)

        self.console_btn.clicked.connect(lambda: self._show_console_view(0))
        self.errors_btn.clicked.connect(lambda: self._show_console_view(1))

        return panel

    def _show_console_view(self, index, mark_read=True):
        self.console_stack.setCurrentIndex(index)
        # Keep the switch pills in sync even when this is called
        # programmatically (e.g. a compile error jumping straight to the
        # Errors tab) rather than from the buttons' own clicked signal —
        # otherwise the "Консоль" pill can stay highlighted while the
        # Errors content is what's actually showing.
        self.console_btn.setChecked(index == 0)
        self.errors_btn.setChecked(index == 1)
        # mark_read=False for the auto-jump a compile error itself
        # triggers (see run_script()) — without it, _register_error()
        # set the unread flag and this cleared it again in the very same
        # call stack, so the dot never had a chance to actually be seen.
        # A deliberate click on the "Ошибки" pill (mark_read defaults
        # True) still clears it normally.
        if index == 1 and mark_read:
            self._unread_errors = 0
            self._update_console_badge()

    def _clear_console(self):
        """Clear both output channels and their unread-error indicator,
        and reset the status-bar problem counter to match."""
        self.log_view.clear()
        self.error_view.clear()
        self._unread_errors = 0
        self._update_console_badge()
        self._update_status_bar()

    # -- status bar: live document stats, nothing else -----------------------
    def _build_status_bar(self):
        bar = self.statusBar()
        scaling.fixed_height(bar, 30)

        self.status_lines_label = QLabel("")
        self.status_lines_label.setObjectName("statusSegment")
        self.status_chars_label = QLabel("")
        self.status_chars_label.setObjectName("statusSegment")
        self.status_indents_label = QLabel("")
        self.status_indents_label.setObjectName("statusSegment")
        self.status_encoding_label = QLabel(tr("status_encoding", self.lang))
        self.status_encoding_label.setObjectName("statusSegment")
        self.status_filetype_label = QLabel(tr("status_filetype", self.lang))
        self.status_filetype_label.setObjectName("statusSegment")

        segments = (self.status_lines_label, self.status_chars_label, self.status_indents_label,
                    self.status_encoding_label, self.status_filetype_label)
        for i, w in enumerate(segments):
            bar.addWidget(w)
            if i < len(segments) - 1:
                bar.addWidget(self._status_sep())

        # Small status dot pinned to the far bottom-right corner of the
        # window: green when additional per-script hotkey binds are
        # active, red when the person has toggled them off.
        self.binds_indicator = QLabel()
        self.binds_indicator.setObjectName("bindsIndicator")
        scaling.fixed_size(self.binds_indicator, 7, 7)
        bar.addPermanentWidget(self.binds_indicator)
        # A permanent widget sits flush against the window's bottom-right
        # corner with no margin of its own — this small spacer insets the
        # dot from that corner instead of leaving it pinned right on it.
        corner_spacer = QWidget()
        scaling.fixed_size(corner_spacer, 10, 1)
        bar.addPermanentWidget(corner_spacer)

    def _status_sep(self):
        # Plain space, not a middle-dot glyph — some fonts/systems don't
        # carry that character and render it as a missing-glyph box.
        lbl = QLabel("   ")
        lbl.setObjectName("statusSegment")
        return lbl

    def _update_status_bar(self):
        editor = self._current_editor()
        if editor is None:
            self.status_lines_label.setText(tr("status_lines", self.lang).format(n=0))
            self.status_chars_label.setText(tr("status_chars", self.lang).format(n=0))
            self.status_indents_label.setText(tr("status_spaces", self.lang).format(n=0))
            return
        text = editor.toPlainText()
        lines = editor.document().blockCount()
        self.status_lines_label.setText(tr("status_lines", self.lang).format(n=lines))
        self.status_chars_label.setText(tr("status_chars", self.lang).format(n=len(text)))
        indents = text.count(" ") + text.count("\t")
        self.status_indents_label.setText(tr("status_spaces", self.lang).format(n=indents))

    def _update_console_badge(self):
        self.error_dot.setVisible(self._unread_errors > 0)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.app_icon, self)
        menu = QMenu()
        self.tray_open_action = menu.addAction(tr("tray_open", self.lang))
        self.tray_open_action.triggered.connect(self._restore_from_tray)
        self.tray_run_action = menu.addAction(tr("tray_run", self.lang))
        self.tray_run_action.triggered.connect(self.run_script)
        self.tray_stop_action = menu.addAction(tr("tray_stop", self.lang))
        self.tray_stop_action.triggered.connect(self.stop_script)
        menu.addSeparator()
        self.tray_quit_action = menu.addAction(tr("tray_quit", self.lang))
        self.tray_quit_action.triggered.connect(self._finish_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # ------------------------------------------------------------------
    # Navigation (Home / Scripts / Editor) with simple back/forward history.
    # Scripts stays highlighted while the editor is open too, since that's
    # where every open tab came from (New script counts as "Scripts" context
    # as well).
    # ------------------------------------------------------------------
    def _navigate(self, page_index, push=True):
        # Leaving Settings any way other than Save/Cancel (sidebar nav,
        # back/forward, "+") used to leave an unsaved language preview
        # applied to the whole app. Discard it here so "didn't press
        # Save" reliably means "nothing changed".
        if (self.stack.currentIndex() == PAGE_SETTINGS
                and page_index != PAGE_SETTINGS
                and hasattr(self, "settings_page")):
            self.settings_page.discard_unsaved()
        self.stack.setCurrentIndex(page_index)
        self.nav_home.setChecked(page_index == PAGE_HOME)
        self.nav_scripts.setChecked(page_index in (PAGE_SCRIPTS, PAGE_EDITOR))
        self.nav_settings.setChecked(page_index == PAGE_SETTINGS)
        self.nav_help.setChecked(page_index == PAGE_HELP)
        for btn in (self.nav_home, self.nav_scripts, self.nav_settings, self.nav_help):
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if page_index == PAGE_SCRIPTS:
            self.scripts_page.refresh()
        # The search box, Run/Stop, and the "..." menu only mean anything
        # when a script tab is actually open — on every other page they
        # used to sit there doing nothing (Run silently no-ops with no
        # tab, and the "..." menu offered Save/Save as/Close tab for a
        # tab that doesn't exist). Showing them only on the editor page
        # is what makes the "..." menu's contents match the page it's on.
        is_editor = page_index == PAGE_EDITOR
        self.search_box.setVisible(is_editor)
        self.run_btn.setVisible(is_editor)
        self.stop_btn.setVisible(is_editor)
        self.more_btn.setVisible(is_editor)
        if push and not self._navigating:
            self._nav_history = self._nav_history[: self._nav_pointer + 1]
            self._nav_history.append(page_index)
            self._nav_pointer = len(self._nav_history) - 1
        self._update_nav_buttons()

    def _go_back(self):
        if self._nav_pointer > 0:
            self._nav_pointer -= 1
            self._navigating = True
            self._navigate(self._nav_history[self._nav_pointer], push=False)
            self._navigating = False
        self._update_nav_buttons()

    def _go_forward(self):
        if self._nav_pointer < len(self._nav_history) - 1:
            self._nav_pointer += 1
            self._navigating = True
            self._navigate(self._nav_history[self._nav_pointer], push=False)
            self._navigating = False
        self._update_nav_buttons()

    def _update_nav_buttons(self):
        self.back_btn.set_enabled_look(self._nav_pointer > 0)
        self.forward_btn.set_enabled_look(self._nav_pointer < len(self._nav_history) - 1)

    # ------------------------------------------------------------------
    # Tabs
    # ------------------------------------------------------------------
    def _current_editor(self):
        if not hasattr(self, "file_tabs"):
            return None
        return self.file_tabs.currentWidget()

    def _add_tab(self, path=None, text=""):
        editor = CodeEditor()
        editor.setPlainText(text)
        editor.tab_path = path
        # Per-tab ram-script state: a script is only reloaded into its own
        # RamExecutor (resetting the ram1/ram2/... counter) when its text
        # actually changes — not on every F6 press.
        editor.ram_executor = None
        editor.ram_source = None
        editor.textChanged.connect(lambda ed=editor: self._on_tab_text_changed(ed))
        editor.cursorPositionChanged.connect(self._update_status_bar)

        if path:
            title = os.path.splitext(os.path.basename(path))[0]
            extension = os.path.splitext(path)[1] or ".ms"
        else:
            self._untitled_counter += 1
            suffix = "" if self._untitled_counter == 1 else f" {self._untitled_counter}"
            title = f"{tr('tab_untitled', self.lang)}{suffix}"
            extension = ".ms"

        index = self.file_tabs.addTab(editor, f"{title}{extension}")
        self.file_tabs.tabBar().setTabButton(index, QTabBar.RightSide, self._make_tab_close_button(editor))
        self.file_tabs.setCurrentIndex(index)
        self._navigate(PAGE_EDITOR)
        editor.setFocus()

        return editor

    def _tab_title_for(self, editor):
        text = self.file_tabs.tabText(self.file_tabs.indexOf(editor))
        return text[:-1] if text.endswith("*") else text

    def _mark_tab_dirty(self, editor, dirty):
        idx = self.file_tabs.indexOf(editor)
        if idx < 0:
            return
        base = self._tab_title_for(editor)
        self.file_tabs.setTabText(idx, base + ("*" if dirty else ""))

    def _on_tab_text_changed(self, editor):
        self._mark_tab_dirty(editor, True)
        if editor is self._current_editor():
            self._update_status_bar()

    def _on_current_tab_changed(self, _index):
        self._update_status_bar()
        query = self.search_box.text().strip()
        editor = self._current_editor()
        if editor is not None and query:
            editor.search_matches(query)

    def _close_tab(self, index):
        editor = self.file_tabs.widget(index)
        if editor is None:
            return
        if self._has_unsaved_changes(editor):
            # Captures the editor itself, not its index — the confirm
            # card is async (a ModalOverlay card, not a blocking native
            # dialog), so by the time the person actually answers, the
            # tab's index could in principle have moved.
            self._confirm_discard_changes(lambda: self._do_close_tab(editor))
            return
        self._do_close_tab(editor)

    def _do_close_tab(self, editor):
        index = self.file_tabs.indexOf(editor)
        if index == -1:
            return
        self.file_tabs.removeTab(index)
        editor.deleteLater()
        if self.file_tabs.count() == 0:
            # Do not manufacture a replacement document after the person
            # closes the last one. Return to Home with the editor empty.
            self.search_box.clear()
            self._nav_history = [page for page in self._nav_history if page != PAGE_EDITOR]
            self._nav_pointer = len(self._nav_history) - 1
            self._navigate(PAGE_HOME)

    def _open_saved_script(self, filename):
        path = os.path.join(SCRIPTS_DIR, filename)
        # If it's already open in a tab, just switch to it instead of a duplicate.
        for i in range(self.file_tabs.count()):
            ed = self.file_tabs.widget(i)
            if getattr(ed, "tab_path", None) == path:
                self.file_tabs.setCurrentIndex(i)
                self._navigate(PAGE_EDITOR)
                return
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            QMessageBox.critical(self, tr("load_error_title", self.lang), str(e))
            return
        self._add_tab(path=path, text=text)
        self._append_log(f"{tr('loaded_from', self.lang)}: {os.path.basename(path)}", "info")

    # ------------------------------------------------------------------
    # Hotkeys / per-script bindings
    # ------------------------------------------------------------------
    def _apply_hotkeys(self):
        run_hk = self.settings.get("hotkey_run", "F6")
        stop_hk = self.settings.get("hotkey_stop", "F7")
        capture_hk = self.settings.get("hotkey_capture", "F8")
        toggle_hk = self.settings.get("hotkey_toggle_binds", "")
        bindings = {
            run_hk: lambda: self.bridge.run_requested.emit(),
            stop_hk: lambda: self.bridge.stop_requested.emit(),
            capture_hk: self._capture_coordinates,
        }
        if toggle_hk.strip():
            bindings[toggle_hk] = lambda: self.bridge.toggle_binds_requested.emit()
        # Per-script binds are always *registered* here, but marked
        # "gated" so HotkeyManager itself won't suppress or fire them
        # while _script_bindings_enabled is False — see _Combo.gated and
        # HotkeyManager.set_script_binds_enabled(). Without this, binding
        # a script to something like a plain right-click made every
        # right-click anywhere get eaten the instant it was bound, long
        # before "доп. бинды" was ever turned on. _make_script_runner
        # below still checks the flag too, as a cheap defensive backstop.
        # Registering gated combos unconditionally here (rather than
        # leaving them out while disabled) — and having both the toggle
        # hotkey and this enabled flag flip a plain bool instead of
        # tearing down and rebuilding this whole listener — is what makes
        # the toggle hotkey itself reliable: rebuilding the listener used
        # to happen from inside a callback running on that same
        # listener's own background thread, which is a fragile thing to
        # hang a single key press on. A flag flip can't race with
        # anything.
        gated_keys = set(self.script_registry.all_bindings().values())
        for filename, hotkey in self.script_registry.all_bindings().items():
            bindings[hotkey] = self._make_script_runner(filename)
        self.hotkeys.set_hotkeys(bindings, gated_keys=gated_keys)
        self.hotkeys.set_script_binds_enabled(self._script_bindings_enabled)
        self._update_binds_indicator()

    def _update_binds_indicator(self):
        color = "#22c55e" if self._script_bindings_enabled else "#ef4444"
        self.binds_indicator.setStyleSheet(
            f"background-color: {color}; border-radius: 3px;"
        )
        key = "binds_indicator_on" if self._script_bindings_enabled else "binds_indicator_off"
        self.binds_indicator.setToolTip(tr(key, self.lang))

    def _toggle_script_bindings(self):
        self._script_bindings_enabled = not self._script_bindings_enabled
        self.hotkeys.set_script_binds_enabled(self._script_bindings_enabled)
        self._update_binds_indicator()
        key = "binds_on_log" if self._script_bindings_enabled else "binds_off_log"
        self._append_log(tr(key, self.lang), "info")

    def _reserved_hotkeys(self):
        reserved = {
            self.settings.get("hotkey_run", "F6").upper(): tr("reserved_run", self.lang),
            self.settings.get("hotkey_stop", "F7").upper(): tr("reserved_stop", self.lang),
            self.settings.get("hotkey_capture", "F8").upper(): tr("reserved_capture", self.lang),
        }
        toggle_hk = self.settings.get("hotkey_toggle_binds", "").strip()
        if toggle_hk:
            reserved[toggle_hk.upper()] = tr("reserved_toggle_binds", self.lang)
        return reserved

    def _make_script_runner(self, filename):
        path = os.path.join(SCRIPTS_DIR, filename)

        def _run_bound_script():
            if not self._script_bindings_enabled:
                return
            self.bridge.run_bound_script.emit(path)

        return _run_bound_script

    def _find_open_tab(self, path):
        """Return the editor already showing `path` in a tab, or None."""
        if not hasattr(self, "file_tabs"):
            return None
        for i in range(self.file_tabs.count()):
            ed = self.file_tabs.widget(i)
            if getattr(ed, "tab_path", None) == path:
                return ed
        return None

    def _run_bound_script(self, path):
        if self._any_executor_running():
            self._append_log(tr("log_already_running_wait", self.lang), "warn")
            return
        # If this script is already open in a tab, run whatever is
        # currently in the editor — not the last-saved version on disk.
        # Otherwise the bound hotkey only works right after an explicit
        # save, and silently runs stale (or, for a brand-new script,
        # nonexistent) content the rest of the time.
        open_editor = self._find_open_tab(path)
        if open_editor is not None:
            text = open_editor.toPlainText()
        else:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    text = f.read()
            except OSError as e:
                self._log_error(f"Не удалось открыть привязанный скрипт: {e}")
                return
        if not text.strip():
            return
        try:
            ast = parse_program(text)
        except ParseError as e:
            self._log_error(f"Ошибка в привязанном скрипте '{os.path.basename(path)}': {e.message}")
            return

        name = os.path.basename(path)
        if isinstance(ast, RamProgram):
            state = self._bound_ram_state.get(path)
            if state is None or state["text"] != text:
                executor = RamExecutor(
                    on_log=lambda msg, level="info": self.bridge.log_signal.emit(msg, level),
                    on_error=lambda msg: self.bridge.error_signal.emit(msg),
                    on_ram_index=lambda i, t: self.bridge.ram_index_signal.emit(i, t),
                )
                executor.load(ast)
                state = {"text": text, "executor": executor}
                self._bound_ram_state[path] = state
            # Re-applied on every run, same reasoning as run_script() above.
            self._configure_executor(state["executor"], filename=name)
            self._append_log(tr("log_bound_script_start", self.lang).format(name=name), "success")
            state["executor"].run_next()
        else:
            self._configure_executor(self.executor, filename=name)
            self._append_log(tr("log_bound_script_start", self.lang).format(name=name), "success")
            self.executor.run(ast)

    def _all_ram_executors(self):
        result = []
        if hasattr(self, "file_tabs"):
            for i in range(self.file_tabs.count()):
                ed = self.file_tabs.widget(i)
                if getattr(ed, "ram_executor", None) is not None:
                    result.append(ed.ram_executor)
        result.extend(state["executor"] for state in self._bound_ram_state.values())
        return result

    def _any_executor_running(self):
        return self.executor.is_running() or any(ex.is_running() for ex in self._all_ram_executors())

    def _capture_coordinates(self):
        x, y = self._mouse_probe.position
        self.bridge.coords_signal.emit(int(x), int(y))

    def _on_coords_captured(self, x, y):
        QGuiApplication.clipboard().setText(f'"{x},{y}"')
        message = tr("coords_captured_log", self.lang).format(x=x, y=y)
        print(message)
        self._append_log(message, "info")

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._restore_from_tray()

    def _restore_from_tray(self):
        self.showNormal()
        self.activateWindow()

    def closeEvent(self, event):
        # Closing the window is a real exit — it releases the keyboard/
        # mouse hooks (via _finish_quit -> self.hotkeys.stop()) so a bound
        # combo (e.g. ALT+J) goes back to doing whatever it normally does
        # elsewhere in Windows the moment the window closes, not just
        # while the app happens to still be hidden in the tray. The tray
        # icon itself still lets Run/Stop be triggered without reopening
        # the window, and "Выход" there does the same real exit.
        event.ignore()
        self._finish_quit()

    def _has_unsaved_changes(self, editor):
        text = editor.toPlainText()
        if not text.strip():
            return False
        path = getattr(editor, "tab_path", None)
        if path is None:
            return True
        try:
            with open(path, "r", encoding="utf-8") as f:
                saved = f.read()
        except OSError:
            return True
        return text != saved

    def _confirm_discard_changes(self, on_confirm):
        """Async — on_confirm() runs only if the person actually confirms
        on the card. Nothing runs at all on Cancel."""
        card = ConfirmCard(
            tr("unsaved_changes_title", self.lang),
            tr("unsaved_changes_body", self.lang),
            tr("continue_label", self.lang), self.lang,
        )

        def _confirm():
            self.confirm_overlay.hide_overlay()
            on_confirm()

        card.confirmed.connect(_confirm)
        card.cancelled.connect(self.confirm_overlay.hide_overlay)
        self.confirm_overlay.set_content(card)
        self.confirm_overlay.show_overlay()

    def _finish_quit(self):
        self.executor.stop()
        self.hotkeys.stop()
        self._save_geometry()
        QApplication.instance().quit()

    # ------------------------------------------------------------------
    # Search (top search box) — plain substring, current tab only
    # ------------------------------------------------------------------
    def _on_search_text_changed(self, text):
        editor = self._current_editor()
        if editor is None:
            return
        editor.search_matches(text.strip())

    def _on_search_next(self):
        editor = self._current_editor()
        if editor is not None:
            editor.search_next()

    # ------------------------------------------------------------------
    # Run / Stop — no separate "confirm" step: write the code, press Run
    # (or the Run hotkey) and it parses + executes immediately. Parse
    # errors go straight to the Errors tab.
    # ------------------------------------------------------------------
    def run_script(self):
        editor = self._current_editor()
        if editor is None:
            return
        if self._any_executor_running():
            self._append_log(tr("log_already_running_wait", self.lang), "warn")
            return

        text = editor.toPlainText()
        if not text.strip():
            # An empty script isn't a mistake worth flagging as an error
            # — most commonly it's just a brand-new, not-yet-written tab.
            return
        self.error_view.clear()
        try:
            ast = parse_program(text)
        except ParseError as e:
            # Already looking at "Ошибки" when this error hits (e.g.
            # pressing Запустить again right after a previous failure) —
            # nothing new to flag, so skip the unread dot. It's only for
            # a jump the user didn't already see coming: from "Консоль"
            # over to "Ошибки".
            already_on_errors = self.console_stack.currentIndex() == 1
            self._render_compile_error(e, text.splitlines())
            self._show_console_view(1, mark_read=already_on_errors)
            return

        if isinstance(ast, RamProgram):
            is_new = editor.ram_executor is None or editor.ram_source != text
            if is_new:
                executor = RamExecutor(
                    on_log=lambda msg, level="info": self.bridge.log_signal.emit(msg, level),
                    on_error=lambda msg: self.bridge.error_signal.emit(msg),
                    on_ram_index=lambda i, t: self.bridge.ram_index_signal.emit(i, t),
                )
                executor.load(ast)
                editor.ram_executor = executor
                editor.ram_source = text
            # Re-applied on every run, not just when the executor is first
            # created — otherwise a mouse/click-speed change made after the
            # script's first run in this editor session never takes effect,
            # since run_next() below would keep reusing the stale values.
            click_gap, action_gap = self._configure_executor(editor.ram_executor)
            if is_new:
                seconds = estimate_seconds(ast, click_gap, action_gap)
                self._append_log(f"{tr('estimated_time', self.lang)}: {format_duration(seconds)}", "info")
            editor.ram_executor.run_next()
        else:
            click_gap, action_gap = self._configure_executor(self.executor)
            seconds = estimate_seconds(ast, click_gap, action_gap)
            self._append_log(f"{tr('estimated_time', self.lang)}: {format_duration(seconds)}", "info")
            self.executor.run(ast)

    def stop_script(self):
        self.executor.stop()
        for i in range(self.file_tabs.count()):
            ed = self.file_tabs.widget(i)
            executor = getattr(ed, "ram_executor", None)
            if executor is not None and executor.is_running():
                executor.stop()
                self._append_log(tr("log_ram_blocks_stopped", self.lang), "warn")
        for state in self._bound_ram_state.values():
            if state["executor"].is_running():
                state["executor"].stop()
                self._append_log(tr("log_bound_ram_stopped", self.lang), "warn")

    def _err_chip_format(self):
        """The filled red 'ERR' chip used everywhere an error is shown, so
        a runtime error, a compile error and a bound-script error all read
        as the same kind of thing."""
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#ffffff"))
        fmt.setBackground(QColor("#ef4444"))
        fmt.setFontWeight(QFont.Bold)
        return fmt

    def _register_error(self):
        self._unread_errors += 1
        self._update_console_badge()
        self._update_status_bar()

    def _log_error(self, message):
        """Write an error straight to the Errors tab (and the on-disk
        session log) — errors never appear in the Console tab, so Console
        stays reserved for what's actually worth skimming at a glance
        (run status, timing, warnings)."""
        self.logger.log(message, "error")
        cursor = self.error_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        if not self.error_view.document().isEmpty():
            cursor.insertBlock()
        cursor.insertText(" ERR ", self._err_chip_format())
        msg_fmt = QTextCharFormat()
        msg_fmt.setForeground(QColor("#f87171"))
        msg_fmt.setFontWeight(QFont.Bold)
        cursor.insertText(f" {message}", msg_fmt)
        self.error_view.setTextCursor(cursor)
        self.error_view.moveCursor(QTextCursor.End)
        self._register_error()

    def _on_run_error(self, msg):
        self._log_error(msg)

    def _render_compile_error(self, e, source_lines):
        """Render a ParseError into the Errors tab as a small red
        breakdown (header / message / hint / offending line + caret)
        instead of one flat block of text, so the parts that matter —
        where it happened, why, and how to fix it — are visually distinct
        at a glance."""
        self.logger.log(f"Ошибка компиляции: {e.message}", "error")
        self.error_view.clear()
        cursor = self.error_view.textCursor()

        cursor.insertText(" ERR ", self._err_chip_format())
        header_fmt = QTextCharFormat()
        header_fmt.setForeground(QColor("#f87171"))
        header_fmt.setFontWeight(QFont.Bold)
        cursor.insertText(f" Ошибка в строке {e.line}, позиция {e.col}\n", header_fmt)

        msg_fmt = QTextCharFormat()
        msg_fmt.setForeground(QColor("#f87171"))
        cursor.insertText(e.message, msg_fmt)

        if source_lines and 0 <= e.line - 1 < len(source_lines):
            dim_fmt = QTextCharFormat()
            dim_fmt.setForeground(QColor("#6b6d73"))
            cursor.insertText("\n\n", dim_fmt)
            code_fmt = QTextCharFormat()
            code_fmt.setForeground(QColor("#c7c8cc"))
            cursor.insertText(f"  {source_lines[e.line - 1]}", code_fmt)
            caret_fmt = QTextCharFormat()
            caret_fmt.setForeground(QColor("#f87171"))
            caret_fmt.setFontWeight(QFont.Bold)
            cursor.insertText("\n  " + " " * (e.col - 1) + "^", caret_fmt)

        self.error_view.setTextCursor(cursor)
        self._register_error()

    # ------------------------------------------------------------------
    # Per-script settings
    # ------------------------------------------------------------------
    def _current_script_path(self):
        """Return the full path of the script in the currently visible tab,
        or None when there is no tab or it was never saved."""
        editor = self._current_editor()
        if editor is None:
            return None
        return getattr(editor, "tab_path", None)

    def _current_script_filename(self):
        path = self._current_script_path()
        return os.path.basename(path) if path else None

    def _open_script_settings(self):
        filename = self._current_script_filename()
        if not filename:
            self._append_log(tr("script_settings_no_path", self.lang), "warn")
            return
        self._script_settings_card = ScriptSettingsCard(
            filename, self.script_settings_manager, lang=self.lang,
            reserved_hotkeys_provider=self._reserved_hotkeys,
            script_registry=self.script_registry)
        self._script_settings_card.settings_changed.connect(
            self._on_script_settings_saved)
        self._script_settings_card.close_requested.connect(
            self.script_settings_overlay.hide_overlay)
        self.script_settings_overlay.set_content(self._script_settings_card)
        self.script_settings_overlay.show_overlay()

    def _on_script_binding_deleted(self):
        """A script (and its binding, if any) was just deleted via the
        Scripts page — that went through its own ScriptRegistry() instance,
        so reload ours before re-registering, same reasoning as
        _on_script_settings_saved above."""
        self.script_registry.load()
        self._apply_hotkeys()

    def _on_script_settings_saved(self):
        # Fires on every field change now (the card auto-saves, no more
        # Save button) — the card itself stays open; closing it is just
        # clicking outside, on the ModalOverlay's scrim. The card can
        # assign/change/clear the script's hotkey, so make sure the live
        # global-hotkey registration and the scripts list badge both pick
        # up the change immediately.
        self._apply_hotkeys()
        if hasattr(self, "scripts_page"):
            self.scripts_page.refresh()

    def _on_ram_index(self, current, total):
        self._append_log(tr("ram_progress", self.lang).format(current=current, total=total), "info")

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    def _append_log(self, message, level="info"):
        """Console tab only — info/success/warn. Errors are never routed
        here; they always go through _log_error / _render_compile_error
        straight to the Errors tab, so Console stays a clean feed of what's
        actually worth skimming (run status, timing, warnings)."""
        self.logger.log(message, level)
        stamp = time.strftime("%H:%M:%S")
        tag, tag_fg, tag_bg, msg_color = LEVEL_STYLE.get(level, LEVEL_STYLE["info"])

        cursor = self.log_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        if not self.log_view.document().isEmpty():
            cursor.insertBlock()

        dim_fmt = QTextCharFormat()
        dim_fmt.setForeground(QColor("#6b6d73"))
        cursor.insertText(f"{stamp}  ", dim_fmt)

        # The tag is rendered as a small filled chip (background + padding
        # spaces baked into the run) rather than plain colored text, so
        # severity still scans as "louder or quieter" at a glance even in
        # grayscale.
        tag_fmt = QTextCharFormat()
        tag_fmt.setForeground(QColor(tag_fg))
        tag_fmt.setBackground(QColor(tag_bg))
        tag_fmt.setFontWeight(QFont.Bold)
        cursor.insertText(f" {tag:<4} ", tag_fmt)
        cursor.insertText(" ", dim_fmt)

        msg_fmt = QTextCharFormat()
        msg_fmt.setForeground(QColor(msg_color))
        cursor.insertText(message, msg_fmt)

        self.log_view.setTextCursor(cursor)
        self.log_view.moveCursor(QTextCursor.End)
        self.log_view.ensureCursorVisible()

    # ------------------------------------------------------------------
    # File operations
    # ------------------------------------------------------------------
    def save_file(self, force_dialog=False):
        editor = self._current_editor()
        if editor is None:
            return
        path = None if force_dialog else getattr(editor, "tab_path", None)
        if not path:
            path, _ = QFileDialog.getSaveFileName(
                self, tr("save_dialog_title", self.lang), SCRIPTS_DIR,
                filter="MacroStudio (*.ms);;Все файлы (*)",
            )
            if not path:
                return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(editor.toPlainText())
            editor.tab_path = path
            idx = self.file_tabs.indexOf(editor)
            self.file_tabs.setTabText(idx, os.path.basename(path))
            self._append_log(f"{tr('saved_to', self.lang)}: {os.path.basename(path)}", "success")
            if self.stack.currentWidget() is self.scripts_page:
                self.scripts_page.refresh()
        except OSError as e:
            QMessageBox.critical(self, tr("save_error_title", self.lang), str(e))

    def new_script(self):
        self.new_script_card.reset()
        self.new_script_overlay.show_overlay()

    def _on_new_script_confirmed(self, name):
        # NewScriptCard already rejected names containing spaces — this
        # only handles what it can't know about: the filesystem.
        safe_name = "".join(c for c in name if c not in '\\/:*?"<>|').strip() or tr("untitled_script", self.lang)
        if " " in safe_name:
            self.new_script_card.show_error(tr("new_script_name_no_spaces", self.lang))
            return

        path = os.path.join(SCRIPTS_DIR, f"{safe_name}.ms")
        if os.path.exists(path):
            self.new_script_card.show_error(tr("script_name_taken", self.lang).format(name=safe_name))
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("")
        except OSError as e:
            self.new_script_card.show_error(str(e))
            return

        self.new_script_overlay.hide_overlay()
        self._add_tab(path=path, text="")
        self._append_log(f"{tr('new_script_status', self.lang)} ({safe_name})", "info")

    # ------------------------------------------------------------------
    # Motion settings: mouse-glide speed + unified action (click/key) gap
    # + per-script execution speed (delay auto-inserted between actions)
    # — every script has its own values for all three (no global default
    # to fall back to, and no on/off switch gating them: see
    # ScriptSettingsCard).
    # ------------------------------------------------------------------
    def _motion_for(self, filename):
        """(move_seconds, click_gap_seconds) for `filename`, from that
        script's own settings (falls back to sensible defaults for a
        script that has never had its settings saved)."""
        move_seconds = mouse_speed_level_to_seconds(
            self.script_settings_manager.get(filename, "mouse_speed_level", MOUSE_SPEED_MAX_LEVEL))
        click_gap = click_gap_to_seconds(
            self.script_settings_manager.get(filename, "click_gap_value", 10),
            self.script_settings_manager.get(filename, "click_gap_unit", "ms"))
        return move_seconds, click_gap

    def _action_gap_for(self, filename):
        """"Скорость выполнения" for `filename` as a seconds delay, from
        that script's own per-script setting."""
        level = self.script_settings_manager.get(filename, "exec_speed_level", EXEC_SPEED_DEFAULT_LEVEL)
        return exec_speed_level_to_seconds(level)

    def _configure_executor(self, executor, filename=None):
        """Apply move-speed + action-speed + execution-speed + failsafe
        settings to a single executor instance, from the given script's
        own settings. Returns (click_gap_seconds, action_gap_seconds) so
        callers can reuse them for a matching time estimate."""
        if filename is None:
            path = self._current_script_path()
            filename = os.path.basename(path) if path else None
        move_seconds, click_gap = self._motion_for(filename)
        action_gap = self._action_gap_for(filename)
        executor.set_move_duration(move_seconds)
        executor.set_click_gap(click_gap)
        executor.set_action_gap(action_gap)
        executor.set_failsafe_enabled(
            self.script_settings_manager.get(filename, "failsafe_enabled", True))
        executor.set_lang(self.lang)
        return click_gap, action_gap

    def _apply_motion_settings(self):
        self._configure_executor(self.executor)
        for executor in self._all_ram_executors():
            self._configure_executor(executor)

    def _on_settings_reset(self):
        """'Reset settings' promises everything goes back to defaults.
        The additional-binds toggle lives only as runtime state on this
        window (it isn't part of the persisted settings dict), so it has
        to be restored here explicitly or it would silently survive a
        reset."""
        self._script_bindings_enabled = False

    def _open_settings(self):
        self.settings_page.refresh()
        self._navigate(PAGE_SETTINGS)

    def _on_settings_saved(self):
        """Everything the Settings page just wrote to disk gets applied
        to the running app immediately — no need to leave the page."""
        self.script_registry.load()
        self._apply_hotkeys()
        if self.stack.currentWidget() is self.scripts_page:
            self.scripts_page.refresh()
        self._apply_motion_settings()
        # Re-applying the global stylesheet (inside apply_theme) resets
        # every widget's font to the stylesheet default — including
        # already-open editor tabs — so it must run BEFORE we reassert
        # the chosen editor font size below, never after.
        self.apply_theme()
        for i in range(self.file_tabs.count()):
            self.file_tabs.widget(i).set_font_size(self.settings.get("font_size", 13))
        self.help_page.refresh_scale()
        self._sync_run_stop_width()

    def _open_help(self):
        self._navigate(PAGE_HELP)

    def _preview_language(self, lang):
        self.lang = lang
        self.retranslate_ui()

    def apply_theme(self):
        """Re-apply the stylesheet at the current interface scale, and
        re-apply every scaled widget dimension along with it.

        Both halves matter and both have to happen here: the stylesheet
        carries the text/padding/radius sizes, while scaling.set_scale
        carries the fixed widget/icon sizes set from Python. Scaling only
        one of them is what used to leave big text inside small buttons."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base_dir, "resources", "style.qss")
        try:
            with open(path, "r", encoding="utf-8") as f:
                qss = f.read()
        except OSError:
            return
        scaling.set_scale(self.settings.get("interface_scale", scaling.SCALE_DEFAULT))
        QApplication.instance().setStyleSheet(scaling.scale_qss(qss))
        # Run/Stop share a width derived from their own sizeHint, which
        # only settles after the new stylesheet and icon sizes land.
        self._sync_run_stop_width()

    def retranslate_ui(self):
        self.nav_home.setText(tr("nav_home", self.lang))
        self.nav_scripts.setText(tr("nav_scripts", self.lang))
        self.nav_new.setText(tr("nav_new_script", self.lang))
        self.nav_settings.setText(tr("settings", self.lang))
        self.nav_help.setText(tr("nav_help", self.lang))
        self.search_box.setPlaceholderText(tr("search_placeholder", self.lang))
        self.run_btn.setText(tr("run", self.lang))
        self.stop_btn.setText(tr("stop", self.lang))
        self._sync_run_stop_width()
        self.home_title.setText(tr("home_title", self.lang))
        self.home_subtitle.setText(tr("home_subtitle", self.lang))
        self.home_card_open.set_texts(tr("home_card_open_title", self.lang), tr("home_card_open_desc", self.lang))
        self.home_card_new.set_texts(tr("home_card_new_title", self.lang), tr("home_card_new_desc", self.lang))
        self.home_card_settings.set_texts(tr("home_card_settings_title", self.lang), tr("home_card_settings_desc", self.lang))
        self.scripts_page.retranslate(self.lang)
        self.console_btn.setText(tr("console_tab", self.lang))
        self.errors_btn.setText(tr("errors_tab", self.lang))
        self.clear_console_btn.setText(tr("clear_console_btn", self.lang))
        self.clear_console_btn.setToolTip(tr("clear_console_tooltip", self.lang))
        self.status_encoding_label.setText(tr("status_encoding", self.lang))
        self.status_filetype_label.setText(tr("status_filetype", self.lang))
        self._update_status_bar()
        self._update_binds_indicator()
        self.tray_open_action.setText(tr("tray_open", self.lang))
        self.tray_run_action.setText(tr("tray_run", self.lang))
        self.tray_stop_action.setText(tr("tray_stop", self.lang))
        self.tray_quit_action.setText(tr("tray_quit", self.lang))
        self.help_page.retranslate(self.lang)
        self.new_script_card.retranslate(self.lang)
        if hasattr(self, "script_settings_btn"):
            self.script_settings_btn.setToolTip(
                tr("script_settings_tooltip", self.lang))

    # ------------------------------------------------------------------
    # Geometry persistence
    # ------------------------------------------------------------------
    def _save_geometry(self):
        geo = self.saveGeometry()
        self.settings.set("window_geometry", bytes(geo).hex())

    def _restore_geometry(self):
        hexgeo = self.settings.get("window_geometry")
        if hexgeo:
            try:
                self.restoreGeometry(bytes.fromhex(hexgeo))
            except Exception:
                pass
        for i in range(self.file_tabs.count()):
            self.file_tabs.widget(i).set_font_size(self.settings.get("font_size", 13))
