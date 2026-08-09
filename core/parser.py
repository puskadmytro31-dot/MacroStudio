r"""
Parser for the MacroStudio v3 scripting language — a single, unified
language.

Grammar (informal):

    program    := (statement | row_def | ram_def)*

    statement  := hold_stmt | tap_stmt | wait_stmt | move_stmt
                | together_stmt | text_stmt | paff_stmt

    hold_stmt  := 'hold' KEY NUMBER 's'? ('at' STRING)?
    tap_stmt   := 'tap'  KEY (NUMBER | 'auto' NUMBER 's'?) ('at' STRING)?
    wait_stmt  := 'wait' NUMBER 's'?
    move_stmt  := 'move' STRING
    together_stmt := 'together' '{' statement (';'? statement)* '}'
    text_stmt  := 'text' '(' IDENT (',' IDENT)* ')'
    paff_stmt  := 'paff' '(' paff_expr ')'
    paff_expr  := paff_atom ('*' NUMBER)?
    paff_atom  := '(' paff_expr ')' | STRING | statement

    row_def    := 'row' <name tokens...> '=' row_body
    row_body   := statement*   (rest of the line, no braces)
                | '{' statement* '}'   (may span multiple lines)
    ram_def    := IDENT(matches RAM\d+) '{' (statement | row_def)* '}'

KEY is any key/button name (a plain word) or a single digit 0-9, or a
symbol key (/ . - ' ` [ ] \). 'auto' (tap KEY auto Ns) is only allowed
for LMB/RMB — it taps as fast as possible for the given duration instead
of a fixed number of presses.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional


class ParseError(Exception):
    def __init__(self, message: str, line: int, col: int, suggestion: str = ""):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col
        self.suggestion = suggestion


# ---------------------------------------------------------------------------
# AST nodes
# ---------------------------------------------------------------------------

@dataclass
class Command:
    """A single key/button action.
    mode: 'hold' (hold down `amount` seconds) or 'tap' (press `amount`
    times, ~0.01s apart — or, if auto_seconds is set, tap as fast as
    possible for that many seconds instead of a fixed count. `auto` is
    only allowed for LMB/RMB)."""
    name: str
    mode: str
    amount: float
    coords: Optional[tuple] = None
    line: int = 0
    col: int = 0
    auto_seconds: Optional[float] = None


@dataclass
class Wait:
    duration: float
    line: int = 0
    col: int = 0


@dataclass
class Move:
    coords: tuple
    line: int = 0
    col: int = 0


@dataclass
class Text:
    chars: List[str] = field(default_factory=list)
    line: int = 0
    col: int = 0


@dataclass
class NoOp:
    pass


@dataclass
class Seq:
    items: List = field(default_factory=list)


@dataclass
class Par:
    items: List = field(default_factory=list)


@dataclass
class Repeat:
    node: object
    count: int
    gap: float = 0.0  # pause between iterations (not after the last one)


@dataclass
class RamProgram:
    """A script made of ram1 { }, ram2 { }, ... blocks. Not a single
    executable AST — MainWindow runs blocks[i] on the i-th press of Run,
    and resets to 0 whenever Stop is pressed."""
    blocks: List = field(default_factory=list)


def is_digit_key_name(text: str) -> bool:
    return len(text) == 1 and text.isdigit()


def parse_coords(raw: str, line: int, col: int):
    parts = raw.split(",")
    if len(parts) != 2:
        raise ParseError(
            f'Координаты должны быть в формате "x,y", получено: "{raw}".',
            line, col, 'Пример: "1200,650"',
        )
    try:
        x = float(parts[0].strip())
        y = float(parts[1].strip())
    except ValueError:
        raise ParseError(
            f'Координаты должны быть числами, получено: "{raw}".',
            line, col, 'Пример: "1200,650"',
        )
    return (x, y)


def collect_key_names(node) -> set:
    """Every key/button name touched by a node, recursively — including
    through Seq/Par/Repeat, so a `together` block can correctly detect a
    key collision even when it comes from a `row`/`paff` variable (whose
    body may itself be a whole sequence of commands), not just a bare
    Command written directly inside the block."""
    if isinstance(node, Command):
        return {node.name.upper()}
    if isinstance(node, (Seq, Par)):
        names = set()
        for child in node.items:
            names |= collect_key_names(child)
        return names
    if isinstance(node, Repeat):
        return collect_key_names(node.node)
    return set()


_RAM_RE = re.compile(r"^RAM(\d+)$")


class Parser:
    def __init__(self, tokens, rows=None):
        self.tokens = tokens
        self.idx = 0
        self.rows = rows if rows is not None else {}  # normalized name -> AST

    # -- token helpers ---------------------------------------------------
    def _cur(self):
        return self.tokens[self.idx]

    def _at(self, kind):
        return self._cur().kind == kind

    def _at_word(self, value):
        tok = self._cur()
        return tok.kind == "IDENT" and tok.value == value

    def _eat(self, kind, suggestion=""):
        tok = self._cur()
        if tok.kind != kind:
            raise ParseError(
                f"Ожидался {self._human(kind)}, но найдено '{tok.value or tok.kind}'.",
                tok.line, tok.col, suggestion,
            )
        self.idx += 1
        return tok

    def _eat_word(self, value, suggestion=""):
        tok = self._cur()
        if not (tok.kind == "IDENT" and tok.value == value):
            raise ParseError(
                f"Ожидалось '{value.lower()}', но найдено '{tok.value}'.",
                tok.line, tok.col, suggestion,
            )
        self.idx += 1
        return tok

    @staticmethod
    def _human(kind):
        names = {
            "LBRACE": "'{'", "RBRACE": "'}'", "LPAREN": "'('", "RPAREN": "')'",
            "NUMBER": "число", "IDENT": "слово", "STRING": "текст в кавычках",
            "EQUALS": "'='", "EOF": "конец скрипта",
        }
        return names.get(kind, kind)

    def _eat_number_same_line(self, ref_line, suggestion):
        """Like _eat('NUMBER', ...), but reports a clear, correctly
        positioned error immediately if the number is missing and the
        next token has already rolled onto a later line — instead of
        accidentally consuming a keyword from the next statement and
        reporting a confusing error further down the file."""
        tok = self._cur()
        if tok.kind != "NUMBER" or tok.line != ref_line:
            raise ParseError(
                "Пропущено число.", ref_line, self.tokens[self.idx - 1].col, suggestion,
            )
        self.idx += 1
        return tok

    # ------------------------------------------------------------------
    # Top level
    # ------------------------------------------------------------------
    def parse_program(self):
        ram_blocks = self._collect_rows_and_rams()

        if ram_blocks is not None:
            return RamProgram(ram_blocks)

        statements = []
        while not self._at("EOF"):
            if self._at_word("ROW"):
                self._skip_row_def()
                continue
            statements.append(self._statement())
        if not statements:
            raise ParseError("Скрипт пуст.", 1, 1)
        if len(statements) == 1:
            return statements[0]
        return Seq(statements)

    def _collect_rows_and_rams(self):
        """Scan top-level tokens once: register every `row` definition in
        self.rows, and detect whether the script is ram-block based. If
        ram blocks are found, fully parse and return them (a list of
        Seq/None per block); otherwise return None and leave `row`
        definitions registered for the normal pass to use."""
        i = 0
        n = len(self.tokens)
        ram_indices = {}  # number -> (start_idx_of_body, end_idx_exclusive)
        while i < n and self.tokens[i].kind != "EOF":
            tok = self.tokens[i]
            if tok.kind == "IDENT" and tok.value == "ROW":
                save = self.idx
                self.idx = i
                self._parse_row_def_into_rows()
                i = self.idx
                self.idx = save
                continue
            if tok.kind == "IDENT" and _RAM_RE.match(tok.value):
                brace = self.tokens[i + 1] if i + 1 < n else None
                if brace is None or brace.kind != "LBRACE":
                    raise ParseError(f"После '{tok.value.lower()}' ожидается '{{'.", tok.line, tok.col)
                depth = 1
                j = i + 2
                while depth > 0:
                    if j >= n or self.tokens[j].kind == "EOF":
                        raise ParseError("Не найдена закрывающая скобка '}'.", brace.line, brace.col)
                    if self.tokens[j].kind == "LBRACE":
                        depth += 1
                    elif self.tokens[j].kind == "RBRACE":
                        depth -= 1
                    j += 1
                num = int(_RAM_RE.match(tok.value).group(1))
                ram_indices[num] = (i + 2, j - 1)
                i = j
                continue
            i += 1

        if not ram_indices:
            return None

        max_n = max(ram_indices)
        blocks = []
        for k in range(1, max_n + 1):
            if k not in ram_indices:
                raise ParseError(f"Не найден блок ram{k} (блоки должны идти подряд: ram1, ram2, ...).", 1, 1)
            start, end = ram_indices[k]
            sub = Parser(self.tokens[start:end] + [self.tokens[-1]], rows=self.rows)
            statements = []
            while not sub._at("EOF"):
                if sub._at_word("ROW"):
                    sub._skip_row_def()
                    continue
                statements.append(sub._statement())
            if not statements:
                blocks.append(NoOp())
            elif len(statements) == 1:
                blocks.append(statements[0])
            else:
                blocks.append(Seq(statements))
        return blocks

    # ------------------------------------------------------------------
    # row NAME = <rest of line>
    # ------------------------------------------------------------------
    def _parse_row_def_into_rows(self):
        row_tok = self._eat_word("ROW")
        name_parts = []
        while not self._at("EQUALS") and not self._at("EOF"):
            if self.tokens[self.idx].line != row_tok.line:
                raise ParseError("После 'row' ожидается '=' на той же строке.", row_tok.line, row_tok.col,
                                  "Пример: row myaction = hold W 1s")
            name_parts.append(str(self._cur().value))
            self.idx += 1
        eq_tok = self._eat("EQUALS", "Пример: row myaction = hold W 1s")
        name = " ".join(name_parts).strip().lower()
        if not name:
            raise ParseError("У 'row' отсутствует имя.", row_tok.line, row_tok.col)

        body_tokens = self._read_row_body(eq_tok)

        for t in body_tokens:
            if t.kind == "IDENT" and t.value == "PAFF":
                raise ParseError(
                    f'Переменная "{name}" не может содержать другую переменную (paff внутри row).',
                    eq_tok.line, eq_tok.col,
                )

        if name in self.rows:
            raise ParseError(f'Переменная с именем "{name}" уже определена.', row_tok.line, row_tok.col)

        if not body_tokens:
            self.rows[name] = NoOp()
            return

        sub = Parser(body_tokens + [self.tokens[-1]], rows=self.rows)
        sub_statements = []
        while not sub._at("EOF"):
            sub_statements.append(sub._statement())
        if not sub_statements:
            self.rows[name] = NoOp()
        elif len(sub_statements) == 1:
            self.rows[name] = sub_statements[0]
        else:
            self.rows[name] = Seq(sub_statements)

    def _skip_row_def(self):
        self._eat_word("ROW")
        while not self._at("EQUALS") and not self._at("EOF"):
            self.idx += 1
        eq_tok = self._eat("EQUALS")
        self._read_row_body(eq_tok)

    def _read_row_body(self, eq_tok):
        """Consume and return the token(s) making up a row's body,
        advancing self.idx past them. Two forms are accepted:

          row name = hold W 1s          (rest of the line, no braces)
          row name = { hold W 1s }      (brace-delimited, may span
                                          multiple lines, like `together`
                                          and `ramN` blocks)

        Braces let a row body cover several statements/lines without
        every one of them having to fit on the `=` line."""
        if self._at("LBRACE"):
            brace = self._cur()
            depth = 1
            j = self.idx + 1
            n = len(self.tokens)
            while depth > 0:
                if j >= n or self.tokens[j].kind == "EOF":
                    raise ParseError("Не найдена закрывающая скобка '}'.", brace.line, brace.col)
                if self.tokens[j].kind == "LBRACE":
                    depth += 1
                elif self.tokens[j].kind == "RBRACE":
                    depth -= 1
                j += 1
            body_tokens = self.tokens[self.idx + 1:j - 1]
            self.idx = j
            return body_tokens

        body_start = self.idx
        while not self._at("EOF") and self._cur().line == eq_tok.line:
            self.idx += 1
        return self.tokens[body_start:self.idx]

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------
    def _statement(self):
        tok = self._cur()
        if tok.kind == "IDENT":
            handler = {
                "HOLD": lambda: self._action_stmt("hold"),
                "TAP": lambda: self._action_stmt("tap"),
                "WAIT": self._wait_stmt,
                "MOVE": self._move_stmt,
                "TOGETHER": self._together_stmt,
                "TEXT": self._text_stmt,
                "PAFF": self._paff_stmt,
            }.get(tok.value)
            if handler:
                return handler()
        raise ParseError(
            f"Неизвестная команда '{tok.value}'.", tok.line, tok.col,
            "Используйте: hold, tap, wait, move, together, text, paff.",
        )

    def _key_name_token(self, suggestion, ref_line=None):
        tok = self._cur()
        if ref_line is not None and tok.line != ref_line:
            raise ParseError("Пропущено название клавиши.", ref_line, self.tokens[self.idx - 1].col, suggestion)
        if tok.kind == "IDENT":
            self.idx += 1
            return tok
        if tok.kind == "NUMBER" and is_digit_key_name(tok.value):
            self.idx += 1
            return tok
        raise ParseError(f"Ожидалось название клавиши, но найдено '{tok.value}'.", tok.line, tok.col, suggestion)

    def _action_stmt(self, mode):
        verb = mode
        example = "hold W 20s" if mode == "hold" else "tap SPACE 20"
        action_tok = self._eat_word(verb.upper())
        name_tok = self._key_name_token(f"Укажите клавишу, например: {example}", ref_line=action_tok.line)

        if mode == "tap" and self._at_word("AUTO"):
            auto_tok = self._cur()
            if name_tok.value.upper() not in ("LMB", "RMB"):
                raise ParseError(
                    f"'auto' доступен только для LMB и RMB, не для '{name_tok.value}'.",
                    auto_tok.line, auto_tok.col, "Например: tap RMB auto 10s",
                )
            self.idx += 1
            dur_tok = self._eat_number_same_line(action_tok.line, "Укажите длительность, например: tap RMB auto 10s")
            try:
                auto_seconds = float(dur_tok.value)
            except ValueError:
                raise ParseError("Некорректное число.", dur_tok.line, dur_tok.col)
            if auto_seconds <= 0:
                raise ParseError("Длительность должна быть больше нуля.", dur_tok.line, dur_tok.col)
            if self._at("IDENT") and self._cur().value == "S":
                self.idx += 1
            coords = None
            if self._at_word("AT"):
                self.idx += 1
                str_tok = self._eat("STRING", f'После "at" укажите координаты, например: tap {name_tok.value} auto {auto_seconds:g}s at "1200,650"')
                coords = parse_coords(str_tok.value, str_tok.line, str_tok.col)
            return Command(name_tok.value, "tap", 0.0, coords, action_tok.line, action_tok.col, auto_seconds=auto_seconds)

        num_tok = self._eat_number_same_line(action_tok.line, f"Укажите число, например: {example}")
        try:
            amount = float(num_tok.value)
        except ValueError:
            raise ParseError("Некорректное число.", num_tok.line, num_tok.col)
        if mode == "hold" and self._at("IDENT") and self._cur().value == "S":
            self.idx += 1  # optional trailing "s" unit, e.g. "20s"
        if mode == "tap" and amount <= 0:
            raise ParseError("Количество нажатий должно быть больше нуля.", num_tok.line, num_tok.col)
        coords = None
        if self._at_word("AT"):
            self.idx += 1
            str_tok = self._eat("STRING", f'После "at" укажите координаты, например: {example} at "1200,650"')
            coords = parse_coords(str_tok.value, str_tok.line, str_tok.col)
        return Command(name_tok.value, mode, amount, coords, action_tok.line, action_tok.col)

    def _wait_stmt(self):
        wait_tok = self._eat_word("WAIT")
        dur_tok = self._eat_number_same_line(wait_tok.line, "Укажите длительность паузы, например: wait 1.5s")
        try:
            duration = float(dur_tok.value)
        except ValueError:
            raise ParseError("Некорректное число.", dur_tok.line, dur_tok.col)
        if self._at("IDENT") and self._cur().value == "S":
            self.idx += 1
        return Wait(duration, wait_tok.line, wait_tok.col)

    def _move_stmt(self):
        move_tok = self._eat_word("MOVE")
        str_tok = self._eat("STRING", 'Укажите координаты, например: move "1200,650"')
        coords = parse_coords(str_tok.value, str_tok.line, str_tok.col)
        return Move(coords, move_tok.line, move_tok.col)

    def _together_stmt(self):
        self._eat_word("TOGETHER")
        self._eat("LBRACE", "Ожидается '{' после together.")
        items = []
        seen_keys = set()
        while not self._at("RBRACE"):
            if self._at("EOF"):
                raise ParseError("Не найдена закрывающая скобка '}' для together.", 1, 1)
            if self._at("SEMICOLON"):
                self.idx += 1
                continue
            start_tok = self._cur()
            stmt = self._statement()
            # Recursive check: catches collisions even when a key comes
            # from inside a row/paff variable, not just a bare command
            # written directly in the block.
            stmt_keys = collect_key_names(stmt)
            overlap = stmt_keys & seen_keys
            if overlap:
                key = sorted(overlap)[0]
                raise ParseError(
                    f"Клавиша '{key}' уже используется в этом блоке together.",
                    start_tok.line, start_tok.col,
                    "Внутри together нельзя использовать одну клавишу дважды, даже через переменную (row/paff).",
                )
            seen_keys |= stmt_keys
            items.append(stmt)
            if self._at("SEMICOLON"):
                self.idx += 1
        self._eat("RBRACE")
        return Par(items)

    def _text_stmt(self):
        self._eat_word("TEXT")
        self._eat("LPAREN", 'После text ожидается "(", например: text(Т, е, к, с, т)')
        chars = []
        if not self._at("RPAREN"):
            chars.append(self._text_char())
            while self._at("COMMA"):
                self.idx += 1
                chars.append(self._text_char())
        self._eat("RPAREN", "Добавьте закрывающую скобку ')'.")
        return Text(chars)

    def _text_char(self):
        # Any valid key name works inside text(...): a single letter/digit
        # or symbol ('A', '5', '/'), or a named key ('SPACE', 'ENTER',
        # 'TAB'...) — the exact same rule used everywhere else a key name
        # is expected (hold, tap, together, at).
        tok = self._key_name_token(
            "Внутри text(...) укажите имя клавиши, например: text(H, e, l, l, o, SPACE, W)",
        )
        return tok.value

    def _paff_stmt(self):
        self._eat_word("PAFF")
        self._eat("LPAREN", 'После paff ожидается "(", например: paff("название")')
        node = self._paff_expr()
        self._eat("RPAREN", "Добавьте закрывающую скобку ')'.")
        return node

    def _paff_expr(self):
        node = self._paff_atom()
        if self._at("STAR"):
            self.idx += 1
            count_tok = self._eat("NUMBER", "После '*' укажите число повторов, например: paff(\"x\"*10)")
            try:
                count = int(float(count_tok.value))
            except ValueError:
                raise ParseError("Количество повторов должно быть целым числом.", count_tok.line, count_tok.col)
            if count <= 0:
                raise ParseError("Количество повторов должно быть больше нуля.", count_tok.line, count_tok.col)
            return Repeat(node, count, gap=0.01)
        return node

    def _paff_atom(self):
        if self._at("LPAREN"):
            self.idx += 1
            node = self._paff_expr()
            self._eat("RPAREN", "Добавьте закрывающую скобку ')'.")
            return node
        if self._at("STRING"):
            str_tok = self._eat("STRING")
            name = str_tok.value.strip().lower()
            if name not in self.rows:
                raise ParseError(
                    f'Переменная "{str_tok.value}" не найдена.', str_tok.line, str_tok.col,
                    f'Сначала объявите её: row {str_tok.value} = hold W 1s',
                )
            return self.rows[name]
        return self._statement()


_SMART_QUOTE_MAP = str.maketrans({
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
    "\u00ab": '"', "\u00bb": '"',
    "\u2018": "'", "\u2019": "'", "\u2032": "'", "\u2033": '"',
})


def parse_program(text: str):
    """Parse a full script from raw source text. Single entry point used
    by the whole app. Returns either an executable AST node (Seq,
    Command, Repeat, Par, ...) or a RamProgram (when the script defines
    ram1 { }, ram2 { }, ... blocks).

    Curly/smart quotes (often introduced silently by copy-pasting from
    messengers, notes apps, or phone keyboards with autocorrect) are
    normalized to plain straight quotes first — they look identical to
    the eye but would otherwise fail to open/close a coordinate string,
    producing a confusing error far from the real cause."""
    text = text.translate(_SMART_QUOTE_MAP)
    from .lexer import Lexer, LexError
    try:
        tokens = Lexer(text).tokenize()
    except LexError as e:
        raise ParseError(e.message, e.line, e.col)
    return Parser(tokens).parse_program()
