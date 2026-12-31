"""Fast static syntax checker for Olitin CLI and VS Code live red-squiggle diagnostics."""

from olitin.errors import OlitinError
from olitin.lexer import Lexer
from olitin.parser import Parser


def _estimate_token_span(source: str, line: int, column: int) -> tuple[int, int]:
    """Return 1-based (start_col, end_col) covering the offending token at (line, column)."""
    lines = source.splitlines()
    if line < 1 or line > len(lines):
        return max(1, column), max(2, column + 1)
    text = lines[line - 1]
    start = max(0, min(column - 1, len(text)))
    if start >= len(text):
        return max(1, len(text)), max(2, len(text) + 1)

    ch = text[start]
    end = start + 1
    if ch.isalnum() or ch == "_" or ch == "@":
        while end < len(text) and (text[end].isalnum() or text[end] == "_"):
            end += 1
    elif ch in ("'", '"', "`"):
        q = ch
        while end < len(text):
            if text[end] == "\\" and end + 1 < len(text):
                end += 2
                continue
            if text[end] == q:
                end += 1
                break
            end += 1
    else:
        two = text[start : start + 2]
        three = text[start : start + 3]
        if three in ("-?-", "??=", "**=", "//=", "\\/="):
            end = start + 3
        elif two in ("==", "!=", "~=", "<=", ">=", "=>", "??", "?.", "?[", "..", "**", "//", "+=", "-=", "*=", "/=", "%=", "\\/", "|?", "|!", "|>"):
            end = start + 2

    return start + 1, max(start + 2, end + 1)


def check_source(source: str, filename: str = "<stdin>") -> list[dict]:
    """Lex and parse `source` without executing. Returns a list of diagnostic dicts."""
    try:
        tokens = Lexer(source, filename).tokenize()
        Parser(tokens, filename).parse()
        return []
    except OlitinError as err:
        start_col, end_col = _estimate_token_span(source, err.line, err.column)
        return [
            {
                "line": max(1, int(err.line)),
                "column": start_col,
                "endColumn": end_col,
                "message": err.message,
                "severity": "error",
            }
        ]
