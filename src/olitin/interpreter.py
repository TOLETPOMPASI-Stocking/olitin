"""Execute Olitin v0.5.1 programs with Level-1 fast-path optimizations."""

import math
from pathlib import Path
import re
import sys
import threading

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
    IfStmt,
    IndexExpr,
    Literal,
    MemberExpr,
    Name,
    Program,
    PyImportStmt,
    RepeatStmt,
    ReturnStmt,
    RootExpr,
    SelfReturnStmt,
    Stmt,
    SuperExpr,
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
from olitin.parser import Parser
from olitin.pybridge import import_python_module, olitin_to_py, py_to_olitin
from olitin.stdlib import AUTO_PROPS, StdLib
from olitin.values import (
    BoundMethod,
    FALSE,
    NULL,
    OlitinClass,
    OlitinFunc,
    OlitinInstance,
    PyObjectValue,
    SuperRef,
    TRUE,
    Table,
    TableFrozenError,
    TaskCancelledSignal,
    TaskHandle,
    VOID,
    Value,
    convert_number_raw,
    first_value,
    format_binding,
    interpolate,
    is_truthy,
    make_int,
    pack_multi,
    unpack_values,
    values_equal,
)


class _ReturnSignal(Exception):
    __slots__ = ("values",)

    def __init__(self, values: list[Value]):
        self.values = values

    @property
    def packed(self) -> Value:
        return pack_multi(self.values)


class _SelfReturnSignal(Exception):
    __slots__ = ("has_value", "values")

    def __init__(self, has_value: bool, values: list[Value]):
        self.has_value = has_value
        self.values = values


class _BreakSignal(Exception):
    pass


class _ContinueSignal(Exception):
    pass


class _PendingSelfReturn:
    __slots__ = ("has_value", "values")

    def __init__(self, has_value: bool, values: list[Value]):
        self.has_value = has_value
        self.values = values


class Binding:
    __slots__ = ("value", "const", "locked_type", "visibility", "no_nullable")

    def __init__(
        self,
        value: Value,
        const: bool,
        locked_type: str | None,
        visibility: str = "global",
        no_nullable: bool = False,
    ):
        self.value = value
        self.const = const
        self.locked_type = locked_type
        self.visibility = visibility
        self.no_nullable = no_nullable


class Scope:
    __slots__ = ("parent", "bindings")

    def __init__(self, parent: "Scope | None" = None):
        self.parent = parent
        self.bindings: dict[str, Binding] = {}

    def root(self) -> "Scope":
        cur = self
        while cur.parent is not None:
            cur = cur.parent
        return cur

    def resolve_binding(self, name: str) -> Binding | None:
        cur: Scope | None = self
        while cur is not None:
            b = cur.bindings.get(name)
            if b is not None:
                return b
            cur = cur.parent
        return None


_PARENT_NUM_RE = re.compile(r"^Parent([1-9][0-9]*)?$")


# --- Static block analysis (cached per AST block for zero-overhead fast loops) ---

def _expr_scan(expr) -> tuple[bool, bool]:
    """Return (uses_this, creates_closure) for an expression."""
    if expr is None:
        return False, False
    t = type(expr)
    if t is Literal or t is Name or t is SuperExpr:
        return False, False
    if t is ThisExpr:
        return True, False
    if t is FuncExpr or t is DelayExpr:
        return False, True
    if t is Binary:
        u1, c1 = _expr_scan(expr.left)
        u2, c2 = _expr_scan(expr.right)
        return (u1 or u2), (c1 or c2)
    if t is Unary:
        return _expr_scan(expr.expr)
    if t is CallExpr:
        u, c = _expr_scan(expr.callee)
        for a in expr.args:
            ua, ca = _expr_scan(a)
            u = u or ua
            c = c or ca
        for _, v in expr.kwargs:
            uv, cv = _expr_scan(v)
            u = u or uv
            c = c or cv
        return u, c
    if t is IndexExpr:
        u1, c1 = _expr_scan(expr.target)
        u2, c2 = _expr_scan(expr.index)
        return (u1 or u2), (c1 or c2)
    if t is MemberExpr:
        return _expr_scan(expr.target)
    if t is ConvertExpr:
        return _expr_scan(expr.expr)
    if t is RootExpr:
        u1, c1 = _expr_scan(expr.degree)
        u2, c2 = _expr_scan(expr.value)
        return (u1 or u2), (c1 or c2)
    if t is TableExpr:
        u = False
        c = False
        for field in expr.fields:
            if field[0] == "item":
                u1, c1 = _expr_scan(field[1])
                u = u or u1
                c = c or c1
            elif field[0] == "name":
                u1, c1 = _expr_scan(field[2])
                u = u or u1
                c = c or c1
            else:
                u1, c1 = _expr_scan(field[1])
                u2, c2 = _expr_scan(field[2])
                u = u or u1 or u2
                c = c or c1 or c2
        return u, c
    if t is Template:
        u = False
        c = False
        for part in expr.parts:
            if part[0] == "code":
                us, cs = _analyze_stmts(part[1])
                u = u or us
                c = c or cs
        return u, c
    return True, True


def _analyze_stmts(stmts: list[Stmt]) -> tuple[bool, bool]:
    """Return (needs_scope, has_closure) for a block of statements."""
    needs_scope = False
    has_closure = False
    for s in stmts:
        t = type(s)
        if t is Declare:
            if s.visibility == "local":
                needs_scope = True
            if s.values:
                for v in s.values:
                    u, c = _expr_scan(v)
                    needs_scope = needs_scope or u
                    has_closure = has_closure or c
        elif t is Assign:
            for tgt in s.targets:
                u, c = _expr_scan(tgt)
                needs_scope = needs_scope or u
                has_closure = has_closure or c
            for v in s.values:
                u, c = _expr_scan(v)
                needs_scope = needs_scope or u
                has_closure = has_closure or c
        elif t is ExprStmt:
            u, c = _expr_scan(s.expr)
            needs_scope = needs_scope or u
            has_closure = has_closure or c
        elif t is ReturnStmt or t is SelfReturnStmt:
            for v in s.values:
                u, c = _expr_scan(v)
                needs_scope = needs_scope or u
                has_closure = has_closure or c
        elif t is IfStmt:
            for br in s.branches:
                u, c = _expr_scan(br.condition)
                needs_scope = needs_scope or u
                has_closure = has_closure or c
                us, cs = _analyze_stmts(br.body)
                needs_scope = needs_scope or us
                has_closure = has_closure or cs
            if s.else_body:
                us, cs = _analyze_stmts(s.else_body)
                needs_scope = needs_scope or us
                has_closure = has_closure or cs
        elif t is WhileStmt:
            u, c = _expr_scan(s.condition)
            needs_scope = needs_scope or u
            has_closure = has_closure or c
            us, cs = _analyze_stmts(s.body)
            needs_scope = needs_scope or us
            has_closure = has_closure or cs
        elif t is DoStmt:
            us, cs = _analyze_stmts(s.body)
            needs_scope = needs_scope or us
            has_closure = has_closure or cs
        elif t is FuncDecl or t is ClassDecl:
            if s.visibility == "local":
                needs_scope = True
            has_closure = True
        elif t is PyImportStmt:
            if s.visibility == "local":
                needs_scope = True
        else:
            # Conservative fallback for RepeatStmt, ForNumericStmt, ForInStmt, SwitchStmt, TryStmt, WithStmt, ThrowStmt
            needs_scope = True
            has_closure = True
    return needs_scope, has_closure


def _get_block_flags(node, stmts: list[Stmt]) -> tuple[bool, bool]:
    flags = getattr(node, "_block_flags", None)
    if flags is None:
        flags = _analyze_stmts(stmts)
        node._block_flags = flags
    return flags


