"""Parse Olitin v0.5.4: -?-, import, custom type locking, situational comments, @Tag aliases, OOP, lambdas."""

from olitin.ast import (
    Assign,
    Binary,
    BreakStmt,
    CallExpr,
    ChoiceExpr,
    ClassDecl,
    ContinueStmt,
    ConvertExpr,
    Declare,
    DeferStmt,
    DelayExpr,
    DoStmt,
    EnumDecl,
    EnumMemberDecl,
    Expr,
    ExprStmt,
    ForInStmt,
    ForNumericStmt,
    FuncDecl,
    FuncExpr,
    IfBranch,
    IfStmt,
    ImportStmt,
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
    SituationalBinary,
    SituationalExpr,
    SituationalStmt,
    Stmt,
    StructDecl,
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

_TAG_ALIASES = {
    "NoNullable": "NoNullable",
    "NN": "NoNullable",
    "NoAssignCancel": "NoAssignCancel",
    "NAC": "NoAssignCancel",
    "NoPrintCancel": "NoPrintCancel",
    "NPC": "NoPrintCancel",
    "NoSelfReturnEffect": "NoSelfReturnEffect",
    "NSRE": "NoSelfReturnEffect",
    "SituationalCommentErrorState": "SituationalCommentErrorState",
    "SCES": "SituationalCommentErrorState",
    "Override": "Override",
    "Ovr": "Override",
    "Final": "Final",
    "Fin": "Final",
    "Abstract": "Abstract",
    "Abs": "Abstract",
    "Static": "Static",
    "Stat": "Static",
    "Protected": "Protected",
    "Prot": "Protected",
    "Cache": "Cache",
    "Cch": "Cache",
    "Deprecated": "Deprecated",
    "Dep": "Deprecated",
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
    TokenKind.BIT_AND_EQUAL: "&=",
    TokenKind.BIT_OR_EQUAL: "\\|=",
    TokenKind.BIT_XOR_EQUAL: "^=",
    TokenKind.LSHIFT_EQUAL: "<<=",
    TokenKind.RSHIFT_EQUAL: ">>=",
    TokenKind.QMARK_QMARK_EQUAL: "??=",
}

_COMP_OPS = {
    TokenKind.EQEQ: "==",
    TokenKind.BANGEQ: "!=",
    TokenKind.LT: "<",
    TokenKind.LTE: "<=",
    TokenKind.GT: ">",
    TokenKind.GTE: ">=",
}

_INLINE_SUFFIX_OPS = {
    TokenKind.DOTDOT: "..",
    TokenKind.PLUS: "+",
    TokenKind.MINUS: "-",
    TokenKind.STAR: "*",
    TokenKind.SLASH: "/",
    TokenKind.SLASHSLASH: "//",
    TokenKind.PERCENT: "%",
    TokenKind.STARSTAR: "**",
    TokenKind.EQEQ: "==",
    TokenKind.BANGEQ: "!=",
    TokenKind.LT: "<",
    TokenKind.LTE: "<=",
    TokenKind.GT: ">",
    TokenKind.GTE: ">=",
    TokenKind.AND: "and",
    TokenKind.OR: "or",
    TokenKind.QMARK_QMARK: "??",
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
    TokenKind.ARROW: "'=>'",
    TokenKind.CHOICE: "'-?-'",
    TokenKind.QMARK_QMARK: "'??'",
    TokenKind.QMARK_QMARK_EQUAL: "'??='",
    TokenKind.QMARK_DOT: "'?.'",
    TokenKind.QMARK_LBRACK: "'?['",
    TokenKind.SIT_LINE: "a situational comment",
    TokenKind.SIT_INLINE: "an inline situational comment",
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
    TokenKind.STRUCT: "'struct'",
    TokenKind.ENUM: "'enum'",
    TokenKind.DEFER: "'defer'",
    TokenKind.SWITCH: "'switch'",
    TokenKind.CASE: "'case'",
    TokenKind.DEFAULT: "'default'",
    TokenKind.IMPORT: "'import'",
    TokenKind.PYIMPORT: "'pyimport'",
    TokenKind.FROM: "'from'",
}

_MEMBER_NAME_KINDS = {
    TokenKind.IDENT,
    TokenKind.TYPE,
    TokenKind.NEW,
    TokenKind.DEFAULT,
    TokenKind.FROM,
    TokenKind.IN,
    TokenKind.AS,
    TokenKind.WITH,
    TokenKind.END,
    TokenKind.ENUM,
    TokenKind.STRUCT,
    TokenKind.DEFER,
    TokenKind.IMPORT,
}


class Parser:
    def __init__(self, tokens: list[Token], filename: str = "<stdin>", *, sces_active: bool = False):
        self.tokens = tokens
        self.filename = filename
        self.index = 0
        self._root_depth = 0
        self._sces_active = sces_active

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

    def _parse_tags(self) -> tuple[list[str], dict[str, str]]:
        tags: list[str] = []
        tag_args: dict[str, str] = {}
        while self._check(TokenKind.AT):
            at_tok = self._advance()
            name_tok = self._peek()
            if name_tok.kind != TokenKind.IDENT:
                raise self._error("expected a tag name after '@'", name_tok)
            self._advance()
            raw_name = str(name_tok.value)
            canonical = _TAG_ALIASES.get(raw_name)
            if canonical is None:
                raise OlitinError(
                    f"unknown tag '@{raw_name}'",
                    at_tok.line,
                    at_tok.column,
                    self.filename,
                )
            tags.append(canonical)
            if self._check(TokenKind.LPAREN):
                self._advance()
                self._skip_newlines()
                msg_tok = self._expect(TokenKind.STRING, "a string message inside tag parentheses")
                self._skip_newlines()
                self._expect(TokenKind.RPAREN, "')'")
                tag_args[canonical] = str(msg_tok.value)
            self._skip_separators()
        return tags, tag_args

    def _statement(self) -> Stmt:
        tags, tag_args = self._parse_tags()
        prev_sces = self._sces_active
        if "SituationalCommentErrorState" in tags:
            self._sces_active = True
        try:
            stmt = self._parse_statement_body(tags, tag_args)
            if tag_args and not getattr(stmt, "tag_args", None):
                stmt.tag_args = tag_args
            return stmt
        finally:
            self._sces_active = prev_sces

    def _parse_statement_body(self, tags: list[str], tag_args: dict[str, str]) -> Stmt:
        tok = self._peek()

        if tok.kind == TokenKind.SIT_LINE:
            return self._situational_line_stmt(tags, tag_args)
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
        if tok.kind == TokenKind.DEFER:
            return self._defer_stmt(tags)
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
            return BreakStmt(tok.line, tok.column, tags=tags, tag_args=tag_args)
        if tok.kind == TokenKind.CONTINUE:
            self._advance()
            return ContinueStmt(tok.line, tok.column, tags=tags, tag_args=tag_args)

        if self._starts_import_or_pyimport():
            return self._import_or_pyimport_stmt(tags, tag_args)

        if self._starts_class_decl():
            return self._class_decl(tags, tag_args)

        if self._starts_struct_decl():
            return self._struct_decl(tags, tag_args)

        if self._starts_enum_decl():
            return self._enum_decl(tags, tag_args)

        if self._starts_function_decl():
            return self._func_decl(tags, tag_args)

        if self._starts_declaration():
            return self._declare_stmt(tags, tag_args)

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
            return Assign(expr.line, expr.column, targets, "=", values, tags=tags, tag_args=tag_args)

        op_tok = self._peek()
        if op_tok.kind in _ASSIGN_OPS:
            if not isinstance(expr, (Name, IndexExpr, MemberExpr)):
                raise self._error("invalid assignment target", op_tok)
            self._advance()
            op = _ASSIGN_OPS[op_tok.kind]
            values = self._expr_list() if op == "=" else [self._expression()]
            return Assign(expr.line, expr.column, [expr], op, values, tags=tags, tag_args=tag_args)

        return ExprStmt(expr.line, expr.column, expr, tags=tags, tag_args=tag_args)

    # --- Situational Comments ---

    def _parse_sit_condition(self, cond_src: str | None, cond_line: int, cond_col: int) -> Expr | None:
        if cond_src is None:
            return None
        if not cond_src.strip():
            raise OlitinError("empty condition in situational comment", cond_line, cond_col, self.filename)
        c_tokens = Lexer(cond_src, self.filename, cond_line, cond_col).tokenize()
        c_parser = Parser(c_tokens, self.filename, sces_active=self._sces_active)
        c_parser._skip_newlines()
        cond_expr = c_parser._expression()
        c_parser._skip_separators()
        if not c_parser._check(TokenKind.EOF):
            raise c_parser._error("unexpected token in situational comment condition", c_parser._peek())
        return cond_expr

    def _situational_line_stmt(self, tags: list[str], tag_args: dict[str, str]) -> SituationalStmt:
        tok = self._advance()
        negated, cond_src, body_src, cond_line, cond_col, body_line, body_col = tok.value
        has_sces = self._sces_active or ("SituationalCommentErrorState" in tags)

        if cond_src is None and not has_sces:
            raise OlitinError(
                "situational comment without a condition requires @SituationalCommentErrorState (@SCES)",
                tok.line,
                tok.column,
                self.filename,
            )

        cond_expr = self._parse_sit_condition(cond_src, cond_line, cond_col)
        body_stmts: list[Stmt] = []
        parse_error = None

        if body_src.strip():
            try:
                b_tokens = Lexer(body_src, self.filename, body_line, body_col).tokenize()
                b_parser = Parser(b_tokens, self.filename, sces_active=has_sces)
                body_stmts = b_parser._parse_statements({TokenKind.EOF})
            except OlitinError as err:
                if has_sces:
                    parse_error = err
                else:
                    raise

        return SituationalStmt(
            tok.line,
            tok.column,
            cond_expr,
            negated,
            body_stmts,
            parse_error=parse_error,
            tags=tags,
            tag_args=tag_args,
        )

    def _parse_sit_inline_expr(self, tok: Token) -> SituationalExpr:
        negated, cond_src, body_src, cond_line, cond_col, body_line, body_col = tok.value
        if cond_src is None and not self._sces_active:
            raise OlitinError(
                "inline situational comment without a condition requires @SituationalCommentErrorState (@SCES)",
                tok.line,
                tok.column,
                self.filename,
            )
        cond_expr = self._parse_sit_condition(cond_src, cond_line, cond_col)
        body_expr = None
        parse_error = None

        if body_src.strip():
            try:
                b_tokens = Lexer(body_src, self.filename, body_line, body_col).tokenize()
                b_parser = Parser(b_tokens, self.filename, sces_active=self._sces_active)
                b_parser._skip_newlines()
                body_expr = b_parser._expression()
                b_parser._skip_separators()
                if not b_parser._check(TokenKind.EOF):
                    raise b_parser._error("unexpected token in inline situational comment", b_parser._peek())
            except OlitinError as err:
                if self._sces_active:
                    parse_error = err
                else:
                    raise

        return SituationalExpr(tok.line, tok.column, cond_expr, negated, body_expr, parse_error=parse_error)

    def _try_parse_sit_inline_suffix(self, left: Expr) -> Expr | None:
        if not self._check(TokenKind.SIT_INLINE):
            return None
        tok = self._peek()
        negated, cond_src, body_src, cond_line, cond_col, body_line, body_col = tok.value
        if not body_src.strip():
            return None

        try:
            b_tokens = Lexer(body_src, self.filename, body_line, body_col).tokenize()
        except OlitinError as err:
            if not self._sces_active:
                raise
            stripped = body_src.lstrip()
            if stripped[:2] in ("..", "==", "!=", "~=", "<=", ">=", "**", "//", "??") or stripped[:1] in "+-*/%<>":
                self._advance()
                cond_expr = self._parse_sit_condition(cond_src, cond_line, cond_col)
                return SituationalBinary(tok.line, tok.column, left, cond_expr, negated, None, None, parse_error=err)
            return None

        idx = 0
        while idx < len(b_tokens) and b_tokens[idx].kind == TokenKind.NEWLINE:
            idx += 1
        if idx >= len(b_tokens) or b_tokens[idx].kind not in _INLINE_SUFFIX_OPS:
            return None

        self._advance()
        if cond_src is None and not self._sces_active:
            raise OlitinError(
                "inline situational comment without a condition requires @SituationalCommentErrorState (@SCES)",
                tok.line,
                tok.column,
                self.filename,
            )
        cond_expr = self._parse_sit_condition(cond_src, cond_line, cond_col)
        op_str = _INLINE_SUFFIX_OPS[b_tokens[idx].kind]
        right_expr = None
        parse_error = None
        try:
            b_parser = Parser(b_tokens[idx + 1 :], self.filename, sces_active=self._sces_active)
            b_parser._skip_newlines()
            right_expr = b_parser._expression()
            b_parser._skip_separators()
            if not b_parser._check(TokenKind.EOF):
                raise b_parser._error("unexpected token in inline situational comment", b_parser._peek())
        except OlitinError as err:
            if self._sces_active:
                parse_error = err
            else:
                raise
        return SituationalBinary(tok.line, tok.column, left, cond_expr, negated, op_str, right_expr, parse_error=parse_error)

    # --- Imports / Declarations ---

    def _starts_vis_then(self, target_kinds: set[TokenKind]) -> bool:
        tok = self._peek()
        if tok.kind in target_kinds:
            return True
        if tok.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS
        ):
            return self._peek(1).kind in target_kinds
        return False

    def _consume_optional_vis(self) -> str:
        tok = self._peek()
        if tok.kind == TokenKind.LOCAL or (tok.kind == TokenKind.IDENT and tok.value == "l"):
            self._advance()
            return "local"
        if tok.kind == TokenKind.GLOBAL or (tok.kind == TokenKind.IDENT and tok.value == "g"):
            self._advance()
            return "global"
        return "global"

    def _starts_import_or_pyimport(self) -> bool:
        return self._starts_vis_then({TokenKind.IMPORT, TokenKind.PYIMPORT, TokenKind.FROM})

    def _import_or_pyimport_stmt(self, tags: list[str], tag_args: dict[str, str]) -> ImportStmt | PyImportStmt:
        start = self._peek()
        visibility = self._consume_optional_vis()

        if self._match(TokenKind.FROM):
            module = self._parse_dotted_module_name()
            is_py = False
            if self._match(TokenKind.PYIMPORT):
                is_py = True
            elif self._match(TokenKind.IMPORT):
                is_py = False
            else:
                raise self._error("expected 'import' or 'pyimport'", self._peek())

            names: list[tuple[str, str | None]] = []
            grouped = self._match(TokenKind.LPAREN)
            if grouped:
                self._skip_newlines()
            while True:
                if grouped and self._check(TokenKind.RPAREN):
                    break
                nm_tok = self._expect_ident_or_type("a symbol name")
                alias = None
                if self._match(TokenKind.AS):
                    alias = str(self._expect_ident_or_type("an alias").value)
                names.append((str(nm_tok.value), alias))
                if grouped:
                    self._skip_newlines()
                if not self._match(TokenKind.COMMA):
                    break
                if grouped:
                    self._skip_newlines()
            if grouped:
                self._skip_newlines()
                self._expect(TokenKind.RPAREN, "')'")
            if is_py:
                return PyImportStmt(start.line, start.column, module, None, names, visibility, tags=tags, tag_args=tag_args)
            return ImportStmt(start.line, start.column, module, None, names, visibility, tags=tags, tag_args=tag_args)

        if self._match(TokenKind.PYIMPORT):
            module = self._parse_dotted_module_name()
            alias = None
            if self._match(TokenKind.AS):
                alias = str(self._expect_ident_or_type("an alias").value)
            return PyImportStmt(start.line, start.column, module, alias, None, visibility, tags=tags, tag_args=tag_args)

        self._expect(TokenKind.IMPORT, "'import'")
        module = self._parse_dotted_module_name()
        alias = None
        if self._match(TokenKind.AS):
            alias = str(self._expect_ident_or_type("an alias").value)
        return ImportStmt(start.line, start.column, module, alias, None, visibility, tags=tags, tag_args=tag_args)

    def _parse_dotted_module_name(self) -> str:
        first = self._expect_ident_or_type("a module name")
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
        return self._starts_vis_then({TokenKind.CLASS})

    def _starts_struct_decl(self) -> bool:
        return self._starts_vis_then({TokenKind.STRUCT})

    def _starts_enum_decl(self) -> bool:
        return self._starts_vis_then({TokenKind.ENUM})

    def _parse_type_members(self, kind_label: str) -> tuple[list[Declare], list[FuncDecl]]:
        fields: list[Declare] = []
        methods: list[FuncDecl] = []
        self._skip_separators()
        while not self._check_any({TokenKind.END, TokenKind.EOF}):
            member_tags, member_tag_args = self._parse_tags()
            if self._starts_function_decl():
                methods.append(self._func_decl(member_tags, member_tag_args))
            elif self._starts_declaration():
                fields.append(self._declare_stmt(member_tags, member_tag_args))
            else:
                raise self._error(f"expected a field or method inside {kind_label}", self._peek())
            if self._check_any({TokenKind.END, TokenKind.EOF}):
                break
            if not self._at_separator():
                raise self._error(f"expected a new line or ';' after {kind_label} member", self._peek())
            self._skip_separators()
        return fields, methods

    def _class_decl(self, tags: list[str], tag_args: dict[str, str]) -> ClassDecl:
        start = self._peek()
        visibility = self._consume_optional_vis()
        self._expect(TokenKind.CLASS, "'class'")
        name_tok = self._expect(TokenKind.IDENT, "a class name")
        parent_name = None
        if self._match(TokenKind.EXTENDS):
            parent_name = self._expect(TokenKind.IDENT, "a parent class name").value

        fields, methods = self._parse_type_members("class")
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
            tag_args=tag_args,
        )

    def _struct_decl(self, tags: list[str], tag_args: dict[str, str]) -> StructDecl:
        start = self._peek()
        visibility = self._consume_optional_vis()
        self._expect(TokenKind.STRUCT, "'struct'")
        name_tok = self._expect(TokenKind.IDENT, "a struct name")
        fields, methods = self._parse_type_members("struct")
        self._expect(TokenKind.END, "'end'")
        return StructDecl(
            start.line,
            start.column,
            name_tok.value,
            visibility,
            fields,
            methods,
            tags=tags,
            tag_args=tag_args,
        )

    def _enum_decl(self, tags: list[str], tag_args: dict[str, str]) -> EnumDecl:
        start = self._peek()
        visibility = self._consume_optional_vis()
        self._expect(TokenKind.ENUM, "'enum'")
        name_tok = self._expect(TokenKind.IDENT, "an enum name")

        brace_mode = self._match(TokenKind.LBRACE)
        close_kind = TokenKind.RBRACE if brace_mode else TokenKind.END
        members: list[EnumMemberDecl] = []

        self._skip_separators()
        while not self._check_any({close_kind, TokenKind.EOF}):
            m_tok = self._expect(TokenKind.IDENT, "an enum member name")
            val_expr = None
            if self._match(TokenKind.EQUAL):
                val_expr = self._expression()
            members.append(EnumMemberDecl(m_tok.line, m_tok.column, m_tok.value, val_expr))
            if self._match(TokenKind.COMMA):
                self._skip_separators()
                continue
            if self._at_separator():
                self._skip_separators()
                continue
            if self._check(close_kind):
                break
            raise self._error(
                f"expected ',', new line, or {'}' if brace_mode else 'end'} in enum",
                self._peek(),
            )

        self._expect(close_kind, "'}'" if brace_mode else "'end'")
        return EnumDecl(
            start.line,
            start.column,
            name_tok.value,
            visibility,
            members,
            tags=tags,
            tag_args=tag_args,
        )

    def _defer_stmt(self, tags: list[str]) -> DeferStmt:
        tok = self._expect(TokenKind.DEFER, "'defer'")
        if self._match(TokenKind.DO):
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return DeferStmt(tok.line, tok.column, body, tags=tags)
        expr = self._expression()
        return DeferStmt(tok.line, tok.column, [ExprStmt(expr.line, expr.column, expr)], tags=tags)

    def _is_fn_kw(self, offset: int) -> bool:
        t = self._peek(offset)
        return t.kind == TokenKind.FUNCTION or (t.kind == TokenKind.IDENT and t.value == "fn")

    def _starts_function_decl(self) -> bool:
        offset = 0
        t = self._peek(offset)

        if self._is_fn_kw(offset) and self._peek(offset + 1).kind == TokenKind.IDENT:
            return True

        if t.kind in (TokenKind.LOCAL, TokenKind.GLOBAL) or (
            t.kind == TokenKind.IDENT and t.value in _SHORT_VIS
        ):
            offset += 1
            t = self._peek(offset)
            if self._is_fn_kw(offset) and self._peek(offset + 1).kind == TokenKind.IDENT:
                return True

        if t.kind in (TokenKind.TYPE, TokenKind.VOID, TokenKind.IDENT):
            if self._is_fn_kw(offset + 1) and self._peek(offset + 2).kind == TokenKind.IDENT:
                return True

        return False

    def _is_var_kw_at(self, offset: int) -> bool:
        t = self._peek(offset)
        if t.kind == TokenKind.VARIABLE:
            return True
        if t.kind == TokenKind.IDENT and t.value == "v" and self._peek(offset + 1).kind == TokenKind.IDENT:
            return True
        return False

    def _starts_declaration(self) -> bool:
        tok = self._peek()
        if tok.kind in (TokenKind.LOCAL, TokenKind.GLOBAL, TokenKind.CONST, TokenKind.VARIABLE):
            return True

        if tok.kind == TokenKind.TYPE:
            nxt = self._peek(1)
            if nxt.kind in (TokenKind.DOT, TokenKind.QMARK_DOT, TokenKind.LBRACK, TokenKind.QMARK_LBRACK, TokenKind.LPAREN, TokenKind.EQUAL):
                return False
            return nxt.kind in (TokenKind.VARIABLE, TokenKind.IDENT)

        if tok.kind != TokenKind.IDENT:
            return False

        if self._is_var_kw_at(0):
            return True

        if self._is_var_kw_at(1):
            return True

        offset = 0
        t = self._peek(offset)
        if t.kind == TokenKind.IDENT and t.value in _SHORT_VIS:
            offset += 1
            if self._is_var_kw_at(offset):
                return True
            t = self._peek(offset)

        if t.kind == TokenKind.CONST or (t.kind == TokenKind.IDENT and t.value == "c"):
            offset += 1
            if self._is_var_kw_at(offset):
                return True
            t = self._peek(offset)

        if t.kind in (TokenKind.TYPE, TokenKind.IDENT):
            if self._is_var_kw_at(offset + 1):
                return True

        return False

    def _declare_stmt(self, tags: list[str], tag_args: dict[str, str]) -> Declare:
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
            if not (self._peek(1).kind == TokenKind.IDENT and self._peek(1).value not in ("c", "v") and not self._is_var_kw_at(2) and self._peek(1).value not in _SHORT_TYPES):
                self._advance()
                visibility = _SHORT_VIS[tok.value]
                has_vis = True

        tok = self._peek()
        if tok.kind == TokenKind.CONST or (
            tok.kind == TokenKind.IDENT
            and tok.value == "c"
            and (
                self._is_var_kw_at(1)
                or self._peek(1).kind == TokenKind.TYPE
                or (self._peek(1).kind == TokenKind.IDENT and self._is_var_kw_at(2))
            )
        ):
            self._advance()
            const = True

        tok = self._peek()
        if tok.kind == TokenKind.TYPE:
            type_name = tok.value
            self._advance()
        elif tok.kind == TokenKind.IDENT and self._is_var_kw_at(1):
            type_name = _SHORT_TYPES.get(tok.value, tok.value)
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
                raise self._error("expected 'const', a type, 'variable', 'function', 'class', 'struct', or 'enum' after visibility", tok)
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
            tag_args=tag_args,
        )

    def _func_decl(self, tags: list[str], tag_args: dict[str, str]) -> FuncDecl:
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
        elif tok.kind == TokenKind.IDENT and tok.value in _SHORT_VIS and not self._is_fn_kw(0):
            if self._is_fn_kw(1) or self._is_fn_kw(2):
                self._advance()
                visibility = _SHORT_VIS[tok.value]

        tok = self._peek()
        if not self._is_fn_kw(0):
            if tok.kind == TokenKind.VOID:
                self._advance()
                is_void = True
            elif tok.kind == TokenKind.TYPE:
                return_type = tok.value
                self._advance()
            elif tok.kind == TokenKind.IDENT and self._is_fn_kw(1):
                return_type = _SHORT_TYPES.get(tok.value, tok.value)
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
            tag_args=tag_args,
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
                    and self._peek(1).kind in (TokenKind.IDENT, TokenKind.VARIABLE)
                ):
                    p_type = _SHORT_TYPES.get(t.value, t.value)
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
        self._match(TokenKind.DO)
        self._skip_separators()

        cases: list[SwitchCase] = []
        default_body: list[Stmt] | None = None

        while not self._check_any({TokenKind.END, TokenKind.EOF}):
            if self._match(TokenKind.CASE):
                values = self._expr_list()
                if not (self._match(TokenKind.COLON) or self._match(TokenKind.THEN)):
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
        return self._choice()

    def _choice(self):
        left = self._coalesce()
        if not self._check(TokenKind.CHOICE):
            return left
        first_tok = self._peek()
        options = [left]
        while self._match(TokenKind.CHOICE):
            self._skip_newlines()
            options.append(self._coalesce())
        return ChoiceExpr(first_tok.line, first_tok.column, options)

    def _coalesce(self):
        left = self._or()
        while self._check(TokenKind.QMARK_QMARK):
            op = self._advance()
            right = self._or()
            left = Binary(op.line, op.column, "??", left, right)
        return left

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
        left = self._bit_or()
        while True:
            tok = self._peek()
            if tok.kind in _COMP_OPS:
                self._advance()
                right = self._bit_or()
                left = Binary(tok.line, tok.column, _COMP_OPS[tok.kind], left, right)
                continue
            if tok.kind == TokenKind.IN:
                self._advance()
                right = self._bit_or()
                left = Binary(tok.line, tok.column, "in", left, right)
                continue
            if tok.kind == TokenKind.NOT and self._check_at(1, TokenKind.IN):
                self._advance()
                self._advance()
                right = self._bit_or()
                left = Binary(tok.line, tok.column, "not in", left, right)
                continue
            break
        return left

    def _bit_or(self):
        left = self._bit_xor()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.BIT_OR or (tok.kind == TokenKind.IDENT and tok.value == "bor"):
                self._advance()
                right = self._bit_xor()
                left = Binary(tok.line, tok.column, "\\|", left, right)
                continue
            break
        return left

    def _bit_xor(self):
        left = self._bit_and()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.BIT_XOR or (tok.kind == TokenKind.IDENT and tok.value == "bxor"):
                self._advance()
                right = self._bit_and()
                left = Binary(tok.line, tok.column, "^", left, right)
                continue
            break
        return left

    def _bit_and(self):
        left = self._bit_shift()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.BIT_AND or (tok.kind == TokenKind.IDENT and tok.value == "band"):
                self._advance()
                right = self._bit_shift()
                left = Binary(tok.line, tok.column, "&", left, right)
                continue
            break
        return left

    def _bit_shift(self):
        left = self._concat()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.LSHIFT or (tok.kind == TokenKind.IDENT and tok.value == "lshift"):
                self._advance()
                right = self._concat()
                left = Binary(tok.line, tok.column, "<<", left, right)
                continue
            if tok.kind == TokenKind.RSHIFT or (tok.kind == TokenKind.IDENT and tok.value == "rshift"):
                self._advance()
                right = self._concat()
                left = Binary(tok.line, tok.column, ">>", left, right)
                continue
            break
        return left

    def _concat(self):
        left = self._additive()
        while True:
            if self._check(TokenKind.DOTDOT):
                op = self._advance()
                right = self._additive()
                left = Binary(op.line, op.column, "..", left, right)
                continue
            suffix = self._try_parse_sit_inline_suffix(left)
            if suffix is not None:
                left = suffix
                continue
            break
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
        if tok.kind in (TokenKind.PLUS, TokenKind.MINUS, TokenKind.BIT_NOT):
            self._advance()
            expr = self._unary()
            return Unary(tok.line, tok.column, tok.value, expr)
        if tok.kind == TokenKind.IDENT and tok.value == "bnot":
            nxt = self._peek(1)
            if nxt.kind not in (
                TokenKind.EOF, TokenKind.NEWLINE, TokenKind.SEMICOLON,
                TokenKind.COMMA, TokenKind.RPAREN, TokenKind.RBRACK,
                TokenKind.RBRACE, TokenKind.DOT, TokenKind.QMARK_DOT,
                TokenKind.EQUAL,
            ):
                self._advance()
                expr = self._unary()
                return Unary(tok.line, tok.column, "~", expr)
        return self._power()

    def _power(self):
        left = self._postfix()
        if self._check(TokenKind.STARSTAR):
            op = self._advance()
            right = self._unary()
            return Binary(op.line, op.column, "**", left, right)
        return left

    def _parse_call_args(self) -> tuple[list[Expr], list[tuple[str, Expr]]]:
        args: list[Expr] = []
        kwargs: list[tuple[str, Expr]] = []
        self._skip_newlines()
        if not self._check(TokenKind.RPAREN):
            while True:
                self._skip_newlines()
                if (
                    self._peek().kind in (TokenKind.IDENT, TokenKind.TYPE)
                    and self._check_at(1, TokenKind.EQUAL)
                ):
                    kw_name = str(self._advance().value)
                    self._advance()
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
        return args, kwargs

    def _postfix(self):
        expr = self._primary()
        while True:
            tok = self._peek()
            if tok.kind == TokenKind.LPAREN:
                self._advance()
                args, kwargs = self._parse_call_args()
                expr = CallExpr(tok.line, tok.column, expr, args, kwargs, optional=False)
                continue

            if tok.kind in (TokenKind.LBRACK, TokenKind.QMARK_LBRACK):
                optional = tok.kind == TokenKind.QMARK_LBRACK
                self._advance()
                self._skip_newlines()
                index = self._expression()
                self._skip_newlines()
                self._expect(TokenKind.RBRACK, "']'")
                expr = IndexExpr(tok.line, tok.column, expr, index, optional=optional)
                continue

            if tok.kind in (TokenKind.DOT, TokenKind.QMARK_DOT):
                optional = tok.kind == TokenKind.QMARK_DOT
                self._advance()
                if optional and self._check(TokenKind.LPAREN):
                    self._advance()
                    args, kwargs = self._parse_call_args()
                    expr = CallExpr(tok.line, tok.column, expr, args, kwargs, optional=True)
                    continue
                member_tok = self._peek()
                if member_tok.kind in _MEMBER_NAME_KINDS:
                    self._advance()
                    member_name = str(member_tok.value) if member_tok.value is not None else member_tok.kind.name.lower()
                else:
                    raise self._error("expected a property name after '.'", member_tok)
                all_parents = False
                if member_name == "Parent" and self._check(TokenKind.STAR):
                    self._advance()
                    all_parents = True
                expr = MemberExpr(member_tok.line, member_tok.column, expr, member_name, all_parents, optional=optional)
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

    def _is_arrow_params(self) -> bool:
        if self._peek().kind != TokenKind.LPAREN:
            return False
        depth = 0
        offset = 0
        while True:
            t = self._peek(offset)
            if t.kind == TokenKind.EOF:
                return False
            if t.kind == TokenKind.LPAREN:
                depth += 1
            elif t.kind == TokenKind.RPAREN:
                depth -= 1
                if depth == 0:
                    return self._peek(offset + 1).kind == TokenKind.ARROW
            offset += 1

    def _parse_arrow_body(self) -> list[Stmt]:
        if self._match(TokenKind.DO):
            body = self._parse_statements({TokenKind.END, TokenKind.EOF})
            self._expect(TokenKind.END, "'end'")
            return body
        body_expr = self._expression()
        return [ReturnStmt(body_expr.line, body_expr.column, [body_expr])]

    def _primary(self):
        tok = self._peek()
        if tok.kind == TokenKind.SIT_INLINE:
            self._advance()
            return self._parse_sit_inline_expr(tok)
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

        if tok.kind == TokenKind.IDENT and self._check_at(1, TokenKind.ARROW):
            self._advance()
            self._advance()
            param = Param(tok.line, tok.column, tok.value)
            return FuncExpr(tok.line, tok.column, [param], self._parse_arrow_body())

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
            if self._is_arrow_params():
                params = self._parse_params()
                self._expect(TokenKind.ARROW, "'=>'")
                return FuncExpr(tok.line, tok.column, params, self._parse_arrow_body())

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
            nested = Parser(inner_tokens, self.filename, sces_active=self._sces_active)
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
            elif (
                self._peek().kind in (
                    TokenKind.IDENT, TokenKind.TYPE, TokenKind.REPEAT, TokenKind.DELAY,
                    TokenKind.DEFAULT, TokenKind.FROM, TokenKind.IN, TokenKind.AS,
                    TokenKind.NEW, TokenKind.IMPORT, TokenKind.STRUCT, TokenKind.ENUM,
                    TokenKind.DEFER, TokenKind.WITH, TokenKind.END,
                )
                and self._check_at(1, TokenKind.EQUAL)
            ):
                name_tok = self._advance()
                key_name = str(name_tok.value) if name_tok.value is not None else name_tok.kind.name.lower()
                self._advance()
                value = self._expression()
                fields.append(("name", key_name, value))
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
