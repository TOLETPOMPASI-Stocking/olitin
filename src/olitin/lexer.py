"""Turn Olitin source into tokens.

Comments are removed here. `|` runs to the end of the line. `|>` runs until
the next `<`, and that span can sit in the middle of a line.
"""

from olitin.errors import OlitinError
from olitin.tokens import Token, TokenKind
from olitin.values import convert_number_raw, is_valid_number_suffix

_KEYWORDS = {
    "variable": TokenKind.VARIABLE,
    "const": TokenKind.CONST,
    "local": TokenKind.LOCAL,
    "global": TokenKind.GLOBAL,
    "void": TokenKind.VOID,
    "true": TokenKind.TRUE,
    "false": TokenKind.FALSE,
    "null": TokenKind.NULL,
    "and": TokenKind.AND,
    "or": TokenKind.OR,
    "not": TokenKind.NOT,
    "in": TokenKind.IN,
    "if": TokenKind.IF,
    "then": TokenKind.THEN,
    "else": TokenKind.ELSE,
    "elseif": TokenKind.ELSEIF,
    "end": TokenKind.END,
    "while": TokenKind.WHILE,
    "do": TokenKind.DO,
    "for": TokenKind.FOR,
    "repeat": TokenKind.REPEAT,
    "until": TokenKind.UNTIL,
    "function": TokenKind.FUNCTION,
    "delay": TokenKind.DELAY,
    "try": TokenKind.TRY,
    "catch": TokenKind.CATCH,
    "finally": TokenKind.FINALLY,
    "throw": TokenKind.THROW,
    "with": TokenKind.WITH,
    "as": TokenKind.AS,
    "return": TokenKind.RETURN,
    "selfReturn": TokenKind.SELF_RETURN,
    "break": TokenKind.BREAK,
    "continue": TokenKind.CONTINUE,
    "this": TokenKind.THIS,
    "class": TokenKind.CLASS,
    "extends": TokenKind.EXTENDS,
    "super": TokenKind.SUPER,
    "new": TokenKind.NEW,
    "struct": TokenKind.STRUCT,
    "enum": TokenKind.ENUM,
    "defer": TokenKind.DEFER,
    "switch": TokenKind.SWITCH,
    "case": TokenKind.CASE,
    "default": TokenKind.DEFAULT,
    "import": TokenKind.IMPORT,
    "pyimport": TokenKind.PYIMPORT,
    "from": TokenKind.FROM,
}

_TYPES = {
    "int": "int",
    "integer": "int",
    "str": "string",
    "string": "string",
    "bool": "bool",
    "boolean": "bool",
    "float": "float",
    "table": "table",
    "color": "color",
}

_ESCAPES = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "`": "`",
    "{": "{",
    "}": "}",
    "0": "\0",
}

_SINGLE_SYMBOLS = {
    "{": TokenKind.LBRACE,
    "}": TokenKind.RBRACE,
    "[": TokenKind.LBRACK,
    "]": TokenKind.RBRACK,
    "(": TokenKind.LPAREN,
    ")": TokenKind.RPAREN,
    ",": TokenKind.COMMA,
    ":": TokenKind.COLON,
    ";": TokenKind.SEMICOLON,
    "@": TokenKind.AT,
    "#": TokenKind.HASH,
}


