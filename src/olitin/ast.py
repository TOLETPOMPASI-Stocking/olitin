"""Syntax tree for Olitin v0.5.4."""

from dataclasses import dataclass, field


@dataclass
class Node:
    line: int
    column: int


# --- Expressions ---

@dataclass
class Literal(Node):
    kind: str
    data: object
    _val: object = field(default=None, init=False, repr=False, compare=False)


@dataclass
class Name(Node):
    name: str


@dataclass
class ThisExpr(Node):
    pass


@dataclass
class SuperExpr(Node):
    pass


@dataclass
class Unary(Node):
    op: str
    expr: "Expr"


@dataclass
class Binary(Node):
    op: str
    left: "Expr"
    right: "Expr"


@dataclass
class ChoiceExpr(Node):
    """Lazy random choice chain: `A -?- B -?- C`."""
    options: list["Expr"]


@dataclass
class SituationalExpr(Node):
    """Inline situational comment expression: `|?(cond)> expr <` or `|!(cond)> expr <`."""
    condition: "Expr | None"
    negated: bool
    expr: "Expr | None"
    parse_error: object = None


@dataclass
class SituationalBinary(Node):
    """Inline situational operator suffix: `left |?(cond)> op right <`."""
    left: "Expr"
    condition: "Expr | None"
    negated: bool
    op: str | None
    right: "Expr | None"
    parse_error: object = None


@dataclass
class RootExpr(Node):
    degree: "Expr | None"
    value: "Expr"


@dataclass
class ConvertExpr(Node):
    expr: "Expr"
    mode: str


@dataclass
class CallExpr(Node):
    callee: "Expr"
    args: list["Expr"]
    kwargs: list[tuple[str, "Expr"]] = field(default_factory=list)
    optional: bool = False


@dataclass
class IndexExpr(Node):
    target: "Expr"
    index: "Expr"
    optional: bool = False


@dataclass
class MemberExpr(Node):
    target: "Expr"
    member: str
    all_parents: bool = False
    optional: bool = False


@dataclass
class Template(Node):
    """parts is list of ("text", str) or ("code", list[Stmt])."""
    parts: list


@dataclass
class TableExpr(Node):
    fields: list = field(default_factory=list)


@dataclass
class Param:
    line: int
    column: int
    name: str
    const: bool = False
    type_name: str | None = None
    default: "Expr | None" = None


@dataclass
class FuncExpr(Node):
    params: list[Param]
    body: list["Stmt"]
    return_type: str | None = None
    is_void: bool = False


@dataclass
class DelayExpr(Node):
    duration: "Expr"
    body: list["Stmt"]


Expr = (
    Literal
    | Name
    | ThisExpr
    | SuperExpr
    | Unary
    | Binary
    | ChoiceExpr
    | SituationalExpr
    | SituationalBinary
    | RootExpr
    | ConvertExpr
    | CallExpr
    | IndexExpr
    | MemberExpr
    | Template
    | TableExpr
    | FuncExpr
    | DelayExpr
)


# --- Statements ---

@dataclass
class Declare(Node):
    names: list[str]
    visibility: str
    const: bool
    type_name: str | None
    values: list[Expr] | None
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class Assign(Node):
    targets: list[Expr]
    op: str
    values: list[Expr]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ExprStmt(Node):
    expr: Expr
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class SituationalStmt(Node):
    """Line situational comment: `|?(cond) stmt` or `|!(cond) stmt` or `|? stmt`."""
    condition: Expr | None
    negated: bool
    body: list["Stmt"]
    parse_error: object = None
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class DoStmt(Node):
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class DeferStmt(Node):
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class IfBranch:
    condition: Expr
    body: list["Stmt"]


@dataclass
class IfStmt(Node):
    branches: list[IfBranch]
    else_body: list["Stmt"] | None
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class SwitchCase:
    values: list[Expr]
    body: list["Stmt"]


@dataclass
class SwitchStmt(Node):
    expr: Expr
    cases: list[SwitchCase]
    default_body: list["Stmt"] | None
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class WhileStmt(Node):
    condition: Expr
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class RepeatStmt(Node):
    body: list["Stmt"]
    condition: Expr
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ForNumericStmt(Node):
    var_name: str
    start: Expr
    stop: Expr
    step: Expr | None
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ForInStmt(Node):
    var_names: list[str]
    iterable: Expr
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class FuncDecl(Node):
    name: str
    visibility: str
    return_type: str | None
    is_void: bool
    params: list[Param]
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ClassDecl(Node):
    name: str
    visibility: str
    parent_name: str | None
    fields: list[Declare]
    methods: list[FuncDecl]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class StructDecl(Node):
    name: str
    visibility: str
    fields: list[Declare]
    methods: list[FuncDecl]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class EnumMemberDecl:
    line: int
    column: int
    name: str
    value_expr: Expr | None = None


@dataclass
class EnumDecl(Node):
    name: str
    visibility: str
    members: list[EnumMemberDecl]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ImportStmt(Node):
    module: str
    alias: str | None = None
    names: list[tuple[str, str | None]] | None = None
    visibility: str = "global"
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class PyImportStmt(Node):
    module: str
    alias: str | None = None
    names: list[tuple[str, str | None]] | None = None
    visibility: str = "global"
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class TryStmt(Node):
    try_body: list["Stmt"]
    catch_var: str | None
    catch_body: list["Stmt"] | None
    finally_body: list["Stmt"] | None
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ThrowStmt(Node):
    value: Expr
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class WithStmt(Node):
    expr: Expr
    alias: str | None
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ReturnStmt(Node):
    values: list[Expr]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class SelfReturnStmt(Node):
    values: list[Expr]
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class BreakStmt(Node):
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


@dataclass
class ContinueStmt(Node):
    tags: list[str] = field(default_factory=list)
    tag_args: dict[str, str] = field(default_factory=dict)


Stmt = (
    Declare
    | Assign
    | ExprStmt
    | SituationalStmt
    | DoStmt
    | DeferStmt
    | IfStmt
    | SwitchStmt
    | WhileStmt
    | RepeatStmt
    | ForNumericStmt
    | ForInStmt
    | FuncDecl
    | ClassDecl
    | StructDecl
    | EnumDecl
    | ImportStmt
    | PyImportStmt
    | TryStmt
    | ThrowStmt
    | WithStmt
    | ReturnStmt
    | SelfReturnStmt
    | BreakStmt
    | ContinueStmt
)


@dataclass
class Program:
    statements: list[Stmt]
