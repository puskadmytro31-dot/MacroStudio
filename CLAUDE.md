# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

MacroStudio — a Windows desktop app (Python + PySide6) with its own scripting
language (compiler + interpreter) for automating keyboard/mouse input via
`pynput`. Not a web app, no backend/frontend split — it's a single-process
GUI application with a hand-rolled language pipeline underneath.

## Commands

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py                 # run the app
pytest tests/ -v                # run all tests
pytest tests/test_language.py -v -k test_hold   # run a single test
```

Build a standalone exe:

```bat
pyinstaller --noconfirm --windowed --onefile --noupx --name MacroStudio --add-data "resources;resources" main.py
```
Output: `dist\MacroStudio.exe` (no installer, runs directly). `--noupx` is
required, not optional — UPX-compressed sections are one of the biggest
antivirus heuristic triggers for PyInstaller onefile builds (packed +
self-extracting-to-temp + a `pynput`-based global keyboard/mouse hook reads a
lot like a keylogger to signature scanners, even though it's none of the
above). Skipping `--noupx` will noticeably increase false-positive rate on
Defender/most AV engines.

Requires Python 3.10+ on Windows — `core/winapi.py` and the input blocker use
Windows-specific APIs, so this doesn't run cross-platform.

## Architecture

### The scripting language pipeline (`core/`)

Scripts (`.ms` files) go through a classic compiler pipeline, entirely
hand-written, no parser generator:

```
lexer.py  →  parser.py  →  AST  →  executor.py (run)
                                 →  estimator.py (compute duration, no run)
                                 →  dryrun.py (human-readable description, no run)
```

- **`parser.py`** is the source of truth for grammar — its module docstring
  has the full informal grammar. AST node types (`Command`, `Wait`, `Move`,
  `Text`, `NoOp`, `Seq`, `Par`, `Repeat`, `RamProgram`) are dataclasses
  consumed by all three downstream stages (executor/estimator/dryrun), so a
  new AST node needs handling added in all three, not just the executor.
- **`Par`** (from `together { }`) runs children in parallel threads with
  specific timing rules — a `tap` centers itself inside the longest sibling
  `hold` rather than starting immediately. This logic is duplicated in
  `executor.py` (actual execution) and `estimator.py` (duration math) —
  keep them in sync when changing timing behavior. See
  `tests/test_together_scheduling.py`.
- **`Repeat`** implements `paff("x"*10)` — variables (`row`) are a pure
  declaration-time construct; nesting a variable inside another variable is
  a parse error by design (no recursive expansion).
- An automatic 0.01s gap (`TAP_GAP` in `timing.py`) is inserted between
  consecutive sequential commands (not inside `together`) to avoid dropped
  inputs — this is baked into both execution and estimation, so scripts
  never need an explicit `wait 0.01s`.
- Smart quotes and non-breaking spaces are normalized before lexing (they
  arrive silently from clipboard-pasted text and otherwise break coordinate
  parsing).
- `script_registry.py` manages per-script hotkey bindings, independent of
  the global run/stop/capture hotkeys in `hotkeys.py`.

### GUI (`gui/`)

PySide6 widgets, dark theme only (`resources/style.qss`), styled with the
`Fusion` app style specifically — Windows' native styles ignore QSS rules
for checkboxes/sliders and fall back to OS theming (see the comment in
`main.py::main`). Always set style by name (`app.setStyle("Fusion")`) after
`QApplication` is constructed, not via a bare `QStyleFactory.create(...)`
temporary — PySide6 doesn't keep unassigned temporaries alive, which can
crash inside `Qt6Widgets.dll` on first widget creation.

- `main_window.py` owns the run/stop/confirm lifecycle: editing a script
  after confirming it (via the **→** button) resets its "active" state, and
  the bound hotkey always launches whatever was last confirmed, not
  whatever's currently in the editor.
- `editor.py` + `highlighter.py` are the code editor (line numbers,
  autocomplete, regex-based syntax highlighting — highlighter is optimized
  for perf, be careful adding patterns).
- `overlay.py` is used for in-window modal-style prompts instead of
  separate dialog windows — prefer it over `QDialog` for consistency.
- `i18n.py` (in `core/`) drives all UI strings across 8 languages; language
  switching is applied live to already-open windows, not just on restart.

### User data (outside the repo)

```
%USERPROFILE%\.macrostudio\
├── settings.json              # filtered against DEFAULT_SETTINGS on load —
│                               #   unknown/removed keys are dropped, not preserved
├── scripts\*.ms + _bindings.json
├── backups\
└── logs\
```
`SettingsManager.load()` intentionally drops any saved key not present in
`DEFAULT_SETTINGS` — this is how stale settings from removed features get
cleaned up; don't "fix" this by merging unknown keys back in.

### Tests (`tests/`)

Widget tests need a live `QApplication`; `conftest.py` provides a
session-scoped `qapp` fixture using the offscreen Qt platform plugin
(`QT_QPA_PLATFORM=offscreen`) so tests run without a display. Only one
`QApplication` is allowed per process — always go through the `qapp`
fixture rather than constructing one directly in a test.