class Lexer:
    def __init__(self, source: str, filename: str = "<stdin>", line: int = 1, column: int = 1):
        if source.startswith("\ufeff"):
            source = source[1:]
        self.source = source
        self.filename = filename
        self.length = len(source)
        self.index = 0
        self.line = line
        self.column = column
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        while not self._done():
            self._skip_space_and_comments()
            if self._done():
                break
            if self._peek() == "\n":
                line, column = self.line, self.column
                self._bump()
                self.tokens.append(Token(TokenKind.NEWLINE, None, line, column))
                continue
            self._read_token()
        self.tokens.append(Token(TokenKind.EOF, None, self.line, self.column))
        return self.tokens

    def _read_token(self) -> None:
        ch = self._peek()
        if ch in ("'", '"'):
            self._plain_string(ch)
            return
        if ch == "`":
            self._template()
            return
        if ch.isdigit() or (ch == "." and self._peek(1).isdigit()):
            self._number()
            return
        if self._is_ident_start(ch):
            self._identifier()
            return

        line, column = self.line, self.column

        if ch == "\\":
            if self._peek(1) == "/":
                self._bump()
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.ROOT_EQUAL, "\\/=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.ROOT, "\\/", line, column))
                return
            if self._peek(1) == "|":
                self._bump()
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.BIT_OR_EQUAL, "\\|=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.BIT_OR, "\\|", line, column))
                return
            raise OlitinError(f"unexpected character {ch!r}", line, column, self.filename)

        if ch == "&":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.BIT_AND_EQUAL, "&=", line, column))
            else:
                self.tokens.append(Token(TokenKind.BIT_AND, "&", line, column))
            return

        if ch == "^":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.BIT_XOR_EQUAL, "^=", line, column))
            else:
                self.tokens.append(Token(TokenKind.BIT_XOR, "^", line, column))
            return

        if ch == ".":
            if self._peek(1) == ".":
                self._bump()
                self._bump()
                self.tokens.append(Token(TokenKind.DOTDOT, "..", line, column))
                return
            self._bump()
            self.tokens.append(Token(TokenKind.DOT, ".", line, column))
            return

        if ch == "+":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.PLUS_EQUAL, "+=", line, column))
            else:
                self.tokens.append(Token(TokenKind.PLUS, "+", line, column))
            return

        if ch == "|":
            if self._peek(1) in ("?", "!"):
                self._situational_comment()
                return
            raise OlitinError(f"unexpected character {ch!r}", line, column, self.filename)

        if ch == "-":
            if self._peek(1) == "?" and self._peek(2) == "-":
                self._bump()
                self._bump()
                self._bump()
                self.tokens.append(Token(TokenKind.CHOICE, "-?-", line, column))
                return
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.MINUS_EQUAL, "-=", line, column))
            else:
                self.tokens.append(Token(TokenKind.MINUS, "-", line, column))
            return

        if ch == "*":
            self._bump()
            if self._peek() == "*":
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.STARSTAR_EQUAL, "**=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.STARSTAR, "**", line, column))
            elif self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.STAR_EQUAL, "*=", line, column))
            else:
                self.tokens.append(Token(TokenKind.STAR, "*", line, column))
            return

        if ch == "/":
            self._bump()
            if self._peek() == "/":
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.SLASHSLASH_EQUAL, "//=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.SLASHSLASH, "//", line, column))
            elif self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.SLASH_EQUAL, "/=", line, column))
            else:
                self.tokens.append(Token(TokenKind.SLASH, "/", line, column))
            return

        if ch == "%":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.PERCENT_EQUAL, "%=", line, column))
            else:
                self.tokens.append(Token(TokenKind.PERCENT, "%", line, column))
            return

        if ch == "=":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.EQEQ, "==", line, column))
            elif self._peek() == ">":
                self._bump()
                self.tokens.append(Token(TokenKind.ARROW, "=>", line, column))
            else:
                self.tokens.append(Token(TokenKind.EQUAL, "=", line, column))
            return

        if ch == "?":
            self._bump()
            nxt = self._peek()
            if nxt == "?":
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.QMARK_QMARK_EQUAL, "??=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.QMARK_QMARK, "??", line, column))
                return
            if nxt == ".":
                self._bump()
                self.tokens.append(Token(TokenKind.QMARK_DOT, "?.", line, column))
                return
            if nxt == "[":
                self._bump()
                self.tokens.append(Token(TokenKind.QMARK_LBRACK, "?[", line, column))
                return
            raise OlitinError(f"unexpected character {ch!r}", line, column, self.filename)

        if ch == "!":
            if self._peek(1) == "=":
                self._bump()
                self._bump()
                self.tokens.append(Token(TokenKind.BANGEQ, "!=", line, column))
                return
            raise OlitinError(f"unexpected character {ch!r}", line, column, self.filename)

        if ch == "~":
            self._bump()
            if self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.BANGEQ, "~=", line, column))
            else:
                self.tokens.append(Token(TokenKind.BIT_NOT, "~", line, column))
            return

        if ch == "<":
            self._bump()
            if self._peek() == "<":
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.LSHIFT_EQUAL, "<<=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.LSHIFT, "<<", line, column))
            elif self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.LTE, "<=", line, column))
            else:
                self.tokens.append(Token(TokenKind.LT, "<", line, column))
            return

        if ch == ">":
            self._bump()
            if self._peek() == ">":
                self._bump()
                if self._peek() == "=":
                    self._bump()
                    self.tokens.append(Token(TokenKind.RSHIFT_EQUAL, ">>=", line, column))
                else:
                    self.tokens.append(Token(TokenKind.RSHIFT, ">>", line, column))
            elif self._peek() == "=":
                self._bump()
                self.tokens.append(Token(TokenKind.GTE, ">=", line, column))
            else:
                self.tokens.append(Token(TokenKind.GT, ">", line, column))
            return

        kind = _SINGLE_SYMBOLS.get(ch)
        if kind is not None:
            self._bump()
            self.tokens.append(Token(kind, ch, line, column))
            return

        raise OlitinError(f"unexpected character {ch!r}", line, column, self.filename)

    def _plain_string(self, quote: str) -> None:
        line, column = self.line, self.column
        self._bump()
        text = self._string_body(quote, line, column)
        self.tokens.append(Token(TokenKind.STRING, text, line, column))

    def _template(self) -> None:
        line, column = self.line, self.column
        self._bump()
        parts: list[tuple] = []
        chunk: list[str] = []
        while not self._done():
            ch = self._peek()
            if ch == "`":
                self._bump()
                parts.append(("text", "".join(chunk)))
                self.tokens.append(Token(TokenKind.TEMPLATE, parts, line, column))
                return
            if ch == "\\":
                chunk.append(self._escape())
                continue
            if ch == "{":
                parts.append(("text", "".join(chunk)))
                chunk = []
                self._bump()
                code_line, code_column = self.line, self.column
                code = self._balanced_code(code_line, code_column)
                parts.append(("code", code, code_line, code_column))
                continue
            chunk.append(self._bump())
        raise OlitinError("unterminated template string", line, column, self.filename)

    def _string_body(self, quote: str, start_line: int, start_col: int) -> str:
        body: list[str] = []
        while not self._done():
            ch = self._peek()
            if ch == quote:
                self._bump()
                return "".join(body)
            if ch == "\\":
                body.append(self._escape())
                continue
            body.append(self._bump())
        raise OlitinError("unterminated string", start_line, start_col, self.filename)

    def _balanced_code(self, start_line: int, start_col: int) -> str:
        start = self.index
        depth = 1
        while depth > 0:
            if self._done():
                raise OlitinError("unterminated interpolation", start_line, start_col, self.filename)
            ch = self._peek()
            if ch == "|":
                if self._peek(1) in ("?", "!"):
                    self._bump()
                    self._bump()
                    continue
                self._comment()
                continue
            if ch in ("'", '"'):
                ql, qc = self.line, self.column
                quote = self._bump()
                self._string_body(quote, ql, qc)
                continue
            if ch == "`":
                self._skip_template()
                continue
            if ch == "{":
                depth += 1
                self._bump()
                continue
            if ch == "}":
                depth -= 1
                if depth == 0:
                    code = self.source[start:self.index]
                    self._bump()
                    return code
                self._bump()
                continue
            self._bump()
        return ""

    def _skip_template(self) -> None:
        if self._peek() != "`":
            raise OlitinError("expected a template string", self.line, self.column, self.filename)
        line, column = self.line, self.column
        self._bump()
        while not self._done():
            ch = self._peek()
            if ch == "`":
                self._bump()
                return
            if ch == "\\":
                self._escape()
                continue
            if ch == "{":
                self._bump()
                self._balanced_code(self.line, self.column)
                continue
            self._bump()
        raise OlitinError("unterminated template string", line, column, self.filename)

    def _escape(self) -> str:
        line, column = self.line, self.column
        self._bump()
        if self._done():
            raise OlitinError("unterminated escape", line, column, self.filename)
        ch = self._bump()
        if ch not in _ESCAPES:
            raise OlitinError(f"unknown escape '\\{ch}'", line, column, self.filename)
        return _ESCAPES[ch]

    def _number(self) -> None:
        line, column = self.line, self.column
        # Hexadecimal (0xFF) and Binary (0b1010) integer literals (v0.5.7)
        if self._peek() == "0" and self._peek(1) in ("x", "X", "b", "B"):
            self._bump()
            base_ch = self._bump().lower()
            base = 16 if base_ch == "x" else 2
            valid = "0123456789abcdefABCDEF_" if base == 16 else "01_"
            digits: list[str] = []
            while self._peek() and self._peek() in valid:
                ch = self._bump()
                if ch != "_":
                    digits.append(ch)
            if not digits:
                raise OlitinError(f"invalid base-{base} integer literal", line, column, self.filename)
            self.tokens.append(Token(TokenKind.INT, int("".join(digits), base), line, column))
            return

        text: list[str] = []
        has_dot = False
        if self._peek() == ".":
            has_dot = True
            text.append(self._bump())
            while self._peek().isdigit():
                text.append(self._bump())
        else:
            while self._peek().isdigit():
                text.append(self._bump())
            nxt = self._peek(1)
            if self._peek() == "." and (nxt.isdigit() or nxt in ("f", "F", "i", "I")):
                has_dot = True
                text.append(self._bump())
                while self._peek().isdigit():
                    text.append(self._bump())

        suffix_chars: list[str] = []
        while self._is_ident_char(self._peek()):
            suffix_chars.append(self._bump())

        raw = "".join(text)
        base_num: int | float = float(raw) if has_dot else int(raw)

        if suffix_chars:
            suffix = "".join(suffix_chars).lower()
            if not is_valid_number_suffix(suffix):
                raise OlitinError(
                    f"invalid number suffix '{''.join(suffix_chars)}'",
                    line,
                    column,
                    self.filename,
                )
            converted = convert_number_raw(base_num, suffix)
            tok_kind = TokenKind.INT if converted.kind == "int" else TokenKind.FLOAT
            self.tokens.append(Token(tok_kind, converted.data, line, column))
            return

        if has_dot:
            self.tokens.append(Token(TokenKind.FLOAT, float(raw), line, column))
        else:
            self.tokens.append(Token(TokenKind.INT, int(raw), line, column))

    def _identifier(self) -> None:
        line, column = self.line, self.column
        chars = [self._bump()]
        while self._is_ident_char(self._peek()):
            chars.append(self._bump())
        word = "".join(chars)
        if word in _TYPES:
            self.tokens.append(Token(TokenKind.TYPE, _TYPES[word], line, column))
            return
        kind = _KEYWORDS.get(word, TokenKind.IDENT)
        value = None if kind is not TokenKind.IDENT else word
        if kind in (TokenKind.TRUE, TokenKind.FALSE, TokenKind.NULL):
            value = word
        self.tokens.append(Token(kind, value, line, column))

    def _skip_space_and_comments(self) -> None:
        while not self._done():
            ch = self._peek()
            if ch in (" ", "\t", "\r"):
                self._bump()
                continue
            if ch == "|":
                if self._peek(1) in ("?", "!"):
                    break
                self._comment()
                continue
            break

    def _comment(self) -> None:
        line, column = self.line, self.column
        self._bump()
        if self._peek() == ">":
            self._bump()
            while not self._done() and self._peek() != "<":
                self._bump()
            if self._done():
                raise OlitinError("unterminated block comment", line, column, self.filename)
            self._bump()
            return
        while not self._done() and self._peek() != "\n":
            self._bump()

    def _situational_comment(self) -> None:
        line, column = self.line, self.column
        self._bump()
        marker = self._bump()
        negated = marker == "!"

        cond_src: str | None = None
        cond_line, cond_col = self.line, self.column

        if self._peek() == "(":
            self._bump()
            cond_line, cond_col = self.line, self.column
            c_start = self.index
            depth = 1
            while depth > 0:
                if self._done():
                    raise OlitinError("unterminated situational comment condition", line, column, self.filename)
                ch = self._peek()
                if ch in ("'", '"'):
                    ql, qc = self.line, self.column
                    q = self._bump()
                    self._string_body(q, ql, qc)
                    continue
                if ch == "`":
                    self._skip_template()
                    continue
                if ch == "(":
                    depth += 1
                    self._bump()
                    continue
                if ch == ")":
                    depth -= 1
                    if depth == 0:
                        cond_src = self.source[c_start:self.index]
                        self._bump()
                        break
                    self._bump()
                    continue
                self._bump()

        if self._peek() == ">":
            self._bump()
            body_line, body_col = self.line, self.column
            b_start = self.index
            paren_depth = 0
            brack_depth = 0
            brace_depth = 0
            while not self._done():
                ch = self._peek()
                if ch in ("'", '"'):
                    ql, qc = self.line, self.column
                    q = self._bump()
                    self._string_body(q, ql, qc)
                    continue
                if ch == "`":
                    self._skip_template()
                    continue
                if ch == "(":
                    paren_depth += 1
                    self._bump()
                    continue
                if ch == ")":
                    paren_depth = max(0, paren_depth - 1)
                    self._bump()
                    continue
                if ch == "[":
                    brack_depth += 1
                    self._bump()
                    continue
                if ch == "]":
                    brack_depth = max(0, brack_depth - 1)
                    self._bump()
                    continue
                if ch == "{":
                    brace_depth += 1
                    self._bump()
                    continue
                if ch == "}":
                    brace_depth = max(0, brace_depth - 1)
                    self._bump()
                    continue
                if ch == "<" and paren_depth == 0 and brack_depth == 0 and brace_depth == 0:
                    body_src = self.source[b_start:self.index]
                    self._bump()
                    self.tokens.append(
                        Token(
                            TokenKind.SIT_INLINE,
                            (negated, cond_src, body_src, cond_line, cond_col, body_line, body_col),
                            line,
                            column,
                        )
                    )
                    return
                self._bump()
            raise OlitinError("unterminated inline situational comment (missing '<')", line, column, self.filename)

        while not self._done() and self._peek() in (" ", "\t"):
            self._bump()
        body_line, body_col = self.line, self.column
        b_start = self.index
        while not self._done() and self._peek() != "\n":
            self._bump()
        body_src = self.source[b_start:self.index]
        self.tokens.append(
            Token(
                TokenKind.SIT_LINE,
                (negated, cond_src, body_src, cond_line, cond_col, body_line, body_col),
                line,
                column,
            )
        )

    def _peek(self, offset: int = 0) -> str:
        index = self.index + offset
        if index >= self.length:
            return ""
        return self.source[index]

    def _bump(self) -> str:
        ch = self.source[self.index]
        self.index += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _done(self) -> bool:
        return self.index >= self.length

    @staticmethod
    def _is_ident_start(ch: str) -> bool:
        return bool(ch) and (ch.isalpha() or ch == "_")

    @staticmethod
    def _is_ident_char(ch: str) -> bool:
        return bool(ch) and (ch.isalnum() or ch == "_")
