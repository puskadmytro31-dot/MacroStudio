import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def load_stylesheet(app):
    qss_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "style.qss")
    try:
        with open(qss_path, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
    except OSError:
        pass


def main():
    # Local imports: keep the module importable (e.g. by tests) without
    # requiring Qt to already be on the path at import time.
    from PySide6.QtWidgets import QApplication
    from gui.main_window import MainWindow, make_icon
    from core.winapi import apply_dark_title_bar, set_app_user_model_id
    from core.single_instance import ensure_single_instance

    # Terminate whatever MacroStudio process (script or .exe) was left
    # running from a previous launch before doing anything else — two
    # copies fighting over the same global keyboard hook is what caused
    # severe lag/hangs before this existed. Must run before any
    # hook/window is created.
    ensure_single_instance()

    set_app_user_model_id("MacroStudio.App")

    app = QApplication(sys.argv)

    # Windows' native styles (windowsvista/windows11) largely ignore QSS
    # rules for QCheckBox/QSlider indicators and fall back to the OS theme
    # instead — this is what caused the dark native checkbox/toggle
    # backgrounds and the thick native slider groove. Fusion respects QSS
    # everywhere.
    #
    # Set it by NAME (app.setStyle("Fusion")) and only *after* QApplication
    # exists. The previous code called the static
    # QApplication.setStyle(QStyleFactory.create("Fusion")) before any
    # QApplication was constructed, with the QStyle object never assigned
    # to a Python variable — PySide6 isn't guaranteed to keep that kind of
    # bare temporary alive, so Qt could end up touching an already-freed
    # C++ object the first time it actually needed the style (typically
    # the moment the first widget is created), crashing inside
    # Qt6Widgets.dll with no catchable Python exception. The string
    # overload avoids all of this: Qt creates and owns the QStyle
    # internally, nothing is exposed to Python's garbage collector.
    app.setStyle("Fusion")

    app.setApplicationName("MacroStudio")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(make_icon())
    load_stylesheet(app)

    window = MainWindow()
    window.show()
    apply_dark_title_bar(window)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
