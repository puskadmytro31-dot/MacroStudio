"""
Lexer for the MacroStudio v3 scripting language.

Tokens:
    IDENT    -> keywords (hold, tap, wait, move, at, together, ram1,
                ram2, paff, row, text, auto) and key/button names (W,
                SPACE, LMB, F12, ...). Case-insensitive — always
                upper-cased.
    NUMBER   -> integer or float
    STRING   -> "..." (coordinates or a row name)
    LBRACE / RBRACE   '{' '}'
    LPAREN / RPAREN   '(' ')'
    STAR     '*'   repeat operator (inside paff(...))
    EQUALS   '='   row name/value separator
    SEMICOLON ';'  optional statement separator inside together { }
    COMMA    ','   separates characters inside text(...)
    EOF

'#' starts a comment that runs to the end of the line.
"""

from dataclasses import dataclass


class LexError(Exception):
    def __init__(self, message: str, pos: int, line: int, col: int):
        super().__init__(message)
        self.message = message
        self.pos = pos
        self.line = line
        self.col = col


@dataclass
class Token:
    kind: str
    value: str
    pos: int
    line: int
    col: int

    def __repr__(self):
        return f"Token({self.kind!r}, {self.value!r}, line={self.line}, col={self.col})"


_SINGLE_CHAR_TOKENS = {
    "(": "LPAREN", ")": "RPAREN",
    "{": "LBRACE", "}": "RBRACE",
    "*": "STAR", "=": "EQUALS",
    ";": "SEMICOLON", ",": "COMMA",
}

# Punctuation keys that exist on a real keyboard and don't collide with
# any reserved language token above — these are tokenized as plain IDENT
# key names (just like a letter or digit), so every code path that
# already accepts "any key name" (hold, tap, together, text, row/paff)
# automatically supports them too, with no special-casing needed.
_SYMBOL_KEY_CHARS = set("/.-'`[]\\")


class Lexer:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.length = len(text)

    def _advance(self, n=1):
        for _ in range(n):
            if self.pos < self.length:
                if self.text[self.pos] == "\n":
                    self.line += 1
                    self.col = 1
                else:
                    self.col += 1
                self.pos += 1

    def _peek(self):
        return self.text[self.pos] if self.pos < self.length else ""

    def tokenize(self):
        tokens = []
        while self.pos < self.length:
            ch = self._peek()

            # Plain whitespace, plus a handful of invisible Unicode
            # space-like characters that are easy to introduce by
            # accident (copy-paste from messengers/notes apps, phone
            # keyboards with autocorrect) and would otherwise raise a
            # confusing "unknown symbol" error far from the real cause.
            if ch in " \t\r\n\u00a0\u200b\u2009\ufeff":
                self._advance()
                continue

            if ch == "#":
                while self.pos < self.length and self._peek() != "\n":
                    self._advance()
                continue

            start_pos, start_line, start_col = self.pos, self.line, self.col

            if ch in _SINGLE_CHAR_TOKENS:
                tokens.append(Token(_SINGLE_CHAR_TOKENS[ch], ch, start_pos, start_line, start_col))
                self._advance()
                continue

            if ch == '"':
                value = self._read_string()
                tokens.append(Token("STRING", value, start_pos, start_line, start_col))
                continue

            if ch.isdigit() or ch == ".":
                num = self._read_number()
                tokens.append(Token("NUMBER", num, start_pos, start_line, start_col))
                continue

            if ch.isalpha() or ch == "_":
                ident = self._read_ident()
                tokens.append(Token("IDENT", ident.upper(), start_pos, start_line, start_col))
                continue

            if ch in _SYMBOL_KEY_CHARS:
                tokens.append(Token("IDENT", ch, start_pos, start_line, start_col))
                self._advance()
                continue

            raise LexError(f"Неизвестный символ '{ch}'", start_pos, start_line, start_col)

        tokens.append(Token("EOF", "", self.pos, self.line, self.col))
        return tokens

    def _read_number(self):
        start = self.pos
        seen_dot = False
        while self.pos < self.length:
            c = self._peek()
            if c.isdigit():
                self._advance()
            elif c == "." and not seen_dot:
                seen_dot = True
                self._advance()
            else:
                break
        return self.text[start:self.pos]

    def _read_ident(self):
        start = self.pos
        while self.pos < self.length and (self._peek().isalnum() or self._peek() == "_"):
            self._advance()
        return self.text[start:self.pos]

    def _read_string(self):
        start_line, start_col = self.line, self.col
        self._advance()
        start = self.pos
        while self.pos < self.length and self._peek() != '"':
            self._advance()
        if self.pos >= self.length:
            raise LexError("Не найдена закрывающая кавычка '\"'.", start, start_line, start_col)
        value = self.text[start:self.pos]
        self._advance()
        return value
