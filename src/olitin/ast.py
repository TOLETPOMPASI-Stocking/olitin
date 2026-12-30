"""Syntax tree for Olitin v0.5.3."""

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
    optional: bool = False  # True for fn?.(args)


@dataclass
class IndexExpr(Node):
    target: "Expr"
    index: "Expr"
    optional: bool = False  # True for a?[i]


@dataclass
class MemberExpr(Node):
    target: "Expr"
    member: str
    all_parents: bool = False  # True for .Parent*
    optional: bool = False     # True for a?.b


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
    visibility: str  # "global" or "local"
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


@dataclass
class ExprStmt(Node):
    expr: Expr
    tags: list[str] = field(default_factory=list)


@dataclass
class DoStmt(Node):
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


@dataclass
class DeferStmt(Node):
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


@dataclass
class IfBranch:
    condition: Expr
    body: list["Stmt"]


@dataclass
class IfStmt(Node):
    branches: list[IfBranch]
    else_body: list["Stmt"] | None
    tags: list[str] = field(default_factory=list)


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


@dataclass
class WhileStmt(Node):
    condition: Expr
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


@dataclass
class RepeatStmt(Node):
    body: list["Stmt"]
    condition: Expr
    tags: list[str] = field(default_factory=list)


@dataclass
class ForNumericStmt(Node):
    var_name: str
    start: Expr
    stop: Expr
    step: Expr | None
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


@dataclass
class ForInStmt(Node):
    var_names: list[str]
    iterable: Expr
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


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
class PyImportStmt(Node):
    module: str
    alias: str | None = None
    names: list[tuple[str, str | None]] | None = None
    visibility: str = "global"
    tags: list[str] = field(default_factory=list)


@dataclass
class TryStmt(Node):
    try_body: list["Stmt"]
    catch_var: str | None
    catch_body: list["Stmt"] | None
    finally_body: list["Stmt"] | None
    tags: list[str] = field(default_factory=list)


@dataclass
class ThrowStmt(Node):
    value: Expr
    tags: list[str] = field(default_factory=list)


@dataclass
class WithStmt(Node):
    expr: Expr
    alias: str | None
    body: list["Stmt"]
    tags: list[str] = field(default_factory=list)


@dataclass
class ReturnStmt(Node):
    values: list[Expr]
    tags: list[str] = field(default_factory=list)


@dataclass
class SelfReturnStmt(Node):
    values: list[Expr]
    tags: list[str] = field(default_factory=list)


@dataclass
class BreakStmt(Node):
    tags: list[str] = field(default_factory=list)


@dataclass
class ContinueStmt(Node):
    tags: list[str] = field(default_factory=list)


Stmt = (
    Declare
    | Assign
    | ExprStmt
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
