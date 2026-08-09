from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import (
    QColor, QPainter, QFont, QTextCursor, QFontMetricsF, QTextFormat,
)
from PySide6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit, QCompleter

from .highlighter import MacroHighlighter, KNOWN_KEYWORDS, LANGUAGE_KEYWORDS

AUTOCOMPLETE_WORDS = sorted(set(
    KNOWN_KEYWORDS
    + [w.upper() for w in LANGUAGE_KEYWORDS]
    + [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    + [str(d) for d in range(10)]
    + ["NUM" + str(d) for d in range(10)]
))

_LINE_NUMBER_BG, _LINE_NUMBER_FG = "#131416", "#6e7078"
_CURRENT_LINE_BG = "#1e1f22"
_POPUP_BG, _POPUP_FG, _POPUP_BORDER = "#1c1d20", "#f2f2f3", "#2c2d31"
_POPUP_SELECTION_BG, _POPUP_SELECTION_FG = "#2a2b2f", "#ffffff"
# Sublime-style find highlight, in grayscale: a soft translucent white
# wash for every match, and a solid, near-white "box" for the current one.
_SEARCH_MATCH_BG = QColor(255, 255, 255, 45)
_SEARCH_CURRENT_BG = QColor(255, 255, 255, 235)
_SEARCH_CURRENT_FG = QColor("#131416")


class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._search_matches = []
        self._search_index = -1
        self.setFont(QFont("Consolas", 13))
        self.line_number_area = LineNumberArea(self)
        self.highlighter = MacroHighlighter(self.document())
        self.document().setDefaultFont(self.font())
        self.line_number_area.setFont(self.font())

        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.cursorPositionChanged.connect(self.highlight_current_line)
        self.update_line_number_area_width(0)
        self.highlight_current_line()

        self.completer = QCompleter(AUTOCOMPLETE_WORDS, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setWidget(self)
        self.completer.setCompletionMode(QCompleter.PopupCompletion)
        self.completer.activated.connect(self.insert_completion)
        self.completer.popup().setStyleSheet(f"""
            QListView {{
                background-color: {_POPUP_BG};
                color: {_POPUP_FG};
                border: 1px solid {_POPUP_BORDER};
                border-radius: 10px;
                padding: 6px;
                outline: none;
                font-family: "Consolas", monospace;
            }}
            QListView::item {{ padding: 6px 12px; border-radius: 6px; margin: 1px 0; }}
            QListView::item:selected {{
                background-color: {_POPUP_SELECTION_BG};
                color: {_POPUP_SELECTION_FG};
            }}
        """)

        self.setTabChangesFocus(False)
        self.setObjectName("codeEditor")

    # -- plain-text search (top search box) -------------------------------
    def search_matches(self, needle):
        """Highlight every occurrence of `needle` (case-insensitive, plain
        substring — no regex) and return how many were found. Passing an
        empty string clears the highlight."""
        self._search_matches = []
        self._search_index = -1
        if not needle:
            self.highlight_current_line()
            return 0
        text = self.toPlainText()
        lower_text, lower_needle = text.lower(), needle.lower()
        start = 0
        while True:
            pos = lower_text.find(lower_needle, start)
            if pos == -1:
                break
            self._search_matches.append((pos, pos + len(needle)))
            start = pos + 1
        self._apply_search_selections()
        if self._search_matches:
            self._search_index = 0
            self._goto_current_match()
        return len(self._search_matches)

    def search_next(self):
        if not self._search_matches:
            return
        self._search_index = (self._search_index + 1) % len(self._search_matches)
        self._goto_current_match()

    def clear_search(self):
        self._search_matches = []
        self._search_index = -1
        self.highlight_current_line()

    def _goto_current_match(self):
        start, end = self._search_matches[self._search_index]
        tc = self.textCursor()
        tc.setPosition(start)
        tc.setPosition(end, QTextCursor.KeepAnchor)
        self.setTextCursor(tc)
        self.centerCursor()
        self._apply_search_selections()

    def _apply_search_selections(self):
        selections = []
        for i, (start, end) in enumerate(self._search_matches):
            sel = QTextEdit.ExtraSelection()
            is_current = i == self._search_index
            sel.format.setBackground(_SEARCH_CURRENT_BG if is_current else _SEARCH_MATCH_BG)
            if is_current:
                sel.format.setForeground(_SEARCH_CURRENT_FG)
            tc = self.textCursor()
            tc.setPosition(start)
            tc.setPosition(end, QTextCursor.KeepAnchor)
            sel.cursor = tc
            selections.append(sel)
        if not self.isReadOnly():
            line_sel = QTextEdit.ExtraSelection()
            line_sel.format.setBackground(QColor(_CURRENT_LINE_BG))
            line_sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            line_sel.cursor = self.textCursor()
            line_sel.cursor.clearSelection()
            selections.insert(0, line_sel)
        self.setExtraSelections(selections)

    def set_font_size(self, size):
        f = self.font()
        f.setPointSize(size)
        self.setFont(f)
        # QPlainTextEdit's own text is driven by the *document's* default
        # font, not the widget font — and the line-number gutter is a
        # separate child QWidget, so its effective font stays pinned to
        # the global stylesheet's `font-size: 13px` unless set here too.
        # Without both of these, the gutter's digits stop matching the
        # real line height as soon as the font size changes.
        self.document().setDefaultFont(f)
        self.line_number_area.setFont(f)
        self.update_line_number_area_width(0)
        self.line_number_area.update()
        self.viewport().update()

    # -- line numbers ----------------------------------------------------
    def line_number_area_width(self):
        digits = max(1, len(str(self.blockCount())))
        space = 8 + QFontMetricsF(self.font()).horizontalAdvance("9") * digits
        return int(space)

    def update_line_number_area_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def line_number_area_paint_event(self, event):
        painter = QPainter(self.line_number_area)
        painter.setFont(self.font())
        painter.fillRect(event.rect(), QColor(_LINE_NUMBER_BG))
        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        bottom = top + self.blockBoundingRect(block).height()
        painter.setPen(QColor(_LINE_NUMBER_FG))
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(0, int(top), self.line_number_area.width() - 6, self.fontMetrics().height(),
                                  Qt.AlignRight, str(block_number + 1))
            block = block.next()
            top = bottom
            bottom = top + self.blockBoundingRect(block).height()
            block_number += 1

    def highlight_current_line(self):
        if self._search_matches:
            self._apply_search_selections()
            return
        extra_selections = []
        if not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(QColor(_CURRENT_LINE_BG))
            sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            extra_selections.append(sel)
        self.setExtraSelections(extra_selections)

    # -- autocomplete ------------------------------------------------------
    def text_under_cursor(self):
        tc = self.textCursor()
        tc.select(QTextCursor.WordUnderCursor)
        return tc.selectedText()

    def insert_completion(self, completion):
        tc = self.textCursor()
        tc.select(QTextCursor.WordUnderCursor)
        tc.insertText(completion)
        self.setTextCursor(tc)

    def keyPressEvent(self, event):
        popup_visible = self.completer.popup().isVisible()

        if popup_visible and event.key() == Qt.Key_Tab:
            # Tab isn't one of the keys QCompleter auto-handles, so we take
            # the currently highlighted suggestion and insert it ourselves.
            index = self.completer.popup().currentIndex()
            completion = self.completer.completionModel().data(index) if index.isValid() else None
            if completion:
                self.insert_completion(completion)
            self.completer.popup().hide()
            return

        if popup_visible and event.key() == Qt.Key_Escape:
            self.completer.popup().hide()
            return

        # Enter/Return, Up/Down/PageUp/PageDown are handled automatically
        # by QCompleter itself (it was given this widget via setWidget),
        # so they just need to reach the base implementation normally.
        super().keyPressEvent(event)

        prefix = self.text_under_cursor()
        if len(prefix) >= 1 and prefix.isalpha():
            self.completer.setCompletionPrefix(prefix.upper())
            if self.completer.completionCount() > 0:
                self._show_completer_popup()
            else:
                self.completer.popup().hide()
        else:
            self.completer.popup().hide()

    def _show_completer_popup(self):
        """Position the suggestion list cleanly below the current text
        line — never overlapping it — with a sensible minimum size."""
        rect = self.cursorRect()
        popup = self.completer.popup()
        width = max(
            180,
            popup.sizeHintForColumn(0) + popup.verticalScrollBar().sizeHint().width() + 12,
        )
        rect.setWidth(width)
        rect.moveTop(rect.bottom() + 2)
        self.completer.complete(rect)
