"""Parse Olitin v0.4: classes, switch, pyimport, kwargs, delay expr, functions, loops, tags."""

from olitin.ast import (
    Assign,
    Binary,
    BreakStmt,
    CallExpr,
    ClassDecl,
    ContinueStmt,
    ConvertExpr,
    Declare,
    DelayExpr,
    DoStmt,
    Expr,
    ExprStmt,
    ForInStmt,
    ForNumericStmt,
    FuncDecl,
    FuncExpr,
    IfBranch,
    IfStmt,
    IndexExpr,
    Literal,
    MemberExpr,
    Name,
    Param,
    Program,
    PyImportStmt,
    RepeatStmt,
    ReturnStmt,
    RootExpr,
    SelfReturnStmt,
    Stmt,
    SuperExpr,
    SwitchCase,
    SwitchStmt,
    TableExpr,
    Template,
    ThisExpr,
    ThrowStmt,
    TryStmt,
    Unary,
    WhileStmt,
    WithStmt,
)
from olitin.errors import OlitinError
from olitin.lexer import Lexer
from olitin.tokens import Token, TokenKind

_SHORT_VIS = {
    "l": "local",
    "g": "global",
}

_SHORT_TYPES = {
    "i": "int",
    "s": "string",
    "b": "bool",
    "f": "float",
    "t": "table",
}

_KNOWN_TAGS = {
    "NoNullable",
    "NoAssignCancel",
    "NoPrintCancel",
    "NoSelfReturnEffect",
}

_ASSIGN_OPS = {
    TokenKind.EQUAL: "=",
    TokenKind.PLUS_EQUAL: "+=",
    TokenKind.MINUS_EQUAL: "-=",
    TokenKind.STAR_EQUAL: "*=",
    TokenKind.SLASH_EQUAL: "/=",
    TokenKind.SLASHSLASH_EQUAL: "//=",
    TokenKind.PERCENT_EQUAL: "%=",
    TokenKind.STARSTAR_EQUAL: "**=",
    TokenKind.ROOT_EQUAL: "\\/=",
}

_COMP_OPS = {
    TokenKind.EQEQ: "==",
    TokenKind.BANGEQ: "!=",
    TokenKind.LT: "<",
    TokenKind.LTE: "<=",
    TokenKind.GT: ">",
    TokenKind.GTE: ">=",
}

_SPELLING = {
    TokenKind.EOF: "the end of the file",
    TokenKind.NEWLINE: "a new line",
    TokenKind.SEMICOLON: "';'",
    TokenKind.IDENT: "a name",
    TokenKind.STRING: "a string",
    TokenKind.TEMPLATE: "a string",
    TokenKind.INT: "an int",
    TokenKind.FLOAT: "a float",
    TokenKind.TRUE: "true",
    TokenKind.FALSE: "false",
    TokenKind.NULL: "null",
    TokenKind.LBRACE: "'{'",
    TokenKind.RBRACE: "'}'",
    TokenKind.LBRACK: "'['",
    TokenKind.RBRACK: "']'",
    TokenKind.LPAREN: "'('",
    TokenKind.RPAREN: "')'",
    TokenKind.EQUAL: "'='",
    TokenKind.COMMA: "','",
    TokenKind.COLON: "':'",
    TokenKind.DOT: "'.'",
    TokenKind.DOTDOT: "'..'",
    TokenKind.AT: "'@'",
    TokenKind.HASH: "'#'",
    TokenKind.MINUS: "'-'",
    TokenKind.PLUS: "'+'",
    TokenKind.STAR: "'*'",
    TokenKind.SLASH: "'/'",
    TokenKind.SLASHSLASH: "'//'",
    TokenKind.PERCENT: "'%'",
    TokenKind.STARSTAR: "'**'",
    TokenKind.ROOT: "'\\/'",
    TokenKind.VARIABLE: "'variable'",
    TokenKind.CONST: "'const'",
    TokenKind.LOCAL: "'local'",
    TokenKind.GLOBAL: "'global'",
    TokenKind.TYPE: "a type",
    TokenKind.VOID: "'void'",
    TokenKind.IN: "'in'",
    TokenKind.IF: "'if'",
    TokenKind.THEN: "'then'",
    TokenKind.ELSE: "'else'",
    TokenKind.ELSEIF: "'elseif'",
    TokenKind.END: "'end'",
    TokenKind.WHILE: "'while'",
    TokenKind.DO: "'do'",
    TokenKind.FOR: "'for'",
    TokenKind.REPEAT: "'repeat'",
    TokenKind.UNTIL: "'until'",
    TokenKind.FUNCTION: "'function'",
    TokenKind.DELAY: "'delay'",
    TokenKind.TRY: "'try'",
    TokenKind.CATCH: "'catch'",
    TokenKind.FINALLY: "'finally'",
    TokenKind.THROW: "'throw'",
    TokenKind.WITH: "'with'",
    TokenKind.AS: "'as'",
    TokenKind.RETURN: "'return'",
    TokenKind.SELF_RETURN: "'selfReturn'",
    TokenKind.BREAK: "'break'",
    TokenKind.CONTINUE: "'continue'",
    TokenKind.THIS: "'this'",
    TokenKind.CLASS: "'class'",
    TokenKind.EXTENDS: "'extends'",
    TokenKind.SUPER: "'super'",
    TokenKind.NEW: "'new'",
    TokenKind.SWITCH: "'switch'",
    TokenKind.CASE: "'case'",
    TokenKind.DEFAULT: "'default'",
    TokenKind.PYIMPORT: "'pyimport'",
    TokenKind.FROM: "'from'",
}