class Interpreter:
    def __init__(
        self,
        filename: str = "<stdin>",
        stdout=None,
        stdin=None,
        sleep_fn=None,
        *,
        _shared_runtime: dict | None = None,
        _root_scope: Scope | None = None,
        _task_handle: TaskHandle | None = None,
    ):
        self.filename = filename
        self.stdout = sys.stdout if stdout is None else stdout
        self.stdin = sys.stdin if stdin is None else stdin
        self.sleep_fn = sleep_fn

        if _shared_runtime is not None:
            self._runtime = _shared_runtime
        else:
            self._runtime = {
                "lock": threading.RLock(),
                "tasks": [],
                "named_tasks": {},
                "thread_errors": [],
                "module_cache": {},
                "loading_modules": set(),
            }

        self.root_scope = Scope(parent=None) if _root_scope is None else _root_scope
        self.scope = self.root_scope
        self.builtins: dict[str, Value] = {}
        self.stdlib = StdLib(self)
        self.stdlib.install(self.builtins)

        self.current_task = TaskHandle("main") if _task_handle is None else _task_handle
        self._active_tags: set[str] = set()
        self._deferred_return: list[Value] | None = None
        self._this_stack: list[tuple[OlitinInstance, OlitinClass]] = []

    @property
    def env(self) -> dict[str, Binding]:
        return self.root_scope.bindings

    def _make_child_interp(
        self,
        *,
        filename: str | None = None,
        root_scope: Scope | None = None,
        task_handle: TaskHandle | None = None,
    ) -> "Interpreter":
        return Interpreter(
            self.filename if filename is None else filename,
            stdout=self.stdout,
            stdin=self.stdin,
            sleep_fn=self.sleep_fn,
            _shared_runtime=self._runtime,
            _root_scope=root_scope,
            _task_handle=task_handle,
        )

    def run(self, program: Program, *, wait_for_tasks: bool = True) -> Value:
        result = VOID
        try:
            self._run_block(program.statements, self.root_scope, catch_return=True)
        except TaskCancelledSignal:
            self.current_task.mark_done(NULL)
            return NULL
        finally:
            if wait_for_tasks:
                self._wait_child_tasks()

        if wait_for_tasks and self._runtime["thread_errors"]:
            raise self._runtime["thread_errors"][0]
        return result

    def _wait_child_tasks(self) -> None:
        while True:
            with self._runtime["lock"]:
                alive = [
                    t for t in self._runtime["tasks"]
                    if t.thread is not None and t.thread.is_alive() and t.thread is not threading.current_thread()
                ]
            if not alive:
                break
            for t in alive:
                t.thread.join()

    def sleep_current_task(self, secs: float) -> bool:
        return self.current_task.sleep(secs, custom_sleep_fn=self.sleep_fn)

    def register_named_task(self, name: str, handle: TaskHandle) -> None:
        with self._runtime["lock"]:
            self._runtime["named_tasks"][name] = handle

    def get_named_task(self, name: str) -> TaskHandle | None:
        with self._runtime["lock"]:
            return self._runtime["named_tasks"].get(name)

    def cancel_all_tasks(self) -> None:
        with self._runtime["lock"]:
            tasks = list(self._runtime["tasks"])
        for t in tasks:
            t.cancel()

    def lines(self) -> list[str]:
        return [
            format_binding(name, b.value, b.const, b.locked_type, b.visibility)
            for name, b in self.root_scope.bindings.items()
        ]

    def stringify_value(self, value: Value, node=None) -> str:
        val = first_value(value) if value.kind == "multi" else value
        if val.kind == "instance":
            found = val.data.cls.lookup_method("tostring")
            if found is not None and node is not None:
                fn, owner = found
                res = self.call_value(Value("method", BoundMethod(val.data, fn, owner)), [], node)
                return interpolate(first_value(res))
        return interpolate(val)

    # --- Module System (`require`) & Concurrent File Tasks (`task.runFile`) ---

    def _resolve_module_path(self, mod_name: str, node) -> Path:
        candidates: list[Path] = []
        raw = Path(mod_name)
        dotted = (
            Path(*mod_name.split("."))
            if ("/" not in mod_name and "\\" not in mod_name and not mod_name.endswith((".oli", ".olitin")))
            else raw
        )

        search_dirs: list[Path] = []
        if self.filename and self.filename not in ("<stdin>", "<repl>"):
            search_dirs.append(Path(self.filename).resolve().parent)
        cwd = Path.cwd()
        if cwd not in search_dirs:
            search_dirs.append(cwd)

        if raw.is_absolute():
            candidates.extend([raw, raw.with_suffix(".oli"), raw.with_suffix(".olitin")])
        else:
            for d in search_dirs:
                for stem in (raw, dotted):
                    candidates.extend([
                        d / stem,
                        d / f"{stem}.oli",
                        d / f"{stem}.olitin",
                        d / stem / "init.oli",
                        d / stem / "init.olitin",
                    ])

        for cand in candidates:
            if cand.is_file():
                return cand.resolve()

        raise OlitinError(f"module or file '{mod_name}' not found", node.line, node.column, self.filename)

    def require_module(self, mod_name: str, node) -> Value:
        resolved = self._resolve_module_path(mod_name, node)
        key = str(resolved)
        cache = self._runtime["module_cache"]
        if key in cache:
            return cache[key]
        if key in self._runtime["loading_modules"]:
            raise OlitinError(f"circular require detected for '{mod_name}'", node.line, node.column, self.filename)

        self._runtime["loading_modules"].add(key)
        try:
            source = resolved.read_text(encoding="utf-8")
            tokens = Lexer(source, str(resolved)).tokenize()
            program = Parser(tokens, str(resolved)).parse()

            mod_interp = self._make_child_interp(
                filename=str(resolved),
                root_scope=Scope(parent=None),
                task_handle=self.current_task,
            )
            exported: Value | None = None
            try:
                mod_interp._run_block(program.statements, mod_interp.root_scope, catch_return=False)
            except _ReturnSignal as sig:
                exported = sig.packed if sig.values else NULL

            if exported is None:
                exports_tbl = Table()
                for name, binding in mod_interp.root_scope.bindings.items():
                    if binding.visibility == "global":
                        exports_tbl.set(Value("string", name), binding.value)
                exported = Value("table", exports_tbl)

            cache[key] = exported
            return exported
        finally:
            self._runtime["loading_modules"].discard(key)

    def spawn_file_task(self, path_str: str, node) -> Value:
        resolved = self._resolve_module_path(path_str, node)
        source = resolved.read_text(encoding="utf-8")
        tokens = Lexer(source, str(resolved)).tokenize()
        program = Parser(tokens, str(resolved)).parse()

        handle = TaskHandle(name=resolved.name)

        def worker():
            sub = self._make_child_interp(
                filename=str(resolved),
                root_scope=Scope(parent=None),
                task_handle=handle,
            )
            try:
                exported: Value | None = None
                try:
                    sub._run_block(program.statements, sub.root_scope, catch_return=False)
                except _ReturnSignal as sig:
                    exported = sig.packed if sig.values else NULL
                if exported is None:
                    exports_tbl = Table()
                    for name, binding in sub.root_scope.bindings.items():
                        if binding.visibility == "global":
                            exports_tbl.set(Value("string", name), binding.value)
                    exported = Value("table", exports_tbl)
                handle.mark_done(result=exported)
            except TaskCancelledSignal:
                handle.mark_done(result=NULL)
            except Exception as err:
                handle.mark_done(result=NULL, error=err)
                with self._runtime["lock"]:
                    self._runtime["thread_errors"].append(err)

        th = threading.Thread(target=worker, daemon=False)
        handle.thread = th
        with self._runtime["lock"]:
            self._runtime["tasks"].append(handle)
        th.start()
        return Value("task", handle)

    def spawn_callable_task(
        self,
        fn: Value,
        args: list[Value],
        node,
        *,
        delay_secs: float = 0.0,
    ) -> Value:
        handle = TaskHandle(name=f"delay({delay_secs})" if delay_secs > 0 else "spawn")

        def worker():
            sub = self._make_child_interp(
                filename=self.filename,
                root_scope=self.root_scope,
                task_handle=handle,
            )
            try:
                if delay_secs > 0:
                    handle.sleep(delay_secs, custom_sleep_fn=self.sleep_fn)
                if handle._cancelled:
                    raise TaskCancelledSignal()
                res = sub.call_value(fn, args, node)
                handle.mark_done(result=res)
            except TaskCancelledSignal:
                handle.mark_done(result=NULL)
            except Exception as err:
                handle.mark_done(result=NULL, error=err)
                with self._runtime["lock"]:
                    self._runtime["thread_errors"].append(err)

        th = threading.Thread(target=worker, daemon=False)
        handle.thread = th
        with self._runtime["lock"]:
            self._runtime["tasks"].append(handle)
        th.start()
        return Value("task", handle)

    # --- Block & Statement Execution (Fast-Path Optimized) ---

    def _run_stmts_in_current_scope(self, statements: list[Stmt]) -> _PendingSelfReturn | None:
        task = self.current_task
        pending: _PendingSelfReturn | None = None
        for stmt in statements:
            if task._cancelled:
                raise TaskCancelledSignal()
            if pending is None and not stmt.tags:
                t = type(stmt)
                if t is Assign:
                    self._assign_fast(stmt)
                    continue
                if t is IfStmt:
                    pending = self._if_stmt(stmt)
                    continue
                if t is ReturnStmt:
                    if not stmt.values:
                        raise _ReturnSignal([])
                    if len(stmt.values) == 1:
                        v = self._eval(stmt.values[0])
                        raise _ReturnSignal(list(v.data.values) if v.kind == "multi" else [v])
                    raise _ReturnSignal(self._eval_expr_list(stmt.values))
                if t is ExprStmt:
                    try:
                        self._eval(stmt.expr)
                    except _ReturnSignal:
                        pass
                    continue
                if t is Declare:
                    self._declare(stmt, (), None)
                    continue
                if t is WhileStmt:
                    pending = self._while_stmt(stmt)
                    continue
                if t is ForNumericStmt:
                    pending = self._for_numeric_stmt(stmt)
                    continue
            incoming = pending
            pending = None
            result_pending = self._statement(stmt, incoming)
            if result_pending is not None:
                pending = result_pending
        return pending

    def _run_block(
        self,
        statements: list[Stmt],
        block_scope: Scope,
        *,
        catch_return: bool = False,
    ) -> _PendingSelfReturn | None:
        saved_scope = self.scope
        self.scope = block_scope
        if not catch_return:
            try:
                return self._run_stmts_in_current_scope(statements)
            finally:
                self.scope = saved_scope

        task = self.current_task
        pending: _PendingSelfReturn | None = None
        try:
            for stmt in statements:
                if task._cancelled:
                    raise TaskCancelledSignal()
                incoming = pending
                pending = None
                try:
                    result_pending = self._statement(stmt, incoming)
                    if result_pending is not None:
                        pending = result_pending
                except _ReturnSignal:
                    continue
            return pending
        finally:
            self.scope = saved_scope

    def _statement(self, stmt: Stmt, incoming: _PendingSelfReturn | None) -> _PendingSelfReturn | None:
        raw_tags = stmt.tags
        if not raw_tags:
            t = type(stmt)
            if t is Assign:
                self._assign_fast(stmt)
                return None
            if t is Declare:
                self._declare(stmt, (), incoming)
                return None
            if t is ExprStmt:
                self._expr_stmt(stmt, incoming)
                return None
            if t is IfStmt:
                return self._if_stmt(stmt)
            if t is WhileStmt:
                return self._while_stmt(stmt)
            if t is ForNumericStmt:
                return self._for_numeric_stmt(stmt)
            if t is ReturnStmt:
                if not stmt.values:
                    raise _ReturnSignal([])
                if len(stmt.values) == 1:
                    v = self._eval(stmt.values[0])
                    raise _ReturnSignal(list(v.data.values) if v.kind == "multi" else [v])
                raise _ReturnSignal(self._eval_expr_list(stmt.values))
            if t is SelfReturnStmt:
                if not stmt.values:
                    raise _SelfReturnSignal(False, [])
                raise _SelfReturnSignal(True, self._eval_expr_list(stmt.values))
            if t is BreakStmt:
                raise _BreakSignal()
            if t is ContinueStmt:
                raise _ContinueSignal()
            if t is DoStmt:
                return self._do_stmt(stmt)
            if t is SwitchStmt:
                return self._switch_stmt(stmt)
            if t is RepeatStmt:
                return self._repeat_stmt(stmt)
            if t is ForInStmt:
                return self._for_in_stmt(stmt)
            if t is FuncDecl:
                self._func_decl(stmt, ())
                return None
            if t is ClassDecl:
                self._class_decl(stmt, ())
                return None
            if t is PyImportStmt:
                self._pyimport_stmt(stmt)
                return None
            if t is TryStmt:
                return self._try_stmt(stmt)
            if t is ThrowStmt:
                val = first_value(self._eval(stmt.value))
                raise OlitinError(interpolate(val), stmt.line, stmt.column, self.filename, thrown_value=val)
            if t is WithStmt:
                return self._with_stmt(stmt)
            raise OlitinError("unknown statement", stmt.line, stmt.column, self.filename)

        tags = set(raw_tags)
        if "NoSelfReturnEffect" in tags:
            incoming = None

        prev_tags = self._active_tags
        prev_deferred = self._deferred_return
        self._active_tags = tags
        self._deferred_return = None

        try:
            t = type(stmt)
            if t is Declare:
                self._declare(stmt, tags, incoming)
                return None
            if t is Assign:
                self._assign(stmt, tags)
                return None
            if t is ExprStmt:
                self._expr_stmt(stmt, incoming)
                return None
            if t is DoStmt:
                return self._do_stmt(stmt)
            if t is IfStmt:
                return self._if_stmt(stmt)
            if t is SwitchStmt:
                return self._switch_stmt(stmt)
            if t is WhileStmt:
                return self._while_stmt(stmt)
            if t is RepeatStmt:
                return self._repeat_stmt(stmt)
            if t is ForNumericStmt:
                return self._for_numeric_stmt(stmt)
            if t is ForInStmt:
                return self._for_in_stmt(stmt)
            if t is FuncDecl:
                self._func_decl(stmt, tags)
                return None
            if t is ClassDecl:
                self._class_decl(stmt, tags)
                return None
            if t is PyImportStmt:
                self._pyimport_stmt(stmt)
                return None
            if t is TryStmt:
                return self._try_stmt(stmt)
            if t is ThrowStmt:
                val = first_value(self._eval(stmt.value))
                raise OlitinError(interpolate(val), stmt.line, stmt.column, self.filename, thrown_value=val)
            if t is WithStmt:
                return self._with_stmt(stmt)
            if t is ReturnStmt:
                if not stmt.values:
                    raise _ReturnSignal([])
                raise _ReturnSignal(self._eval_expr_list(stmt.values))
            if t is SelfReturnStmt:
                if not stmt.values:
                    raise _SelfReturnSignal(False, [])
                raise _SelfReturnSignal(True, self._eval_expr_list(stmt.values))
            if t is BreakStmt:
                raise _BreakSignal()
            if t is ContinueStmt:
                raise _ContinueSignal()
            raise OlitinError("unknown statement", stmt.line, stmt.column, self.filename)
        finally:
            self._active_tags = prev_tags
            self._deferred_return = prev_deferred

    def _eval_expr_list(self, exprs: list[Expr]) -> list[Value]:
        n = len(exprs)
        if n == 0:
            return []
        if n == 1:
            v = self._eval(exprs[0])
            if v.kind == "multi":
                return list(v.data.values)
            return [v]
        results: list[Value] = []
        last = n - 1
        for idx, expr in enumerate(exprs):
            val = self._eval(expr)
            if idx == last:
                if val.kind == "multi":
                    results.extend(val.data.values)
                else:
                    results.append(val)
            else:
                results.append(first_value(val) if val.kind == "multi" else val)
        return results

    def _coerce_and_validate(
        self,
        name: str,
        value: Value,
        locked_type: str | None,
        no_nullable: bool,
        line: int,
        column: int,
    ) -> Value:
        if value.kind == "multi":
            value = first_value(value)
        if value.kind == "void":
            value = NULL
        if value.kind == "null":
            if no_nullable:
                raise OlitinError(f"cannot set '{name}' to null, it is marked @NoNullable", line, column, self.filename)
            return NULL
        if locked_type is None:
            return value
        if value.kind == locked_type:
            return value
        if locked_type == "float" and value.kind == "int":
            return Value("float", float(value.data))
        raise OlitinError(
            f"cannot set '{name}' to {phrase(value.kind)}, this variable is {phrase(locked_type)}",
            line,
            column,
            self.filename,
        )

    def _declare(self, stmt: Declare, tags, incoming: _PendingSelfReturn | None) -> None:
        target_scope = self.scope if stmt.visibility == "local" else self.root_scope
        bindings = target_scope.bindings
        for name in stmt.names:
            if name in bindings:
                raise OlitinError(f"'{name}' is already defined", stmt.line, stmt.column, self.filename)

        no_nullable = "NoNullable" in tags
        no_assign_cancel = "NoAssignCancel" in tags
        val_line, val_col = stmt.line, stmt.column

        raw_values: list[Value]
        if stmt.values is not None:
            val_line, val_col = stmt.values[0].line, stmt.values[0].column
            try:
                raw_values = self._eval_expr_list(stmt.values)
            except _ReturnSignal as sig:
                if not sig.values:
                    if not no_assign_cancel:
                        return
                    raw_values = [NULL]
                else:
                    raw_values = sig.values
            else:
                if self._deferred_return is not None:
                    raw_values = self._deferred_return
                    self._deferred_return = None
                if len(raw_values) == 1 and raw_values[0].kind == "void":
                    if not no_assign_cancel:
                        return
                    raw_values = [NULL]
        else:
            raw_values = incoming.values if (incoming is not None and incoming.has_value) else []

        for idx, name in enumerate(stmt.names):
            raw = raw_values[idx] if idx < len(raw_values) else NULL
            value = self._coerce_and_validate(name, raw, stmt.type_name, no_nullable, val_line, val_col)
            bindings[name] = Binding(
                value=value,
                const=stmt.const,
                locked_type=stmt.type_name,
                visibility=stmt.visibility,
                no_nullable=no_nullable,
            )

    def _assign_fast(self, stmt: Assign) -> None:
        """Ultra-fast path for single-target tagless assignments (`x -= 1`, `toplam += i`, `x = val`)."""
        targets = stmt.targets
        if len(targets) == 1 and len(stmt.values) == 1 and type(targets[0]) is Name:
            name_node: Name = targets[0]
            op = stmt.op
            # Resolve binding fast
            scope = self.scope
            binding = scope.bindings.get(name_node.name)
            if binding is None:
                binding = scope.resolve_binding(name_node.name)
                if binding is None:
                    raise OlitinError(f"'{name_node.name}' is not defined", name_node.line, name_node.column, self.filename)
            if binding.const:
                raise OlitinError(f"cannot change '{name_node.name}', it is const", stmt.line, stmt.column, self.filename)

            try:
                rhs = self._eval(stmt.values[0])
            except _ReturnSignal as sig:
                if not sig.values:
                    return
                rhs = sig.values[0]
            else:
                if self._deferred_return is not None:
                    rhs = self._deferred_return[0] if self._deferred_return else NULL
                    self._deferred_return = None
                if rhs.kind == "void":
                    return
                if rhs.kind == "multi":
                    rhs = first_value(rhs)

            if op == "=":
                if binding.locked_type is None and not binding.no_nullable and rhs.kind != "void":
                    binding.value = rhs
                    return
                binding.value = self._coerce_and_validate(
                    name_node.name, rhs, binding.locked_type, binding.no_nullable, stmt.values[0].line, stmt.values[0].column
                )
                return

            cur = binding.value
            if cur.kind == "int" and rhs.kind == "int":
                if op == "+=":
                    new_val = make_int(cur.data + rhs.data)
                elif op == "-=":
                    new_val = make_int(cur.data - rhs.data)
                elif op == "*=":
                    new_val = make_int(cur.data * rhs.data)
                elif op == "//=":
                    if rhs.data == 0:
                        raise OlitinError("division by zero", stmt.line, stmt.column, self.filename)
                    new_val = make_int(cur.data // rhs.data)
                elif op == "%=":
                    if rhs.data == 0:
                        raise OlitinError("modulo by zero", stmt.line, stmt.column, self.filename)
                    new_val = make_int(cur.data % rhs.data)
                else:
                    new_val = self._apply_compound(op, cur, rhs, stmt)
                if binding.locked_type is None or binding.locked_type == new_val.kind:
                    binding.value = new_val
                    return
                binding.value = self._coerce_and_validate(
                    name_node.name, new_val, binding.locked_type, binding.no_nullable, stmt.values[0].line, stmt.values[0].column
                )
                return

            new_val = self._apply_compound(op, cur, rhs, stmt)
            binding.value = self._coerce_and_validate(
                name_node.name, new_val, binding.locked_type, binding.no_nullable, stmt.values[0].line, stmt.values[0].column
            )
            return

        self._assign(stmt, ())

    def _assign(self, stmt: Assign, tags) -> None:
        no_assign_cancel = "NoAssignCancel" in tags
        try:
            rhs_values = self._eval_expr_list(stmt.values)
        except _ReturnSignal as sig:
            if not sig.values:
                if not no_assign_cancel:
                    return
                rhs_values = [NULL]
            else:
                rhs_values = sig.values
        else:
            if self._deferred_return is not None:
                rhs_values = self._deferred_return
                self._deferred_return = None
            if len(rhs_values) == 1 and rhs_values[0].kind == "void":
                if not no_assign_cancel:
                    return
                rhs_values = [NULL]

        for idx, target in enumerate(stmt.targets):
            rhs = first_value(rhs_values[idx]) if idx < len(rhs_values) else NULL
            self._assign_single_target(target, stmt.op, rhs, stmt)

    def _assign_single_target(self, target: Expr, op: str, rhs: Value, stmt: Assign) -> None:
        val_node = stmt.values[0]
        ttype = type(target)
        if ttype is Name:
            binding = self.scope.resolve_binding(target.name)
            if binding is None:
                raise OlitinError(f"'{target.name}' is not defined", target.line, target.column, self.filename)
            self._assign_to_binding(target.name, binding, op, rhs, stmt, val_node)
            return

        if ttype is IndexExpr:
            container = first_value(self._eval(target.target))
            key = first_value(self._eval(target.index))
            if container.kind == "pyobject":
                py_obj = container.data.obj
                py_key = olitin_to_py(key, self, target)
                new_val = rhs if op == "=" else self._apply_compound(op, py_to_olitin(py_obj[py_key]), rhs, stmt)
                try:
                    py_obj[py_key] = olitin_to_py(new_val, self, stmt)
                except Exception as err:
                    raise OlitinError(f"Python index assignment failed: {err}", target.line, target.column, self.filename)
                return
            if container.kind != "table":
                raise OlitinError(f"cannot index {phrase(container.kind)}", target.line, target.column, self.filename)
            table: Table = container.data
            new_val = rhs if op == "=" else self._apply_compound(op, table.get(key), rhs, stmt)
            try:
                table.set(key, new_val)
            except TableFrozenError as err:
                raise OlitinError(str(err), target.line, target.column, self.filename)
            return

        if ttype is MemberExpr:
            container = first_value(self._eval(target.target))
            if container.kind == "scope":
                target_scope: Scope = container.data
                if target.all_parents or _PARENT_NUM_RE.match(target.member):
                    raise OlitinError("cannot assign directly to a scope parent reference", target.line, target.column, self.filename)
                binding = target_scope.resolve_binding(target.member)
                if binding is None:
                    raise OlitinError(f"'{target.member}' is not defined in that scope", target.line, target.column, self.filename)
                self._assign_to_binding(target.member, binding, op, rhs, stmt, val_node)
                return
            if container.kind == "instance":
                inst: OlitinInstance = container.data
                if target.member in inst.fields:
                    self._assign_to_binding(target.member, inst.fields[target.member], op, rhs, stmt, val_node)
                    return
                if op != "=":
                    raise OlitinError(f"field '{target.member}' is not defined on '{inst.cls.name}'", target.line, target.column, self.filename)
                inst.fields[target.member] = Binding(rhs, const=False, locked_type=None, visibility="global")
                return
            if container.kind == "pyobject":
                py_obj = container.data.obj
                new_val = rhs if op == "=" else self._apply_compound(op, py_to_olitin(getattr(py_obj, target.member)), rhs, stmt)
                try:
                    setattr(py_obj, target.member, olitin_to_py(new_val, self, stmt))
                except Exception as err:
                    raise OlitinError(f"Python attribute assignment failed: {err}", target.line, target.column, self.filename)
                return
            if container.kind == "table":
                key = Value("string", target.member)
                table: Table = container.data
                new_val = rhs if op == "=" else self._apply_compound(op, table.get(key), rhs, stmt)
                try:
                    table.set(key, new_val)
                except TableFrozenError as err:
                    raise OlitinError(str(err), target.line, target.column, self.filename)
                return
            raise OlitinError(f"cannot set property '{target.member}' on {phrase(container.kind)}", target.line, target.column, self.filename)

        raise OlitinError("invalid assignment target", stmt.line, stmt.column, self.filename)

    def _assign_to_binding(
        self, name: str, binding: Binding, op: str, rhs: Value, stmt: Assign, val_node
    ) -> None:
        if binding.const:
            raise OlitinError(f"cannot change '{name}', it is const", stmt.line, stmt.column, self.filename)
        new_val = rhs if op == "=" else self._apply_compound(op, binding.value, rhs, stmt)
        binding.value = self._coerce_and_validate(
            name, new_val, binding.locked_type, binding.no_nullable, val_node.line, val_node.column
        )

    def _apply_compound(self, op: str, left: Value, right: Value, node) -> Value:
        if op == "\\/=":
            return self._compute_root(right, left, node)
        return self._binary_op(op[:-1], left, right, node)

    def _expr_stmt(self, stmt: ExprStmt, incoming: _PendingSelfReturn | None) -> None:
        if incoming is not None and incoming.has_value and type(stmt.expr) is CallExpr:
            callee = first_value(self._eval(stmt.expr.callee))
            if callee.kind == "builtin" and callee.data.name == "print":
                try:
                    args = self._eval_call_args_for_print(stmt.expr.args)
                except _ReturnSignal:
                    return
                if args is None:
                    return
                args.extend(incoming.values)
                callee.data.fn(args, stmt.expr)
                return
        try:
            self._eval(stmt.expr)
        except _ReturnSignal:
            return

    def _do_stmt(self, stmt: DoStmt) -> _PendingSelfReturn | None:
        needs_scope, _ = _get_block_flags(stmt, stmt.body)
        try:
            if not needs_scope:
                return self._run_stmts_in_current_scope(stmt.body)
            return self._run_block(stmt.body, Scope(parent=self.scope), catch_return=False)
        except _SelfReturnSignal as sig:
            return _PendingSelfReturn(sig.has_value, sig.values)

    def _if_stmt(self, stmt: IfStmt) -> _PendingSelfReturn | None:
        chosen_body = None
        chosen_node = None
        for branch in stmt.branches:
            cond_val = self._eval(branch.condition)
            if cond_val is TRUE or (cond_val is not FALSE and is_truthy(cond_val)):
                chosen_body = branch.body
                chosen_node = branch
                break
        if chosen_body is None:
            chosen_body = stmt.else_body
            chosen_node = stmt
        if chosen_body is None:
            return None

        needs_scope, _ = _get_block_flags(chosen_node, chosen_body)
        try:
            if not needs_scope:
                return self._run_stmts_in_current_scope(chosen_body)
            return self._run_block(chosen_body, Scope(parent=self.scope), catch_return=False)
        except _SelfReturnSignal as sig:
            return _PendingSelfReturn(sig.has_value, sig.values)

    def _switch_stmt(self, stmt: SwitchStmt) -> _PendingSelfReturn | None:
        target = first_value(self._eval(stmt.expr))
        chosen_body = None
        for case in stmt.cases:
            for val_expr in case.values:
                if values_equal(target, first_value(self._eval(val_expr))):
                    chosen_body = case.body
                    break
            if chosen_body is not None:
                break
        if chosen_body is None:
            chosen_body = stmt.default_body
        if chosen_body is None:
            return None
        try:
            return self._run_block(chosen_body, Scope(parent=self.scope), catch_return=False)
        except _BreakSignal:
            return None
        except _SelfReturnSignal as sig:
            return _PendingSelfReturn(sig.has_value, sig.values)

    def _while_stmt(self, stmt: WhileStmt) -> _PendingSelfReturn | None:
        task = self.current_task
        cond_expr = stmt.condition
        body = stmt.body
        needs_scope, _ = _get_block_flags(stmt, body)
        last_pending: _PendingSelfReturn | None = None

        if not needs_scope:
            while True:
                cond_val = self._eval(cond_expr)
                if cond_val is FALSE or (cond_val is not TRUE and not is_truthy(cond_val)):
                    break
                if task._cancelled:
                    raise TaskCancelledSignal()
                try:
                    last_pending = self._run_stmts_in_current_scope(body)
                except _BreakSignal:
                    break
                except _ContinueSignal:
                    continue
                except _SelfReturnSignal as sig:
                    return _PendingSelfReturn(sig.has_value, sig.values)
            return last_pending

        while True:
            cond_val = self._eval(cond_expr)
            if cond_val is FALSE or (cond_val is not TRUE and not is_truthy(cond_val)):
                break
            if task._cancelled:
                raise TaskCancelledSignal()
            try:
                last_pending = self._run_block(body, Scope(parent=self.scope), catch_return=False)
            except _BreakSignal:
                break
            except _ContinueSignal:
                continue
            except _SelfReturnSignal as sig:
                return _PendingSelfReturn(sig.has_value, sig.values)
        return last_pending

    def _repeat_stmt(self, stmt: RepeatStmt) -> _PendingSelfReturn | None:
        task = self.current_task
        last_pending: _PendingSelfReturn | None = None
        while True:
            if task._cancelled:
                raise TaskCancelledSignal()
            loop_scope = Scope(parent=self.scope)
            try:
                last_pending = self._run_block(stmt.body, loop_scope, catch_return=False)
            except _BreakSignal:
                break
            except _ContinueSignal:
                pass
            except _SelfReturnSignal as sig:
                return _PendingSelfReturn(sig.has_value, sig.values)

            saved = self.scope
            self.scope = loop_scope
            try:
                done = is_truthy(self._eval(stmt.condition))
            finally:
                self.scope = saved
            if done:
                break
        return last_pending

    def _for_numeric_stmt(self, stmt: ForNumericStmt) -> _PendingSelfReturn | None:
        start_v = first_value(self._eval(stmt.start))
        stop_v = first_value(self._eval(stmt.stop))
        step_v = make_int(1) if stmt.step is None else first_value(self._eval(stmt.step))

        for lbl, v in (("start", start_v), ("stop", stop_v), ("step", step_v)):
            if v.kind not in ("int", "float"):
                raise OlitinError(f"for loop {lbl} must be a number, got {phrase(v.kind)}", stmt.line, stmt.column, self.filename)
        if step_v.data == 0:
            raise OlitinError("for loop step cannot be zero", stmt.line, stmt.column, self.filename)

        use_int = start_v.kind == "int" and stop_v.kind == "int" and step_v.kind == "int"
        cur, stop, step = start_v.data, stop_v.data, step_v.data
        body = stmt.body
        task = self.current_task
        needs_scope, has_closure = _get_block_flags(stmt, body)
        last_pending: _PendingSelfReturn | None = None

        # Fast path: no closures & no inner locals -> reuse ONE Scope and ONE Binding in-place!
        if not needs_scope and not has_closure:
            iter_scope = Scope(parent=self.scope)
            loop_binding = Binding(NULL, const=False, locked_type=None, visibility="local")
            iter_scope.bindings[stmt.var_name] = loop_binding
            saved_scope = self.scope
            self.scope = iter_scope
            try:
                if use_int:
                    if step > 0:
                        while cur <= stop:
                            if task._cancelled:
                                raise TaskCancelledSignal()
                            loop_binding.value = make_int(cur)
                            try:
                                last_pending = self._run_stmts_in_current_scope(body)
                            except _BreakSignal:
                                break
                            except _ContinueSignal:
                                cur += step
                                continue
                            except _SelfReturnSignal as sig:
                                return _PendingSelfReturn(sig.has_value, sig.values)
                            cur += step
                    else:
                        while cur >= stop:
                            if task._cancelled:
                                raise TaskCancelledSignal()
                            loop_binding.value = make_int(cur)
                            try:
                                last_pending = self._run_stmts_in_current_scope(body)
                            except _BreakSignal:
                                break
                            except _ContinueSignal:
                                cur += step
                                continue
                            except _SelfReturnSignal as sig:
                                return _PendingSelfReturn(sig.has_value, sig.values)
                            cur += step
                else:
                    while (step > 0 and cur <= stop) or (step < 0 and cur >= stop):
                        if task._cancelled:
                            raise TaskCancelledSignal()
                        loop_binding.value = Value("float", float(cur))
                        try:
                            last_pending = self._run_stmts_in_current_scope(body)
                        except _BreakSignal:
                            break
                        except _ContinueSignal:
                            cur += step
                            continue
                        except _SelfReturnSignal as sig:
                            return _PendingSelfReturn(sig.has_value, sig.values)
                        cur += step
            finally:
                self.scope = saved_scope
            return last_pending

        while (step > 0 and cur <= stop) or (step < 0 and cur >= stop):
            if task._cancelled:
                raise TaskCancelledSignal()
            iter_scope = Scope(parent=self.scope)
            val = make_int(int(cur)) if use_int else Value("float", float(cur))
            iter_scope.bindings[stmt.var_name] = Binding(val, const=False, locked_type=None, visibility="local")
            try:
                last_pending = self._run_block(body, iter_scope, catch_return=False)
            except _BreakSignal:
                break
            except _ContinueSignal:
                cur += step
                continue
            except _SelfReturnSignal as sig:
                return _PendingSelfReturn(sig.has_value, sig.values)
            cur += step
        return last_pending

    def _for_in_stmt(self, stmt: ForInStmt) -> _PendingSelfReturn | None:
        it_val = first_value(self._eval(stmt.iterable))
        last_pending: _PendingSelfReturn | None = None
        task = self.current_task

        def step_iter(rows):
            nonlocal last_pending
            for row in rows:
                if task._cancelled:
                    raise TaskCancelledSignal()
                iter_scope = Scope(parent=self.scope)
                for idx, vname in enumerate(stmt.var_names):
                    val = row[idx] if idx < len(row) else NULL
                    iter_scope.bindings[vname] = Binding(val, const=False, locked_type=None, visibility="local")
                try:
                    last_pending = self._run_block(stmt.body, iter_scope, catch_return=False)
                except _BreakSignal:
                    break
                except _ContinueSignal:
                    continue
                except _SelfReturnSignal as sig:
                    return _PendingSelfReturn(sig.has_value, sig.values)
            return last_pending

        if it_val.kind == "iterator":
            nxt_fn = it_val.data.next_fn

            def gen():
                while True:
                    row = nxt_fn()
                    if row is None:
                        break
                    yield row

            return step_iter(gen())

        if it_val.kind == "table":
            tbl: Table = it_val.data
            if len(stmt.var_names) == 1:
                items = tbl.items
                rows = [[v] for v in items] if items else [[v] for _, v in tbl.entries]
            else:
                rows = [[k, v] for k, v in tbl.entries]
            return step_iter(rows)

        if it_val.kind == "string":
            s: str = it_val.data
            rows = (
                [[Value("string", ch)] for ch in s]
                if len(stmt.var_names) == 1
                else [[make_int(i), Value("string", ch)] for i, ch in enumerate(s, start=1)]
            )
            return step_iter(rows)

        if it_val.kind == "pyobject":
            try:
                py_it = iter(it_val.data.obj)
            except TypeError as err:
                raise OlitinError(f"Python object is not iterable: {err}", stmt.iterable.line, stmt.iterable.column, self.filename)

            def py_gen():
                for item in py_it:
                    if len(stmt.var_names) > 1 and isinstance(item, (tuple, list)):
                        yield [py_to_olitin(x) for x in item]
                    else:
                        yield [py_to_olitin(item)]

            return step_iter(py_gen())

        if it_val.kind in ("function", "method", "builtin"):
            def fn_gen():
                while True:
                    res = self.call_value(it_val, [], stmt)
                    vals = unpack_values(res)
                    if not vals or vals[0].kind == "null":
                        break
                    yield vals

            return step_iter(fn_gen())

        raise OlitinError(f"cannot iterate over {phrase(it_val.kind)}", stmt.iterable.line, stmt.iterable.column, self.filename)

    def _func_decl(self, stmt: FuncDecl, tags) -> None:
        target_scope = self.scope if stmt.visibility == "local" else self.root_scope
        fn = OlitinFunc(
            name=stmt.name,
            params=stmt.params,
            body=stmt.body,
            closure=self.scope,
            return_type=stmt.return_type,
            is_void=stmt.is_void,
            no_nullable="NoNullable" in tags,
        )
        target_scope.bindings[stmt.name] = Binding(Value("function", fn), const=False, locked_type=None, visibility=stmt.visibility)

    def _class_decl(self, stmt: ClassDecl, tags) -> None:
        parent_cls: OlitinClass | None = None
        if stmt.parent_name is not None:
            b = self.scope.resolve_binding(stmt.parent_name)
            if b is None or b.value.kind != "class":
                raise OlitinError(f"parent class '{stmt.parent_name}' is not defined", stmt.line, stmt.column, self.filename)
            parent_cls = b.value.data

        methods: dict[str, OlitinFunc] = {}
        for m in stmt.methods:
            m_tags = set(m.tags)
            methods[m.name] = OlitinFunc(
                name=m.name,
                params=m.params,
                body=m.body,
                closure=self.scope,
                return_type=m.return_type,
                is_void=m.is_void,
                no_nullable="NoNullable" in m_tags,
            )

        cls = OlitinClass(
            name=stmt.name,
            parent=parent_cls,
            fields=stmt.fields,
            methods=methods,
            closure=self.scope,
        )
        target_scope = self.scope if stmt.visibility == "local" else self.root_scope
        target_scope.bindings[stmt.name] = Binding(Value("class", cls), const=False, locked_type=None, visibility=stmt.visibility)

    def _pyimport_stmt(self, stmt: PyImportStmt) -> None:
        target_scope = self.scope if stmt.visibility == "local" else self.root_scope
        mod = import_python_module(stmt.module, stmt.line, stmt.column, self.filename)

        if stmt.names is not None:
            for sym_name, alias in stmt.names:
                if not hasattr(mod, sym_name):
                    raise OlitinError(f"cannot pyimport '{sym_name}' from '{stmt.module}'", stmt.line, stmt.column, self.filename)
                bind_name = sym_name if alias is None else alias
                val = py_to_olitin(getattr(mod, sym_name))
                target_scope.bindings[bind_name] = Binding(val, const=False, locked_type=None, visibility=stmt.visibility)
            return

        bind_name = stmt.module.split(".")[0] if stmt.alias is None else stmt.alias
        if stmt.alias is None and "." in stmt.module:
            top_mod = import_python_module(bind_name, stmt.line, stmt.column, self.filename)
            val = py_to_olitin(top_mod)
        else:
            val = py_to_olitin(mod)
        target_scope.bindings[bind_name] = Binding(val, const=False, locked_type=None, visibility=stmt.visibility)

    def _eval_delay_expr(self, expr: DelayExpr) -> Value:
        dur_v = first_value(self._eval(expr.duration))
        if dur_v.kind not in ("int", "float"):
            raise OlitinError(f"delay() duration must be a number, got {phrase(dur_v.kind)}", expr.duration.line, expr.duration.column, self.filename)
        secs = float(dur_v.data)
        if secs < 0:
            raise OlitinError("delay() duration cannot be negative", expr.duration.line, expr.duration.column, self.filename)

        captured_scope = self.scope
        body = expr.body
        handle = TaskHandle(name=f"delay({secs})")

        def worker():
            sub = self._make_child_interp(
                filename=self.filename,
                root_scope=self.root_scope,
                task_handle=handle,
            )
            try:
                handle.sleep(secs, custom_sleep_fn=self.sleep_fn)
                if handle._cancelled:
                    raise TaskCancelledSignal()
                with self._runtime["lock"]:
                    if len(body) == 1 and type(body[0]) is ExprStmt and type(body[0].expr) is Name:
                        sub.scope = captured_scope
                        val = first_value(sub._eval(body[0].expr))
                        if val.kind in ("function", "method", "builtin"):
                            res = sub.call_value(val, [], body[0])
                            handle.mark_done(result=res)
                            return
                    sub._run_block(body, Scope(parent=captured_scope), catch_return=True)
                handle.mark_done(result=NULL)
            except TaskCancelledSignal:
                handle.mark_done(result=NULL)
            except Exception as err:
                handle.mark_done(result=NULL, error=err)
                with self._runtime["lock"]:
                    self._runtime["thread_errors"].append(err)

        th = threading.Thread(target=worker, daemon=False)
        handle.thread = th
        with self._runtime["lock"]:
            self._runtime["tasks"].append(handle)
        th.start()
        return Value("task", handle)

    def _try_stmt(self, stmt: TryStmt) -> _PendingSelfReturn | None:
        pending: _PendingSelfReturn | None = None
        try:
            try:
                pending = self._run_block(stmt.try_body, Scope(parent=self.scope), catch_return=False)
            except _SelfReturnSignal as sig:
                pending = _PendingSelfReturn(sig.has_value, sig.values)
            except OlitinError as err:
                if stmt.catch_body is None:
                    raise
                catch_scope = Scope(parent=self.scope)
                if stmt.catch_var is not None:
                    err_val = err.thrown_value if err.thrown_value is not None else Value("string", err.message)
                    catch_scope.bindings[stmt.catch_var] = Binding(err_val, const=False, locked_type=None, visibility="local")
                try:
                    pending = self._run_block(stmt.catch_body, catch_scope, catch_return=False)
                except _SelfReturnSignal as sig:
                    pending = _PendingSelfReturn(sig.has_value, sig.values)
        finally:
            if stmt.finally_body is not None:
                try:
                    self._run_block(stmt.finally_body, Scope(parent=self.scope), catch_return=False)
                except _SelfReturnSignal:
                    pass
        return pending

    def _with_stmt(self, stmt: WithStmt) -> _PendingSelfReturn | None:
        ctx = first_value(self._eval(stmt.expr))
        block_scope = Scope(parent=self.scope)
        pending: _PendingSelfReturn | None = None
        caught_err: Value = NULL

        bound_val = ctx
        if ctx.kind == "color":
            self.stdout.write(ctx.data.ansi_fg())
            self.stdout.flush()
        elif ctx.kind == "table":
            enter_fn = ctx.data.get(Value("string", "__enter"))
            if enter_fn.kind in ("function", "method", "builtin"):
                bound_val = first_value(self.call_value(enter_fn, [ctx], stmt))
        elif ctx.kind == "instance":
            found = ctx.data.cls.lookup_method("__enter")
            if found is not None:
                fn, owner = found
                bound_val = first_value(self.call_value(Value("method", BoundMethod(ctx.data, fn, owner)), [], stmt))
        elif ctx.kind == "pyobject":
            py_obj = ctx.data.obj
            if hasattr(py_obj, "__enter__"):
                bound_val = py_to_olitin(py_obj.__enter__())

        if stmt.alias is not None:
            block_scope.bindings[stmt.alias] = Binding(bound_val, const=False, locked_type=None, visibility="local")

        py_exc_info = (None, None, None)
        try:
            try:
                pending = self._run_block(stmt.body, block_scope, catch_return=False)
            except _SelfReturnSignal as sig:
                pending = _PendingSelfReturn(sig.has_value, sig.values)
            except OlitinError as err:
                caught_err = err.thrown_value if err.thrown_value is not None else Value("string", err.message)
                py_exc_info = (type(err), err, err.__traceback__)
                raise
        finally:
            if ctx.kind == "color":
                self.stdout.write("\033[0m")
                self.stdout.flush()
            elif ctx.kind == "file":
                ctx.data.close()
            elif ctx.kind == "table":
                exit_fn = ctx.data.get(Value("string", "__exit"))
                if exit_fn.kind in ("function", "method", "builtin"):
                    self.call_value(exit_fn, [ctx, caught_err], stmt)
            elif ctx.kind == "instance":
                found = ctx.data.cls.lookup_method("__exit")
                if found is not None:
                    fn, owner = found
                    self.call_value(Value("method", BoundMethod(ctx.data, fn, owner)), [caught_err], stmt)
            elif ctx.kind == "pyobject":
                py_obj = ctx.data.obj
                if hasattr(py_obj, "__exit__"):
                    py_obj.__exit__(*py_exc_info)

        return pending

    # --- Calling Functions, Methods, Classes, Super, and Python Callables ---

    def _instantiate_class(
        self,
        cls: OlitinClass,
        args: list[Value],
        kwargs: dict[str, Value] | None,
        node,
    ) -> Value:
        inst = OlitinInstance(cls=cls)
        chain: list[OlitinClass] = []
        cur: OlitinClass | None = cls
        while cur is not None:
            chain.append(cur)
            cur = cur.parent
        chain.reverse()

        for c in chain:
            saved_scope = self.scope
            self.scope = c.closure
            self._this_stack.append((inst, c))
            try:
                for field_decl in c.fields:
                    tags = set(field_decl.tags)
                    no_nullable = "NoNullable" in tags
                    raw_values = self._eval_expr_list(field_decl.values) if field_decl.values is not None else []
                    for idx, name in enumerate(field_decl.names):
                        raw = raw_values[idx] if idx < len(raw_values) else NULL
                        val = self._coerce_and_validate(name, raw, field_decl.type_name, no_nullable, field_decl.line, field_decl.column)
                        inst.fields[name] = Binding(
                            value=val,
                            const=field_decl.const,
                            locked_type=field_decl.type_name,
                            visibility=field_decl.visibility,
                            no_nullable=no_nullable,
                        )
            finally:
                self._this_stack.pop()
                self.scope = saved_scope

        found = cls.lookup_method("init")
        if found is not None:
            init_fn, owner = found
            self._invoke_olitin_func(init_fn, args, kwargs or {}, node, instance=inst, owner_class=owner)
        elif args or kwargs:
            raise OlitinError(f"class '{cls.name}' has no 'init' constructor accepting arguments", node.line, node.column, self.filename)

        return Value("instance", inst)

    def _invoke_olitin_func(
        self,
        fn: OlitinFunc,
        args: list[Value],
        kwargs: dict[str, Value],
        node,
        *,
        instance: OlitinInstance | None = None,
        owner_class: OlitinClass | None = None,
    ) -> Value:
        call_scope = Scope(parent=fn.closure)
        bindings = call_scope.bindings
        nargs = len(args)

        if not kwargs:
            for idx, param in enumerate(fn.params):
                if idx < nargs:
                    raw_arg = args[idx]
                    if raw_arg.kind == "multi":
                        raw_arg = first_value(raw_arg)
                elif param.default is not None:
                    saved = self.scope
                    self.scope = call_scope
                    try:
                        raw_arg = first_value(self._eval(param.default))
                    finally:
                        self.scope = saved
                else:
                    raw_arg = NULL
                if param.type_name is None or raw_arg.kind == param.type_name:
                    coerced = raw_arg
                else:
                    coerced = self._coerce_and_validate(param.name, raw_arg, param.type_name, False, node.line, node.column)
                bindings[param.name] = Binding(coerced, const=param.const, locked_type=param.type_name, visibility="local")
        else:
            used_kwargs: set[str] = set()
            for idx, param in enumerate(fn.params):
                if idx < nargs:
                    if param.name in kwargs:
                        raise OlitinError(f"multiple values for parameter '{param.name}'", node.line, node.column, self.filename)
                    raw_arg = first_value(args[idx])
                elif param.name in kwargs:
                    raw_arg = first_value(kwargs[param.name])
                    used_kwargs.add(param.name)
                elif param.default is not None:
                    saved = self.scope
                    self.scope = call_scope
                    try:
                        raw_arg = first_value(self._eval(param.default))
                    finally:
                        self.scope = saved
                else:
                    raw_arg = NULL
                coerced = self._coerce_and_validate(param.name, raw_arg, param.type_name, False, node.line, node.column)
                bindings[param.name] = Binding(coerced, const=param.const, locked_type=param.type_name, visibility="local")
            unknown_kw = set(kwargs.keys()) - used_kwargs
            if unknown_kw:
                bad = sorted(unknown_kw)[0]
                raise OlitinError(f"unexpected keyword argument '{bad}' for '{fn.name}'", node.line, node.column, self.filename)

        if instance is not None and owner_class is not None:
            self._this_stack.append((instance, owner_class))

        saved_scope = self.scope
        self.scope = call_scope
        try:
            try:
                self._run_stmts_in_current_scope(fn.body)
                ret_vals: list[Value] = []
            except _ReturnSignal as sig:
                ret_vals = sig.values
            except _SelfReturnSignal as sig:
                ret_vals = sig.values if sig.has_value else []
        finally:
            self.scope = saved_scope
            if instance is not None and owner_class is not None:
                self._this_stack.pop()

        if fn.is_void:
            if ret_vals:
                raise OlitinError(f"void function '{fn.name}' cannot return a value", node.line, node.column, self.filename)
            return VOID

        if not ret_vals:
            if fn.no_nullable:
                raise OlitinError(f"function '{fn.name}' cannot return null, it is marked @NoNullable", node.line, node.column, self.filename)
            return VOID

        if len(ret_vals) == 1:
            v = ret_vals[0]
            if fn.return_type is None and not fn.no_nullable:
                return v
            if not fn.no_nullable and v.kind == fn.return_type:
                return v
            return self._coerce_and_validate(fn.name, v, fn.return_type, fn.no_nullable, node.line, node.column)

        if fn.return_type is not None or fn.no_nullable:
            validated = [
                self._coerce_and_validate(fn.name, v, fn.return_type, fn.no_nullable, node.line, node.column)
                for v in ret_vals
            ]
            return pack_multi(validated)

        return pack_multi(ret_vals)

    def call_value(
        self,
        callee: Value,
        args: list[Value],
        node,
        *,
        kwargs: dict[str, Value] | None = None,
    ) -> Value:
        if callee.kind == "multi":
            callee = first_value(callee)
        kind = callee.kind
        if kind == "function":
            return self._invoke_olitin_func(callee.data, args, kwargs or {}, node)

        if kind == "builtin":
            if kwargs:
                raise OlitinError(f"builtin '{callee.data.name}' does not accept keyword arguments", node.line, node.column, self.filename)
            return callee.data.fn(args, node)

        if kind == "method":
            bm: BoundMethod = callee.data
            return self._invoke_olitin_func(bm.func, args, kwargs or {}, node, instance=bm.instance, owner_class=bm.owner_class)

        if kind == "class":
            return self._instantiate_class(callee.data, args, kwargs, node)

        if kind == "super":
            sr: SuperRef = callee.data
            found = sr.parent_class.lookup_method("init")
            if found is None:
                raise OlitinError(f"parent class '{sr.parent_class.name}' has no 'init' constructor", node.line, node.column, self.filename)
            init_fn, owner = found
            return self._invoke_olitin_func(init_fn, args, kwargs or {}, node, instance=sr.instance, owner_class=owner)

        if kind == "pyobject":
            py_fn = callee.data.obj
            if not callable(py_fn):
                raise OlitinError(f"Python object {py_fn!r} is not callable", node.line, node.column, self.filename)
            py_args = [olitin_to_py(a, self, node) for a in args]
            py_kwargs = {k: olitin_to_py(v, self, node) for k, v in (kwargs or {}).items()}
            try:
                res = py_fn(*py_args, **py_kwargs)
            except OlitinError:
                raise
            except Exception as err:
                raise OlitinError(f"Python call error: {err}", node.line, node.column, self.filename)
            return py_to_olitin(res)

        raise OlitinError(f"cannot call {phrase(kind)}", node.line, node.column, self.filename)

    # --- Expression Evaluation (Ordered by Hot Path) ---

    def _eval(self, expr) -> Value:
        t = type(expr)

        if t is Literal:
            v = expr._val
            if v is not None:
                return v
            k = expr.kind
            if k == "int":
                v = make_int(expr.data)
            elif k == "bool":
                v = TRUE if expr.data else FALSE
            elif k == "null":
                v = NULL
            else:
                v = Value(k, expr.data)
            expr._val = v
            return v

        if t is Name:
            name = expr.name
            scope = self.scope
            binding = scope.bindings.get(name)
            if binding is not None:
                return binding.value
            cur = scope.parent
            while cur is not None:
                binding = cur.bindings.get(name)
                if binding is not None:
                    return binding.value
                cur = cur.parent
            b_val = self.builtins.get(name)
            if b_val is not None:
                return b_val
            raise OlitinError(f"'{name}' is not defined", expr.line, expr.column, self.filename)

        if t is Binary:
            op = expr.op
            if op == "and":
                left = self._eval(expr.left)
                if left.kind == "multi":
                    left = first_value(left)
                return first_value(self._eval(expr.right)) if is_truthy(left) else left
            if op == "or":
                left = self._eval(expr.left)
                if left.kind == "multi":
                    left = first_value(left)
                return left if is_truthy(left) else first_value(self._eval(expr.right))

            left = self._eval(expr.left)
            if left.kind == "multi":
                left = first_value(left)
            right = self._eval(expr.right)
            if right.kind == "multi":
                right = first_value(right)

            lk = left.kind
            rk = right.kind
            if lk == "int" and rk == "int":
                a = left.data
                b = right.data
                if op == "+":
                    return make_int(a + b)
                if op == "-":
                    return make_int(a - b)
                if op == "*":
                    return make_int(a * b)
                if op == "<=":
                    return TRUE if a <= b else FALSE
                if op == ">":
                    return TRUE if a > b else FALSE
                if op == "<":
                    return TRUE if a < b else FALSE
                if op == ">=":
                    return TRUE if a >= b else FALSE
                if op == "==":
                    return TRUE if a == b else FALSE
                if op == "!=":
                    return TRUE if a != b else FALSE
            return self._binary_op(op, left, right, expr)

        if t is CallExpr:
            if type(expr.callee) is MemberExpr and expr.callee.member in AUTO_PROPS and not expr.args and not expr.kwargs:
                target = first_value(self._eval(expr.callee.target))
                if target.kind not in ("scope", "super"):
                    if target.kind == "table":
                        existing = target.data.get(Value("string", expr.callee.member))
                        if existing.kind in ("function", "method", "builtin"):
                            return self.call_value(existing, [], expr)
                    if target.kind == "instance":
                        found = target.data.cls.lookup_method(expr.callee.member)
                        if found is not None:
                            fn, owner = found
                            return self.call_value(Value("method", BoundMethod(target.data, fn, owner)), [], expr)
                    return self.stdlib.eval_auto_prop(target, expr.callee.member, expr)

            callee = self._eval(expr.callee)
            if callee.kind == "multi":
                callee = first_value(callee)
            if callee.kind == "function" and not expr.kwargs:
                n = len(expr.args)
                if n == 0:
                    return self._invoke_olitin_func(callee.data, [], {}, expr)
                if n == 1:
                    a0 = self._eval(expr.args[0])
                    args = list(a0.data.values) if a0.kind == "multi" else [a0]
                    return self._invoke_olitin_func(callee.data, args, {}, expr)
                return self._invoke_olitin_func(callee.data, self._eval_expr_list(expr.args), {}, expr)

            if callee.kind == "builtin" and callee.data.name == "print" and not expr.kwargs:
                args = self._eval_call_args_for_print(expr.args)
                if args is None:
                    return VOID
                return callee.data.fn(args, expr)
            args = self._eval_expr_list(expr.args)
            kwargs = {k: first_value(self._eval(v)) for k, v in expr.kwargs} if expr.kwargs else None
            return self.call_value(callee, args, expr, kwargs=kwargs)

        if t is Unary:
            return self._unary(expr.op, first_value(self._eval(expr.expr)), expr)

        if t is IndexExpr:
            target = first_value(self._eval(expr.target))
            index = first_value(self._eval(expr.index))
            if target.kind == "table":
                return target.data.get(index)
            if target.kind == "pyobject":
                try:
                    return py_to_olitin(target.data.obj[olitin_to_py(index, self, expr)])
                except Exception as err:
                    raise OlitinError(f"Python index error: {err}", expr.line, expr.column, self.filename)
            if target.kind == "string":
                if index.kind != "int":
                    raise OlitinError("string index must be an int", expr.line, expr.column, self.filename)
                idx = index.data - 1
                return Value("string", target.data[idx]) if 0 <= idx < len(target.data) else NULL
            raise OlitinError(f"cannot index {phrase(target.kind)}", expr.line, expr.column, self.filename)

        if t is MemberExpr:
            if type(expr.target) is ThisExpr and self._this_stack:
                inst = self._this_stack[-1][0]
                if (expr.all_parents or _PARENT_NUM_RE.match(expr.member)) and expr.member not in inst.fields:
                    return self._resolve_scope_member(self.scope, expr)

            target = first_value(self._eval(expr.target))
            if target.kind == "scope":
                return self._resolve_scope_member(target.data, expr)
            if target.kind == "super":
                sr: SuperRef = target.data
                found = sr.parent_class.lookup_method(expr.member)
                if found is None:
                    raise OlitinError(f"parent class '{sr.parent_class.name}' has no method '{expr.member}'", expr.line, expr.column, self.filename)
                fn, owner = found
                return Value("method", BoundMethod(sr.instance, fn, owner))
            return self.stdlib.resolve_member(target, expr.member, expr)

        if t is ThisExpr:
            if self._this_stack:
                return Value("instance", self._this_stack[-1][0])
            return Value("scope", self.scope)

        if t is Template:
            return self._eval_template(expr)

        if t is TableExpr:
            return Value("table", self._table(expr))

        if t is ConvertExpr:
            val = first_value(self._eval(expr.expr))
            if expr.mode in ("s", "str", "string"):
                return Value("string", self.stringify_value(val, expr))
            if expr.mode in ("b", "bool", "boolean"):
                return TRUE if is_truthy(val) else FALSE
            if val.kind not in ("int", "float"):
                raise OlitinError(f"'#{expr.mode}' expects an int or a float, got {phrase(val.kind)}", expr.line, expr.column, self.filename)
            try:
                return convert_number_raw(val.data, expr.mode)
            except ValueError as err:
                raise OlitinError(str(err), expr.line, expr.column, self.filename)

        if t is RootExpr:
            deg = make_int(2) if expr.degree is None else first_value(self._eval(expr.degree))
            return self._compute_root(deg, first_value(self._eval(expr.value)), expr)

        if t is FuncExpr:
            fn = OlitinFunc(
                name="<anonymous>",
                params=expr.params,
                body=expr.body,
                closure=self.scope,
                return_type=expr.return_type,
                is_void=expr.is_void,
            )
            return Value("function", fn)

        if t is SuperExpr:
            if not self._this_stack:
                raise OlitinError("'super' can only be used inside a class method", expr.line, expr.column, self.filename)
            inst, owner_cls = self._this_stack[-1]
            if owner_cls.parent is None:
                raise OlitinError(f"class '{owner_cls.name}' has no parent class", expr.line, expr.column, self.filename)
            return Value("super", SuperRef(inst, owner_cls.parent))

        if t is DelayExpr:
            return self._eval_delay_expr(expr)

        raise OlitinError("unknown expression", expr.line, expr.column, self.filename)

    def _eval_call_args_for_print(self, arg_exprs: list) -> list[Value] | None:
        args: list[Value] = []
        last = len(arg_exprs) - 1
        for idx, arg in enumerate(arg_exprs):
            try:
                val = self._eval(arg)
            except _ReturnSignal as sig:
                if "NoPrintCancel" in self._active_tags:
                    self._deferred_return = sig.values
                    args.append(VOID)
                else:
                    raise
            else:
                if idx == last and val.kind == "multi":
                    args.extend(val.data.values)
                else:
                    args.append(first_value(val))
        return args

    def _eval_template(self, expr: Template) -> Value:
        pieces: list[str] = []
        no_print_cancel = "NoPrintCancel" in self._active_tags
        for part in expr.parts:
            if part[0] == "text":
                pieces.append(part[1])
                continue
            stmts: list[Stmt] = part[1]
            if len(stmts) == 1 and type(stmts[0]) is ExprStmt:
                try:
                    val = self._eval(stmts[0].expr)
                except _ReturnSignal as sig:
                    if no_print_cancel:
                        self._deferred_return = sig.values
                        continue
                    raise
                if val.kind != "void":
                    pieces.append(self.stringify_value(val, expr))
                continue

            hole_scope = Scope(parent=self.scope)
            try:
                pending = self._run_block(stmts, hole_scope, catch_return=False)
            except _SelfReturnSignal as sig:
                if sig.has_value:
                    pieces.append(" ".join(self.stringify_value(v, expr) for v in sig.values if v.kind != "void"))
            except _ReturnSignal as sig:
                if no_print_cancel:
                    self._deferred_return = sig.values
                    continue
                raise
            else:
                if pending is not None and pending.has_value:
                    pieces.append(" ".join(self.stringify_value(v, expr) for v in pending.values if v.kind != "void"))

        return Value("string", "".join(pieces))

    def _resolve_scope_member(self, scope: Scope, expr: MemberExpr) -> Value:
        if expr.all_parents:
            return Value("scope", scope.root())
        m = _PARENT_NUM_RE.match(expr.member)
        if m:
            steps = int(m.group(1)) if m.group(1) else 1
            cur = scope
            for _ in range(steps):
                if cur.parent is None:
                    raise OlitinError("current scope has no parent", expr.line, expr.column, self.filename)
                cur = cur.parent
            return Value("scope", cur)

        binding = scope.resolve_binding(expr.member)
        if binding is None:
            raise OlitinError(f"'{expr.member}' is not defined in that scope", expr.line, expr.column, self.filename)
        return binding.value

    def _unary(self, op: str, value: Value, expr: Unary) -> Value:
        if op == "not":
            return FALSE if is_truthy(value) else TRUE
        if value.kind not in ("int", "float"):
            raise OlitinError(f"'{op}' expects an int or a float", expr.line, expr.column, self.filename)
        if op == "+":
            return value
        return make_int(-value.data) if value.kind == "int" else Value("float", -value.data)

    def _binary_op(self, op: str, left: Value, right: Value, node) -> Value:
        if op == "==":
            return TRUE if values_equal(left, right) else FALSE
        if op == "!=":
            return FALSE if values_equal(left, right) else TRUE
        if op in ("in", "not in"):
            found = self._contains(left, right, node)
            return (FALSE if found else TRUE) if op == "not in" else (TRUE if found else FALSE)
        if op == "..":
            return Value("string", self.stringify_value(left, node) + self.stringify_value(right, node))

        if op == "+" and left.kind == "string" and right.kind == "string":
            return Value("string", left.data + right.data)

        if op in ("<", "<=", ">", ">="):
            if (left.kind in ("int", "float") and right.kind in ("int", "float")) or (
                left.kind == "string" and right.kind == "string"
            ):
                a, b = left.data, right.data
            else:
                raise OlitinError(f"cannot compare {phrase(left.kind)} and {phrase(right.kind)}", node.line, node.column, self.filename)
            if op == "<":
                return TRUE if a < b else FALSE
            if op == "<=":
                return TRUE if a <= b else FALSE
            if op == ">":
                return TRUE if a > b else FALSE
            return TRUE if a >= b else FALSE

        if left.kind not in ("int", "float") or right.kind not in ("int", "float"):
            raise OlitinError(f"'{op}' expects numbers, got {phrase(left.kind)} and {phrase(right.kind)}", node.line, node.column, self.filename)

        a, b = left.data, right.data
        both_int = left.kind == "int" and right.kind == "int"

        if op == "+":
            return make_int(a + b) if both_int else Value("float", a + b)
        if op == "-":
            return make_int(a - b) if both_int else Value("float", a - b)
        if op == "*":
            return make_int(a * b) if both_int else Value("float", a * b)
        if op == "/":
            if b == 0:
                raise OlitinError("division by zero", node.line, node.column, self.filename)
            return Value("float", a / b)
        if op == "//":
            if b == 0:
                raise OlitinError("division by zero", node.line, node.column, self.filename)
            return make_int(int(a // b))
        if op == "%":
            if b == 0:
                raise OlitinError("modulo by zero", node.line, node.column, self.filename)
            return make_int(a % b) if both_int else Value("float", a % b)
        if op == "**":
            res = a ** b
            return make_int(int(res)) if both_int and b >= 0 else Value("float", float(res))

        raise OlitinError(f"unknown operator '{op}'", node.line, node.column, self.filename)

    def _contains(self, needle: Value, haystack: Value, node) -> bool:
        if haystack.kind == "table":
            for _, v in haystack.data.entries:
                if values_equal(v, needle):
                    return True
            return False
        if haystack.kind == "string":
            if needle.kind != "string":
                raise OlitinError("'in' with a string requires a string on the left", node.line, node.column, self.filename)
            return needle.data in haystack.data
        if haystack.kind == "pyobject":
            try:
                return olitin_to_py(needle, self, node) in haystack.data.obj
            except TypeError as err:
                raise OlitinError(f"'in' error on Python object: {err}", node.line, node.column, self.filename)
        raise OlitinError(f"'in' expects a table or string on the right, got {phrase(haystack.kind)}", node.line, node.column, self.filename)

    def _compute_root(self, degree: Value, value: Value, node) -> Value:
        if degree.kind not in ("int", "float") or value.kind not in ("int", "float"):
            raise OlitinError("root operator expects numbers", node.line, node.column, self.filename)
        deg, val = degree.data, value.data
        if deg == 0:
            raise OlitinError("root degree cannot be zero", node.line, node.column, self.filename)
        if val < 0:
            if isinstance(deg, int) and deg % 2 != 0:
                res = -((-val) ** (1.0 / deg))
            else:
                raise OlitinError("cannot take an even root of a negative number", node.line, node.column, self.filename)
        else:
            res = math.sqrt(val) if deg == 2 else (val ** (1.0 / deg))
        nearest = round(res)
        if abs(res - nearest) < 1e-12:
            res = float(nearest)
        return Value("float", float(res))

    def _table(self, expr: TableExpr) -> Table:
        table = Table()
        next_index = 1
        for field in expr.fields:
            if field[0] == "item":
                val = self._eval(field[1])
                if val.kind == "multi":
                    for sub_v in val.data.values:
                        table.set(make_int(next_index), sub_v)
                        next_index += 1
                else:
                    table.set(make_int(next_index), val)
                    next_index += 1
            elif field[0] == "name":
                table.set(Value("string", field[1]), first_value(self._eval(field[2])))
            else:
                table.set(first_value(self._eval(field[1])), first_value(self._eval(field[2])))
        return table


def phrase(kind: str) -> str:
    if kind == "null":
        return "null"
    if kind[:1] in "aeiou":
        return f"an {kind}"
    return f"a {kind}"


def execute(
    source: str,
    filename: str = "<stdin>",
    *,
    stdout=None,
    stdin=None,
    sleep_fn=None,
) -> Interpreter:
    tokens = Lexer(source, filename).tokenize()
    program = Parser(tokens, filename).parse()
    interpreter = Interpreter(filename, stdout=stdout, stdin=stdin, sleep_fn=sleep_fn)
    interpreter.run(program)
    return interpreter
