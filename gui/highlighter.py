from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont

# Key / button names — highlighted the same as everything else (plain
# bold accent, no italics, no special-casing).
KNOWN_KEYWORDS = [
    "LMB", "RMB", "MMB", "SPACE", "CTRL", "ALT", "SHIFT", "TAB",
    "ESC", "ENTER", "BACKSPACE", "DELETE", "INSERT", "HOME", "END",
    "PAGEUP", "PAGEDOWN", "UP", "DOWN", "LEFT", "RIGHT", "WIN",
] + [f"F{i}" for i in range(1, 25)]

# Language keywords — same visual treatment as key names (no italics,
# no font-style differences between word types).
LANGUAGE_KEYWORDS = ["hold", "tap", "wait", "move", "at", "together", "paff", "row", "text", "auto"]

# Strictly grayscale palette — no accent colors.
_ACCENT, _IDENT, _NUMBER, _DIM = "#ffffff", "#cfcfcf", "#9a9a9a", "#6e6e6e"


class MacroHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.rules = []
        self._build_rules()

    def _build_rules(self):
        def fmt(color, bold=False, italic=False):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Bold)
            if italic:
                f.setFontItalic(True)
            return f

        ident_fmt = fmt(_IDENT)
        number_fmt = fmt(_NUMBER)
        bracket_fmt = fmt(_DIM)
        string_fmt = fmt(_ACCENT)
        keyword_fmt = fmt(_ACCENT, bold=True)
        comment_fmt = fmt(_DIM, italic=True)

        # Combined into as few compiled patterns as possible (one
        # alternation instead of one QRegularExpression per keyword) —
        # highlightBlock runs on every edited line, so fewer passes per
        # line matters a lot for large scripts (thousands of lines).
        known_pattern = r"\b(?:" + "|".join(sorted(KNOWN_KEYWORDS, key=len, reverse=True)) + r")\b"
        lang_pattern = r"\b(?:" + "|".join(LANGUAGE_KEYWORDS) + r")\b"

        self.rules = [
            (QRegularExpression(r"\b[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*\b"), ident_fmt),
            (QRegularExpression(r"\b\d+\.?\d*\b"), number_fmt),
            (QRegularExpression(r"[(){}]"), bracket_fmt),
            (QRegularExpression(r'"[^"]*"'), string_fmt),
            (QRegularExpression(known_pattern), keyword_fmt),
            (QRegularExpression(lang_pattern, QRegularExpression.CaseInsensitiveOption), keyword_fmt),
            # Comments must be the last rule applied, so '#...' always wins
            # over keyword/number coloring for anything after the '#'.
            (QRegularExpression(r"#[^\n]*"), comment_fmt),
        ]

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)