class Parser:
    def __init__(self, tokens: list[Token], filename: str = "<stdin>"):
        self.tokens = tokens
        self.filename = filename
        self.index = 0
        self._root_depth = 0

    def parse(self) -> Program:
        statements = self._parse_statements(stop_kinds={TokenKind.EOF})
        return Program(statements)

    def _parse_statements(self, stop_kinds: set[TokenKind]) -> list[Stmt]:
        statements: list[Stmt] = []
        self._skip_separators()
        while not self._check_any(stop_kinds):
            statements.append(self._statement())
            if self._check_any(stop_kinds):
                break
            if not self._at_separator():
                tok = self._peek()
                raise self._error("expected a new line or ';' after the statement", tok)
            self._skip_separators()
        return statements

    def _parse_tags(self) -> list[str]:
        tags: list[str] = []
        while self._check(TokenKind.AT):
            at_tok = self._advance()
            name_tok = self._peek()
            if name_tok.kind != TokenKind.IDENT:
                raise self._error("expected a tag name after '@'", name_tok)
            self._advance()
            if name_tok.value not in _KNOWN_TAGS:
                raise OlitinError(
                    f"unknown tag '@{name_tok.value}'",
                    at_tok.line,
                    at_tok.column,
                    self.filename,
                )
            tags.append(name_tok.value)
            self._skip_separators()
        return tags

    def _statement(self) -> Stmt:
        tags = self._parse_tags()
        tok = self._peek()

        if tok.kind == TokenKind.IF:
            return self._if_stmt(tags)
        if tok.kind == TokenKind.SWITCH:
            return self._switch_stmt(tags)
        if tok.kind == TokenKind.WHILE:
            return self._while_stmt(tags)
        if tok.kind == TokenKind.REPEAT:
            return self._repeat_stmt(tags)
        if tok.kind == TokenKind.FOR:
            return self._for_stmt(tags)
        if tok.kind == TokenKind.DO:
            return self._do_stmt(tags)
        if tok.kind == TokenKind.TRY:
            return self._try_stmt(tags)
        if tok.kind == TokenKind.THROW:
            return self._throw_stmt(tags)
        if tok.kind == TokenKind.WITH:
            return self._with_stmt(tags)
        if tok.kind == TokenKind.RETURN:
            return self._return_stmt(tags)
        if tok.kind == TokenKind.SELF_RETURN:
            return self._self_return_stmt(tags)
        if tok.kind == TokenKind.BREAK:
            self._advance()
            return BreakStmt(tok.line, tok.column, tags=tags)
        if tok.kind == TokenKind.CONTINUE:
            self._advance()
            return ContinueStmt(tok.line, tok.column, tags=tags)

        if self._starts_pyimport():
            return self._pyimport_stmt(tags)

        if self._starts_class_decl():
            return self._class_decl(tags)

        if self._starts_function_decl():
            return self._func_decl(tags)

        if self._starts_declaration():
            return self._declare_stmt(tags)

        expr = self._expression()

        if self._check(TokenKind.COMMA) and isinstance(expr, (Name, IndexExpr, MemberExpr)):
            targets: list[Expr] = [expr]
            while self._match(TokenKind.COMMA):
                nxt_target = self._expression()
                if not isinstance(nxt_target, (Name, IndexExpr, MemberExpr)):
                    raise self._error("invalid assignment target", self._peek())
                targets.append(nxt_target)
            op_tok = self._peek()
            if op_tok.kind != TokenKind.EQUAL:
                raise self._error("expected '=' for multi-target assignment", op_tok)
            self._advance()
            values = self._expr_list()
            return Assign(expr.line, expr.column, targets, "=", values, tags=tags)

        op_tok = self._peek()
        if op_tok.kind in _ASSIGN_OPS:
            if not isinstance(expr, (Name, IndexExpr, MemberExpr)):
                raise self._error("invalid assignment target", op_tok)
            self._advance()
            op = _ASSIGN_OPS[op_tok.kind]
            values = self._expr_list() if op == "=" else [self._expression()]
            return Assign(expr.line, expr.column, [expr], op, values, tags=tags)

        return ExprStmt(expr.line, expr.column, expr, tags=tags)

    def _starts_pyimport(self) -> bool:
        tok = self._peek()
        if tok.kind in (TokenKind.PYIMPORT, TokenKind.FROM):
            return True
        if tok.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS
        ):
            return self._peek(1).kind in (TokenKind.PYIMPORT, TokenKind.FROM)
        return False

    def _pyimport_stmt(self, tags: list[str]) -> PyImportStmt:
        start = self._peek()
        visibility = "global"
        if start.kind == TokenKind.LOCAL or (start.kind == TokenKind.IDENT and start.value == "l"):
            self._advance()
            visibility = "local"
        elif start.kind == TokenKind.GLOBAL or (start.kind == TokenKind.IDENT and start.value == "g"):
            self._advance()
            visibility = "global"

        if self._match(TokenKind.FROM):
            module = self._parse_dotted_module_name()
            self._expect(TokenKind.PYIMPORT, "'pyimport'")
            names: list[tuple[str, str | None]] = []
            while True:
                nm_tok = self._expect_ident_or_type("a symbol name")
                alias = None
                if self._match(TokenKind.AS):
                    alias = self._expect_ident_or_type("an alias").value
                names.append((str(nm_tok.value), None if alias is None else str(alias)))
                if not self._match(TokenKind.COMMA):
                    break
            return PyImportStmt(start.line, start.column, module, None, names, visibility, tags=tags)

        self._expect(TokenKind.PYIMPORT, "'pyimport'")
        module = self._parse_dotted_module_name()
        alias = None
        if self._match(TokenKind.AS):
            alias = str(self._expect_ident_or_type("an alias").value)
        return PyImportStmt(start.line, start.column, module, alias, None, visibility, tags=tags)

    def _parse_dotted_module_name(self) -> str:
        first = self._expect_ident_or_type("a Python module name")
        parts = [str(first.value)]
        while self._match(TokenKind.DOT):
            parts.append(str(self._expect_ident_or_type("a module name part").value))
        return ".".join(parts)

    def _expect_ident_or_type(self, label: str) -> Token:
        tok = self._peek()
        if tok.kind in (TokenKind.IDENT, TokenKind.TYPE):
            return self._advance()
        raise self._error(f"expected {label}", tok)

    def _starts_class_decl(self) -> bool:
        tok = self._peek()
        if tok.kind == TokenKind.CLASS:
            return True
        if tok.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS
        ):
            return self._peek(1).kind == TokenKind.CLASS
        return False

    def _class_decl(self, tags: list[str]) -> ClassDecl:
        start = self._peek()
        visibility = "global"
        if start.kind == TokenKind.LOCAL or (start.kind == TokenKind.IDENT and start.value == "l"):
            self._advance()
            visibility = "local"
        elif start.kind == TokenKind.GLOBAL or (start.kind == TokenKind.IDENT and start.value == "g"):
            self._advance()
            visibility = "global"

        self._expect(TokenKind.CLASS, "'class'")
        name_tok = self._expect(TokenKind.IDENT, "a class name")
        parent_name = None
        if self._match(TokenKind.EXTENDS):
            parent_name = self._expect(TokenKind.IDENT, "a parent class name").value

        fields: list[Declare] = []
        methods: list[FuncDecl] = []
        self._skip_separators()
        while not self._check_any({TokenKind.END, TokenKind.EOF}):
            member_tags = self._parse_tags()
            if self._starts_function_decl():
                methods.append(self._func_decl(member_tags))
            elif self._starts_declaration():
                fields.append(self._declare_stmt(member_tags))
            else:
                raise self._error("expected a field or method inside class", self._peek())
            if self._check_any({TokenKind.END, TokenKind.EOF}):
                break
            if not self._at_separator():
                raise self._error("expected a new line or ';' after class member", self._peek())
            self._skip_separators()

        self._expect(TokenKind.END, "'end'")
        return ClassDecl(
            start.line,
            start.column,
            name_tok.value,
            visibility,
            parent_name,
            fields,
            methods,
            tags=tags,
        )

    def _starts_function_decl(self) -> bool:
        offset = 0
        t = self._peek(offset)

        if t.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            t.kind == TokenKind.IDENT and t.value in _SHORT_VIS
        ):
            offset += 1
            t = self._peek(offset)

        if t.kind in (TokenKind.TYPE, TokenKind.VOID) or (
            t.kind == TokenKind.IDENT and t.value in _SHORT_TYPES
        ):
            offset += 1
            t = self._peek(offset)

        if t.kind == TokenKind.FUNCTION:
            nxt = self._peek(offset + 1)
            return nxt.kind == TokenKind.IDENT

        if t.kind == TokenKind.IDENT and t.value == "fn":
            nxt = self._peek(offset + 1)
            return nxt.kind == TokenKind.IDENT

        return False

    def _starts_declaration(self) -> bool:
        tok = self._peek()
        if tok.kind in (TokenKind.LOCAL, TokenKind.GLOBAL, TokenKind.CONST, TokenKind.VARIABLE):
            return True

        if tok.kind == TokenKind.TYPE:
            nxt = self._peek(1)
            if nxt.kind in (TokenKind.DOT, TokenKind.LBRACK, TokenKind.LPAREN, TokenKind.EQUAL):
                return False
            return nxt.kind in (TokenKind.VARIABLE, TokenKind.IDENT)

        if tok.kind != TokenKind.IDENT:
            return False

        offset = 0
        t = self._peek(offset)
        if t.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            t.kind == TokenKind.IDENT and t.value in _SHORT_VIS
        ):
            offset += 1
            t = self._peek(offset)

        if t.kind == TokenKind.CONST or (t.kind == TokenKind.IDENT and t.value == "c"):
            offset += 1
            t = self._peek(offset)

        if t.kind == TokenKind.TYPE or (t.kind == TokenKind.IDENT and t.value in _SHORT_TYPES):
            offset += 1
            t = self._peek(offset)

        if t.kind == TokenKind.VARIABLE or (t.kind == TokenKind.IDENT and t.value == "v"):
            nxt = self._peek(offset + 1)
            return nxt.kind == TokenKind.IDENT

        return False

    def _declare_stmt(self, tags: list[str]) -> Declare:
        visibility = "global"
        has_vis = False
        const = False
        type_name: str | None = None

        tok = self._peek()
        if tok.kind == TokenKind.LOCAL:
            self._advance()
            visibility = "local"
            has_vis = True
        elif tok.kind == TokenKind.GLOBAL:
            self._advance()
            visibility = "global"
            has_vis = True
        elif tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS:
            self._advance()
            visibility = _SHORT_VIS[tok.value]
            has_vis = True

        tok = self._peek()
        if tok.kind == TokenKind.CONST or (tok.kind == TokenKind.IDENT and tok.value == "c"):
            self._advance()
            const = True

        tok = self._peek()
        if tok.kind == TokenKind.TYPE:
            type_name = tok.value
            self._advance()
        elif tok.kind == TokenKind.IDENT and tok.value in _SHORT_TYPES:
            type_name = _SHORT_TYPES[tok.value]
            self._advance()

        tok = self._peek()
        if tok.kind == TokenKind.VARIABLE or (tok.kind == TokenKind.IDENT and tok.value == "v"):
            self._advance()
        else:
            if type_name is not None:
                raise self._error("expected 'variable' or 'function' after the type", tok)
            if const:
                raise self._error("expected a type or 'variable' after const", tok)
            if has_vis:
                raise self._error("expected 'const', a type, 'variable', 'function', or 'class' after visibility", tok)
            raise self._error("expected 'variable'", tok)

        if not self._check(TokenKind.IDENT):
            raise self._error("expected a variable name", self._peek())
        first_name = self._advance()
        names = [first_name.value]
        while self._match(TokenKind.COMMA):
            if not self._check(TokenKind.IDENT):
                raise self._error("expected a variable name after ','", self._peek())
            names.append(self._advance().value)

        values = None
        if self._match(TokenKind.EQUAL):
            values = self._expr_list()

        return Declare(
            first_name.line,
            first_name.column,
            names,
            visibility,
            const,
            type_name,
            values,
            tags=tags,
        )

    def _func_decl(self, tags: list[str]) -> FuncDecl:
        start_tok = self._peek()
        visibility = "global"
        return_type: str | None = None
        is_void = False

        tok = self._peek()
        if tok.kind == TokenKind.LOCAL:
            self._advance()
            visibility = "local"
        elif tok.kind == TokenKind.GLOBAL:
            self._advance()
            visibility = "global"
        elif tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS:
            self._advance()
            visibility = _SHORT_VIS[tok.value]

        tok = self._peek()
        if tok.kind == TokenKind.VOID:
            self._advance()
            is_void = True
        elif tok.kind == TokenKind.TYPE:
            return_type = tok.value
            self._advance()
        elif tok.kind == TokenKind.IDENT and tok.value in _SHORT_TYPES:
            return_type = _SHORT_TYPES[tok.value]
            self._advance()

        tok = self._peek()
        if tok.kind == TokenKind.FUNCTION or (tok.kind == TokenKind.IDENT and tok.value == "fn"):
            self._advance()
        else:
            raise self._error("expected 'function' or 'fn'", tok)

        if not self._check(TokenKind.IDENT):
            raise self._error("expected a function name", self._peek())
        name_tok = self._advance()

        params = self._parse_params()
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return FuncDecl(
            start_tok.line,
            start_tok.column,
            name_tok.value,
            visibility,
            return_type,
            is_void,
            params,
            body,
            tags=tags,
        )

    def _parse_params(self) -> list[Param]:
        self._expect(TokenKind.LPAREN, "'('")
        params: list[Param] = []
        self._skip_newlines()
        if not self._check(TokenKind.RPAREN):
            while True:
                self._skip_newlines()
                p_const = False
                p_type: str | None = None

                t = self._peek()
                if t.kind == TokenKind.CONST or (
                    t.kind == TokenKind.IDENT
                    and t.value == "c"
                    and self._peek(1).kind in (TokenKind.TYPE, TokenKind.IDENT)
                ):
                    p_const = True
                    self._advance()

                t = self._peek()
                if t.kind == TokenKind.TYPE:
                    p_type = t.value
                    self._advance()
                elif (
                    t.kind == TokenKind.IDENT
                    and t.value in _SHORT_TYPES
                    and self._peek(1).kind == TokenKind.IDENT
                ):
                    p_type = _SHORT_TYPES[t.value]
                    self._advance()

                if self._check(TokenKind.VARIABLE):
                    self._advance()

                name_tok = self._peek()
                if name_tok.kind != TokenKind.IDENT:
                    raise self._error("expected a parameter name", name_tok)
                self._advance()

                default_expr = None
                if self._match(TokenKind.EQUAL):
                    default_expr = self._expression()

                params.append(Param(name_tok.line, name_tok.column, name_tok.value, p_const, p_type, default_expr))
                self._skip_newlines()
                if self._match(TokenKind.COMMA):
                    self._skip_newlines()
                    if self._check(TokenKind.RPAREN):
                        break
                    continue
                break
        self._expect(TokenKind.RPAREN, "')'")
        return params

    def _do_stmt(self, tags: list[str]) -> DoStmt:
        tok = self._expect(TokenKind.DO, "'do'")
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return DoStmt(tok.line, tok.column, body, tags=tags)

    def _if_stmt(self, tags: list[str]) -> IfStmt:
        if_tok = self._expect(TokenKind.IF, "'if'")
        branches: list[IfBranch] = []
        cond = self._expression()
        self._skip_newlines()
        self._expect(TokenKind.THEN, "'then'")
        body = self._parse_statements({TokenKind.ELSE, TokenKind.ELSEIF, TokenKind.END, TokenKind.EOF})
        branches.append(IfBranch(cond, body))

        else_body = None
        while True:
            if self._match(TokenKind.ELSEIF):
                econd = self._expression()
                self._skip_newlines()
                self._expect(TokenKind.THEN, "'then'")
                ebody = self._parse_statements({TokenKind.ELSE, TokenKind.ELSEIF, TokenKind.END, TokenKind.EOF})
                branches.append(IfBranch(econd, ebody))
                continue
            if self._match(TokenKind.ELSE):
                if self._match(TokenKind.IF):
                    econd = self._expression()
                    self._skip_newlines()
                    self._expect(TokenKind.THEN, "'then'")
                    ebody = self._parse_statements({TokenKind.ELSE, TokenKind.ELSEIF, TokenKind.END, TokenKind.EOF})
                    branches.append(IfBranch(econd, ebody))
                    continue
                else_body = self._parse_statements({TokenKind.END, TokenKind.EOF})
                break
            break

        self._expect(TokenKind.END, "'end'")
        return IfStmt(if_tok.line, if_tok.column, branches, else_body, tags=tags)

    def _switch_stmt(self, tags: list[str]) -> SwitchStmt:
        tok = self._expect(TokenKind.SWITCH, "'switch'")
        expr = self._expression()
        self._match(TokenKind.DO)  # Optional `do` after switch expr
        self._skip_separators()

        cases: list[SwitchCase] = []
        default_body: list[Stmt] | None = None

        while not self._check_any({TokenKind.END, TokenKind.EOF}):
            if self._match(TokenKind.CASE):
                values = self._expr_list()
                if not (self._match(TokenKind.COLON) or self._match(TokenKind.THEN)):
                    # Allow newline right after case values too
                    if not self._at_separator():
                        raise self._error("expected ':' or 'then' after case value", self._peek())
                body = self._parse_statements({TokenKind.CASE, TokenKind.DEFAULT, TokenKind.END, TokenKind.EOF})
                cases.append(SwitchCase(values, body))
                continue
            if self._match(TokenKind.DEFAULT):
                self._match(TokenKind.COLON) or self._match(TokenKind.THEN)
                default_body = self._parse_statements({TokenKind.CASE, TokenKind.DEFAULT, TokenKind.END, TokenKind.EOF})
                continue
            raise self._error("expected 'case', 'default', or 'end' inside switch", self._peek())

        self._expect(TokenKind.END, "'end'")
        return SwitchStmt(tok.line, tok.column, expr, cases, default_body, tags=tags)

    def _while_stmt(self, tags: list[str]) -> WhileStmt:
        tok = self._expect(TokenKind.WHILE, "'while'")
        cond = self._expression()
        self._skip_newlines()
        self._expect(TokenKind.DO, "'do'")
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return WhileStmt(tok.line, tok.column, cond, body, tags=tags)

    def _repeat_stmt(self, tags: list[str]) -> RepeatStmt:
        tok = self._expect(TokenKind.REPEAT, "'repeat'")
        body = self._parse_statements({TokenKind.UNTIL, TokenKind.EOF})
        self._expect(TokenKind.UNTIL, "'until'")
        cond = self._expression()
        return RepeatStmt(tok.line, tok.column, body, cond, tags=tags)

    def _for_stmt(self, tags: list[str]) -> ForNumericStmt | ForInStmt:
        tok = self._expect(TokenKind.FOR, "'for'")
        first_tok = self._peek()
        if first_tok.kind != TokenKind.IDENT:
            raise self._error("expected a loop variable name after 'for'", first_tok)
        self._advance()

        if self._match(TokenKind.EQUAL):
            start = self._expression()
            self._expect(TokenKind.COMMA, "','")
            stop = self._expression()
            step = None
            if self._match(TokenKind.COMMA):
                step = self._expression()
            self._skip_newlines()
            self._expect(TokenKind.DO, "'do'")
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return ForNumericStmt(tok.line, tok.column, first_tok.value, start, stop, step, body, tags=tags)

        var_names = [first_tok.value]
        while self._match(TokenKind.COMMA):
            vtok = self._peek()
            if vtok.kind != TokenKind.IDENT:
                raise self._error("expected a loop variable name", vtok)
            self._advance()
            var_names.append(vtok.value)
        self._expect(TokenKind.IN, "'in'")
        iterable = self._expression()
        self._skip_newlines()
        self._expect(TokenKind.DO, "'do'")
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return ForInStmt(tok.line, tok.column, var_names, iterable, body, tags=tags)

    def _parse_delay_expr(self) -> DelayExpr:
        tok = self._expect(TokenKind.DELAY, "'delay'")
        self._expect(TokenKind.LPAREN, "'('")
        self._skip_newlines()
        duration = self._expression()
        self._skip_newlines()

        if self._match(TokenKind.COMMA):
            body = self._parse_statements({TokenKind.RPAREN, TokenKind.EOF})
            self._expect(TokenKind.RPAREN, "')'")
            return DelayExpr(tok.line, tok.column, duration, body)

        self._expect(TokenKind.RPAREN, "')'")
        self._skip_newlines()
        self._expect(TokenKind.DO, "'do'")
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return DelayExpr(tok.line, tok.column, duration, body)

    def _try_stmt(self, tags: list[str]) -> TryStmt:
        tok = self._expect(TokenKind.TRY, "'try'")
        try_body = self._parse_statements({TokenKind.CATCH, TokenKind.FINALLY, TokenKind.END, TokenKind.EOF})
        catch_var = None
        catch_body = None
        finally_body = None

        if self._match(TokenKind.CATCH):
            if self._check(TokenKind.IDENT):
                if self._peek(1).kind in (TokenKind.NEWLINE, TokenKind.SEMICOLON, TokenKind.END, TokenKind.FINALLY):
                    catch_var = self._advance().value
            catch_body = self._parse_statements({TokenKind.FINALLY, TokenKind.END, TokenKind.EOF})

        if self._match(TokenKind.FINALLY):
            finally_body = self._parse_statements({TokenKind.END, TokenKind.EOF})

        if catch_body is None and finally_body is None:
            raise self._error("expected 'catch' or 'finally' after 'try' block", self._peek())

        self._expect(TokenKind.END, "'end'")
        return TryStmt(tok.line, tok.column, try_body, catch_var, catch_body, finally_body, tags=tags)

    def _throw_stmt(self, tags: list[str]) -> ThrowStmt:
        tok = self._expect(TokenKind.THROW, "'throw'")
        val = self._expression()
        return ThrowStmt(tok.line, tok.column, val, tags=tags)

    def _with_stmt(self, tags: list[str]) -> WithStmt:
        tok = self._expect(TokenKind.WITH, "'with'")
        expr = self._expression()
        alias = None
        if self._match(TokenKind.AS):
            name_tok = self._peek()
            if name_tok.kind != TokenKind.IDENT:
                raise self._error("expected a variable name after 'as'", name_tok)
            self._advance()
            alias = name_tok.value
        self._skip_newlines()
        self._expect(TokenKind.DO, "'do'")
        body = self._parse_statements({TokenKind.END, TokenKind.EOF})
        self._expect(TokenKind.END, "'end'")
        return WithStmt(tok.line, tok.column, expr, alias, body, tags=tags)

    def _return_stmt(self, tags: list[str]) -> ReturnStmt:
        tok = self._expect(TokenKind.RETURN, "'return'")
        if self._at_stmt_end():
            return ReturnStmt(tok.line, tok.column, [], tags=tags)
        values = self._expr_list()
        return ReturnStmt(tok.line, tok.column, values, tags=tags)

    def _self_return_stmt(self, tags: list[str]) -> SelfReturnStmt:
        tok = self._expect(TokenKind.SELF_RETURN, "'selfReturn'")
        if self._at_stmt_end():
            return SelfReturnStmt(tok.line, tok.column, [], tags=tags)
        values = self._expr_list()
        return SelfReturnStmt(tok.line, tok.column, values, tags=tags)

    def _expr_list(self) -> list[Expr]:
        exprs = [self._expression()]
        while self._match(TokenKind.COMMA):
            self._skip_newlines()
            exprs.append(self._expression())
        return exprs

    def _at_stmt_end(self) -> bool:
        return self._peek().kind in (
            TokenKind.NEWLINE,
            TokenKind.SEMICOLON,
            TokenKind.EOF,
            TokenKind.END,
            TokenKind.ELSE,
            TokenKind.ELSEIF,
            TokenKind.UNTIL,
            TokenKind.CATCH,
            TokenKind.FINALLY,
            TokenKind.CASE,
            TokenKind.DEFAULT,
            TokenKind.RPAREN,
        )

    # --- Expressions ---

    def _expression(self):
        return self._or()

    def _or(self):
        left = self._and()
        while self._check(TokenKind.OR):
            op = self._advance()
            right = self._and()
            left = Binary(op.line, op.column, "or", left, right)
        return left

    def _and(self):
        left = self._not()
        while self._check(TokenKind.AND):
            op = self._advance()
            right = self._not()
            left = Binary(op.line, op.column, "and", left, right)
        return left

    def _not(self):
        if self._check(TokenKind.NOT):
            op = self._advance()
            expr = self._not()
            return Unary(op.line, op.column, "not", expr)
        return self._comparison()

    def _comparison(self):
        left = self._concat()
        while True:
            tok = self._peek()
            if tok.kind in _COMP_OPS:
                self._advance()
                right = self._concat()
                left = Binary(tok.line, tok.column, _COMP_OPS[tok.kind], left, right)
                continue
            if tok.kind == TokenKind.IN:
                self._advance()
                right = self._concat()
                left = Binary(tok.line, tok.column, "in", left, right)
                continue
            if tok.kind == TokenKind.NOT and self._check_at(1, TokenKind.IN):
                self._advance()
                self._advance()
                right = self._concat()
                left = Binary(tok.line, tok.column, "not in", left, right)
                continue
            break
        return left

    def _concat(self):
        left = self._additive()
        while self._check(TokenKind.DOTDOT):
            op = self._advance()
            right = self._additive()
            left = Binary(op.line, op.column, "..", left, right)
        return left

    def _additive(self):
        left = self._multiplicative()
        while self._peek().kind in (TokenKind.PLUS, TokenKind.MINUS):
            op = self._advance()
            right = self._multiplicative()
            left = Binary(op.line, op.column, op.value, left, right)
        return left

    def _multiplicative(self):
        left = self._unary()
        while self._peek().kind in (
            TokenKind.STAR,
            TokenKind.SLASH,
            TokenKind.SLASHSLASH,
            TokenKind.PERCENT,
        ):
            op = self._advance()
            right = self._unary()
            left = Binary(op.line, op.column, op.value, left, right)
        return left

    def _unary(self):
        tok = self._peek()
        if tok.kind in (TokenKind.PLUS, TokenKind.MINUS):
            self._advance()
            expr = self._unary()
            return Unary(tok.line, tok.column, tok.value, expr)
        return self._power()

    def _power(self):
        left = self._postfix()
        if self._check(TokenKind.STARSTAR):
            op = self._advance()
            right = self._unary()
            return Binary(op.line, op.column, "**", left, right)
        return left

    def _postfix(self):
        expr = self._primary()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.LPAREN:
                self._advance()
                args: list[Expr] = []
                kwargs: list[tuple[str, Expr]] = []
                self._skip_newlines()
                if not self._check(TokenKind.RPAREN):
                    while True:
                        self._skip_newlines()
                        # Keyword argument: `name = expr`
                        if (
                            self._peek().kind in (TokenKind.IDENT, TokenKind.TYPE)
                            and self._check_at(1, TokenKind.EQUAL)
                        ):
                            kw_name = str(self._advance().value)
                            self._advance()  # '='
                            kw_val = self._expression()
                            kwargs.append((kw_name, kw_val))
                        else:
                            if kwargs:
                                raise self._error(
                                    "positional argument cannot follow keyword argument",
                                    self._peek(),
                                )
                            args.append(self._expression())
                        self._skip_newlines()
                        if self._match(TokenKind.COMMA):
                            self._skip_newlines()
                            if self._check(TokenKind.RPAREN):
                                break
                            continue
                        break
                self._expect(TokenKind.RPAREN, "')'")
                expr = CallExpr(tok.line, tok.column, expr, args, kwargs)
                continue

            if tok.kind == TokenKind.LBRACK:
                self._advance()
                self._skip_newlines()
                index = self._expression()
                self._skip_newlines()
                self._expect(TokenKind.RBRACK, "']'")
                expr = IndexExpr(tok.line, tok.column, expr, index)
                continue

            if tok.kind == TokenKind.DOT:
                self._advance()
                member_tok = self._peek()
                if member_tok.kind in (
                    TokenKind.IDENT,
                    TokenKind.TYPE,
                    TokenKind.NEW,
                    TokenKind.DEFAULT,
                    TokenKind.FROM,
                    TokenKind.IN,
                    TokenKind.AS,
                    TokenKind.WITH,
                    TokenKind.END,
                ):
                    self._advance()
                    member_name = str(member_tok.value) if member_tok.value is not None else member_tok.kind.name.lower()
                else:
                    raise self._error("expected a property name after '.'", member_tok)
                all_parents = False
                if member_name == "Parent" and self._check(TokenKind.STAR):
                    self._advance()
                    all_parents = True
                expr = MemberExpr(member_tok.line, member_tok.column, expr, member_name, all_parents)
                continue

            if tok.kind == TokenKind.HASH:
                self._advance()
                mode_tok = self._peek()
                if mode_tok.kind in (TokenKind.IDENT, TokenKind.TYPE):
                    self._advance()
                    mode = str(mode_tok.value).lower()
                else:
                    raise self._error("expected a conversion suffix after '#'", mode_tok)
                expr = ConvertExpr(tok.line, tok.column, expr, mode)
                continue

            if tok.kind == TokenKind.ROOT and self._root_depth == 0:
                self._advance()
                self._root_depth += 1
                try:
                    radicand = self._expression()
                    self._expect(TokenKind.ROOT, "'\\/'")
                finally:
                    self._root_depth -= 1
                expr = RootExpr(tok.line, tok.column, expr, radicand)
                continue

            break
        return expr

    def _primary(self):
        tok = self._peek()
        if tok.kind == TokenKind.STRING:
            self._advance()
            return Literal(tok.line, tok.column, "string", tok.value)
        if tok.kind == TokenKind.INT:
            self._advance()
            return Literal(tok.line, tok.column, "int", tok.value)
        if tok.kind == TokenKind.FLOAT:
            self._advance()
            return Literal(tok.line, tok.column, "float", tok.value)
        if tok.kind == TokenKind.TRUE:
            self._advance()
            return Literal(tok.line, tok.column, "bool", True)
        if tok.kind == TokenKind.FALSE:
            self._advance()
            return Literal(tok.line, tok.column, "bool", False)
        if tok.kind == TokenKind.NULL:
            self._advance()
            return Literal(tok.line, tok.column, "null", None)
        if tok.kind == TokenKind.TEMPLATE:
            self._advance()
            return self._template(tok)
        if tok.kind == TokenKind.THIS:
            self._advance()
            return ThisExpr(tok.line, tok.column)
        if tok.kind == TokenKind.SUPER:
            self._advance()
            return SuperExpr(tok.line, tok.column)
        if tok.kind == TokenKind.NEW:
            # Optional `new ClassName(...)` syntax
            self._advance()
            return self._primary()
        if tok.kind == TokenKind.DELAY:
            return self._parse_delay_expr()

        if tok.kind == TokenKind.FUNCTION or (
            tok.kind == TokenKind.IDENT and tok.value == "fn" and self._check_at(1, TokenKind.LPAREN)
        ):
            self._advance()
            params = self._parse_params()
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return FuncExpr(tok.line, tok.column, params, body)

        if tok.kind == TokenKind.VOID and (
            self._check_at(1, TokenKind.FUNCTION)
            or (self._check_at(1, TokenKind.IDENT) and self._peek(1).value == "fn")
        ):
            self._advance()
            self._advance()
            params = self._parse_params()
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return FuncExpr(tok.line, tok.column, params, body, is_void=True)

        if tok.kind == TokenKind.TYPE and (
            self._check_at(1, TokenKind.FUNCTION)
            or (self._check_at(1, TokenKind.IDENT) and self._peek(1).value == "fn")
        ):
            ret_type = tok.value
            self._advance()
            self._advance()
            params = self._parse_params()
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return FuncExpr(tok.line, tok.column, params, body, return_type=ret_type)

        if tok.kind == TokenKind.TYPE:
            self._advance()
            return Name(tok.line, tok.column, str(tok.value))

        if tok.kind == TokenKind.IDENT:
            self._advance()
            return Name(tok.line, tok.column, tok.value)

        if tok.kind == TokenKind.ROOT:
            self._advance()
            self._root_depth += 1
            try:
                inner = self._expression()
                self._expect(TokenKind.ROOT, "'\\/'")
            finally:
                self._root_depth -= 1
            return RootExpr(tok.line, tok.column, None, inner)

        if tok.kind == TokenKind.LPAREN:
            self._advance()
            saved_depth = self._root_depth
            self._root_depth = 0
            try:
                self._skip_newlines()
                expr = self._expression()
                self._skip_newlines()
                self._expect(TokenKind.RPAREN, "')'")
            finally:
                self._root_depth = saved_depth
            return expr

        if tok.kind == TokenKind.LBRACE:
            return self._table()

        raise self._error("expected a value", tok)

    def _template(self, token: Token) -> Template:
        parts = []
        for part in token.value:
            if part[0] == "text":
                parts.append(("text", part[1]))
                continue
            _, source, line, column = part
            inner_tokens = Lexer(source, self.filename, line, column).tokenize()
            nested = Parser(inner_tokens, self.filename)
            nested._skip_separators()
            if nested._check(TokenKind.EOF):
                raise OlitinError("expected code or an expression inside {}", line, column, self.filename)
            stmts = nested._parse_statements({TokenKind.EOF})
            parts.append(("code", stmts))
        return Template(token.line, token.column, parts)

    def _table(self) -> TableExpr:
        brace = self._expect(TokenKind.LBRACE, "'{'")
        fields = []
        self._skip_newlines()
        if self._match(TokenKind.RBRACE):
            return TableExpr(brace.line, brace.column, fields)
        while True:
            self._skip_newlines()
            if self._check(TokenKind.LBRACK):
                self._advance()
                key = self._expression()
                self._expect(TokenKind.RBRACK, "']'")
                self._expect(TokenKind.EQUAL, "'='")
                value = self._expression()
                fields.append(("index", key, value))
            elif self._check(TokenKind.IDENT) and self._check_at(1, TokenKind.EQUAL):
                name = self._advance()
                self._advance()
                value = self._expression()
                fields.append(("name", name.value, value))
            else:
                fields.append(("item", self._expression()))
            self._skip_newlines()
            if self._match(TokenKind.COMMA) or self._match(TokenKind.SEMICOLON):
                self._skip_newlines()
                if self._check(TokenKind.RBRACE):
                    break
                continue
            break
        self._expect(TokenKind.RBRACE, "'}'")
        return TableExpr(brace.line, brace.column, fields)

    def _at_separator(self) -> bool:
        return self._peek().kind in (TokenKind.NEWLINE, TokenKind.SEMICOLON)

    def _skip_separators(self) -> None:
        while self._at_separator():
            self._advance()

    def _skip_newlines(self) -> None:
        while self._check(TokenKind.NEWLINE):
            self._advance()

    def _match(self, kind: TokenKind) -> bool:
        if self._check(kind):
            self._advance()
            return True
        return False

    def _expect(self, kind: TokenKind, label: str) -> Token:
        tok = self._peek()
        if tok.kind != kind:
            raise self._error(f"expected {label}", tok)
        return self._advance()

    def _check(self, kind: TokenKind) -> bool:
        return self._peek().kind == kind

    def _check_any(self, kinds: set[TokenKind]) -> bool:
        return self._peek().kind in kinds

    def _check_at(self, offset: int, kind: TokenKind) -> bool:
        return self._peek(offset).kind == kind

    def _peek(self, offset: int = 0) -> Token:
        index = self.index + offset
        if index >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[index]

    def _advance(self) -> Token:
        tok = self._peek()
        if tok.kind != TokenKind.EOF:
            self.index += 1
        return tok

    def _error(self, message: str, token: Token) -> OlitinError:
        found = _describe(token)
        return OlitinError(f"{message}, found {found}", token.line, token.column, self.filename)


def _describe(token: Token) -> str:
    if token.kind == TokenKind.IDENT:
        return f"'{token.value}'"
    if token.kind == TokenKind.TYPE:
        return f"'{token.value}'"
    if token.kind == TokenKind.INT:
        return str(token.value)
    if token.kind == TokenKind.FLOAT:
        return repr(token.value)
    if token.kind == TokenKind.STRING:
        return "a string"
    return _SPELLING.get(token.kind, token.kind.name.lower())
