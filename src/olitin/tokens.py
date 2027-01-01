"""Token kinds produced by the lexer."""

from dataclasses import dataclass
from enum import Enum, auto


class TokenKind(Enum):
    EOF = auto()
    NEWLINE = auto()
    SEMICOLON = auto()
    IDENT = auto()
    STRING = auto()
    TEMPLATE = auto()
    INT = auto()
    FLOAT = auto()
    TRUE = auto()
    FALSE = auto()
    NULL = auto()

    # Delimiters & punctuation
    LBRACE = auto()
    RBRACE = auto()
    LBRACK = auto()
    RBRACK = auto()
    LPAREN = auto()
    RPAREN = auto()
    COMMA = auto()
    COLON = auto()
    DOT = auto()
    DOTDOT = auto()
    AT = auto()
    HASH = auto()
    ARROW = auto()             # =>
    CHOICE = auto()            # -?-
    QMARK_QMARK = auto()       # ??
    QMARK_QMARK_EQUAL = auto() # ??=
    QMARK_DOT = auto()         # ?.
    QMARK_LBRACK = auto()      # ?[

    # Situational comments
    SIT_LINE = auto()          # |?(cond) body, |!(cond) body, |? body, |! body
    SIT_INLINE = auto()        # |?(cond)> body <, |!(cond)> body <, |?> body <, |!> body <

    # Arithmetic & root operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    SLASHSLASH = auto()
    PERCENT = auto()
    STARSTAR = auto()
    ROOT = auto()  # \/

    # Bitwise operators
    BIT_AND = auto()       # &
    BIT_OR = auto()        # \|
    BIT_XOR = auto()       # ^
    BIT_NOT = auto()       # ~
    LSHIFT = auto()        # <<
    RSHIFT = auto()        # >>

    # Assignment operators
    EQUAL = auto()
    PLUS_EQUAL = auto()
    MINUS_EQUAL = auto()
    STAR_EQUAL = auto()
    SLASH_EQUAL = auto()
    SLASHSLASH_EQUAL = auto()
    PERCENT_EQUAL = auto()
    STARSTAR_EQUAL = auto()
    ROOT_EQUAL = auto()  # \/=
    BIT_AND_EQUAL = auto()   # &=
    BIT_OR_EQUAL = auto()    # \|=
    BIT_XOR_EQUAL = auto()   # ^=
    LSHIFT_EQUAL = auto()    # <<=
    RSHIFT_EQUAL = auto()    # >>=

    # Comparison operators
    EQEQ = auto()
    BANGEQ = auto()  # != or ~=
    LT = auto()
    LTE = auto()
    GT = auto()
    GTE = auto()

    # Keywords
    VARIABLE = auto()
    CONST = auto()
    LOCAL = auto()
    GLOBAL = auto()
    TYPE = auto()
    VOID = auto()
    AND = auto()
    OR = auto()
    NOT = auto()
    IN = auto()
    IF = auto()
    THEN = auto()
    ELSE = auto()
    ELSEIF = auto()
    END = auto()
    WHILE = auto()
    DO = auto()
    FOR = auto()
    REPEAT = auto()
    UNTIL = auto()
    FUNCTION = auto()
    DELAY = auto()
    TRY = auto()
    CATCH = auto()
    FINALLY = auto()
    THROW = auto()
    WITH = auto()
    AS = auto()
    RETURN = auto()
    SELF_RETURN = auto()
    BREAK = auto()
    CONTINUE = auto()
    THIS = auto()
    CLASS = auto()
    EXTENDS = auto()
    SUPER = auto()
    NEW = auto()
    STRUCT = auto()
    ENUM = auto()
    DEFER = auto()
    SWITCH = auto()
    CASE = auto()
    DEFAULT = auto()
    IMPORT = auto()
    PYIMPORT = auto()
    FROM = auto()


@dataclass
class Token:
    kind: TokenKind
    value: object
    line: int
    column: int

    def __repr__(self) -> str:
        return f"Token({self.kind.name}, {self.value!r}, {self.line}:{self.column})"
