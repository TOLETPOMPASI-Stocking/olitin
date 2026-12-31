"""Standard library for Olitin v0.4: math, table, string, color/Color3, io, task, require, isinstance, and dot methods."""

from functools import cmp_to_key
import math
import random as _py_random
import re

from olitin.errors import OlitinError
from olitin.pybridge import olitin_to_py, py_to_olitin
from olitin.rich import format_rich_text
from olitin.values import (
    BoundMethod,
    BuiltinFunc,
    Color,
    EnumMember,
    FALSE,
    FileHandle,
    IteratorValue,
    NULL,
    NativeType,
    OlitinClass,
    OlitinEnum,
    OlitinInstance,
    OlitinStruct,
    OlitinStructInstance,
    PyObjectValue,
    StaticMethod,
    TRUE,
    Table,
    TableFrozenError,
    TaskHandle,
    VOID,
    Value,
    first_value,
    interpolate,
    is_truthy,
    make_int,
    pack_multi,
    to_bool_value,
    to_float_value,
    to_int_value,
    values_equal,
)

AUTO_PROPS = frozenset({"tostring", "toint", "tofloat", "tobool", "type", "len"})

NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (239, 68, 68),
    "green": (34, 197, 94),
    "blue": (59, 130, 246),
    "yellow": (250, 204, 21),
    "cyan": (6, 182, 212),
    "magenta": (217, 70, 239),
    "orange": (249, 115, 22),
    "purple": (168, 85, 247),
    "pink": (236, 72, 153),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "lightgray": (211, 211, 211),
    "darkgray": (64, 64, 64),
    "lime": (132, 204, 22),
    "teal": (20, 184, 166),
    "navy": (0, 0, 128),
    "maroon": (128, 0, 0),
    "olive": (128, 128, 0),
    "gold": (255, 215, 0),
    "silver": (192, 192, 192),
    "brown": (139, 69, 19),
    "indigo": (99, 102, 241),
    "violet": (139, 92, 246),
    "coral": (255, 127, 80),
    "crimson": (220, 20, 60),
    "turquoise": (64, 224, 208),
}


def _lua_pattern_to_regex(pat: str) -> str:
    mapping = {
        "a": "[A-Za-z]",
        "A": "[^A-Za-z]",
        "c": r"[\x00-\x1f\x7f]",
        "d": r"\d",
        "D": r"\D",
        "l": "[a-z]",
        "L": "[^a-z]",
        "p": r"""[!"#$%&'()*+,\-./:;<=>?@\[\]\\^_`{|}~]""",
        "s": r"\s",
        "S": r"\S",
        "u": "[A-Z]",
        "U": "[^A-Z]",
        "w": "[A-Za-z0-9]",
        "W": "[^A-Za-z0-9]",
        "x": "[0-9A-Fa-f]",
        "X": "[^0-9A-Fa-f]",
        "%": "%",
    }
    out: list[str] = []
    i = 0
    n = len(pat)
    while i < n:
        ch = pat[i]
        if ch == "%" and i + 1 < n:
            nxt = pat[i + 1]
            out.append(mapping[nxt] if nxt in mapping else re.escape(nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _fade(t: float) -> float:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: float, b: float, t: float) -> float:
    return a + t * (b - a)


def _grad3(h: int, x: float, y: float, z: float) -> float:
    h &= 15
    u = x if h < 8 else y
    v = y if h < 4 else (x if h in (12, 14) else z)
    return (u if (h & 1) == 0 else -u) + (v if (h & 2) == 0 else -v)


_PERM = list(range(256))
_py_random.Random(1337).shuffle(_PERM)
_PERM = _PERM + _PERM


def _perlin3(x: float, y: float = 0.0, z: float = 0.0) -> float:
    X = int(math.floor(x)) & 255
    Y = int(math.floor(y)) & 255
    Z = int(math.floor(z)) & 255
    xf = x - math.floor(x)
    yf = y - math.floor(y)
    zf = z - math.floor(z)
    u = _fade(xf)
    v = _fade(yf)
    w = _fade(zf)
    A = _PERM[X] + Y
    AA = _PERM[A] + Z
    AB = _PERM[A + 1] + Z
    B = _PERM[X + 1] + Y
    BA = _PERM[B] + Z
    BB = _PERM[B + 1] + Z
    return _lerp(
        _lerp(
            _lerp(_grad3(_PERM[AA], xf, yf, zf), _grad3(_PERM[BA], xf - 1, yf, zf), u),
            _lerp(_grad3(_PERM[AB], xf, yf - 1, zf), _grad3(_PERM[BB], xf - 1, yf - 1, zf), u),
            v,
        ),
        _lerp(
            _lerp(_grad3(_PERM[AA + 1], xf, yf, zf - 1), _grad3(_PERM[BA + 1], xf - 1, yf, zf - 1), u),
            _lerp(_grad3(_PERM[AB + 1], xf, yf - 1, zf - 1), _grad3(_PERM[BB + 1], xf - 1, yf - 1, zf - 1), u),
            v,
        ),
        w,
    )


def _lua_slice_bounds(length: int, start: int, end: int | None = None) -> tuple[int, int]:
    if end is None:
        end = length
    if start < 0:
        start = length + start + 1
    if end < 0:
        end = length + end + 1
    return max(0, start - 1), min(length, end)


class StdLib:
    """Installs and manages built-in globals and dot-chained methods for an Interpreter."""

    def __init__(self, interp):
        self.interp = interp
        self.rng = _py_random.Random()

    def _err(self, msg: str, node) -> OlitinError:
        return OlitinError(msg, node.line, node.column, self.interp.filename)

    def _num(self, val: Value, name: str, node) -> int | float:
        val = first_value(val)
        if val.kind not in ("int", "float"):
            raise self._err(f"{name} expects a number, got {val.kind}", node)
        return val.data

    def _int(self, val: Value, name: str, node) -> int:
        val = first_value(val)
        if val.kind != "int":
            raise self._err(f"{name} expects an int, got {val.kind}", node)
        return val.data

    def _str(self, val: Value, name: str, node) -> str:
        val = first_value(val)
        if val.kind != "string":
            raise self._err(f"{name} expects a string, got {val.kind}", node)
        return val.data

    def _table(self, val: Value, name: str, node) -> Table:
        val = first_value(val)
        if val.kind != "table":
            raise self._err(f"{name} expects a table, got {val.kind}", node)
        return val.data

    def _color(self, val: Value, name: str, node) -> Color:
        val = first_value(val)
        if val.kind != "color":
            raise self._err(f"{name} expects a color, got {val.kind}", node)
        return val.data

    def _task(self, val: Value, name: str, node) -> TaskHandle:
        val = first_value(val)
        if val.kind != "task":
            raise self._err(f"{name} expects a task handle, got {val.kind}", node)
        return val.data

    def _fn_val(self, name: str, fn) -> Value:
        return Value("builtin", BuiltinFunc(name, fn))

    def install(self, builtins: dict[str, Value]) -> None:
        builtins["print"] = self._fn_val("print", self._b_print)
        builtins["input"] = self._fn_val("input", self._b_input)
        builtins["richPrint"] = self._fn_val("richPrint", self._b_rich_print)
        builtins["richInput"] = self._fn_val("richInput", self._b_rich_input)
        builtins["richFormat"] = self._fn_val("richFormat", self._b_rich_format)
        builtins["wait"] = self._fn_val("wait", self._b_wait)
        builtins["type"] = self._fn_val("type", self._b_type)
        builtins["isinstance"] = self._fn_val("isinstance", self._b_isinstance)
        builtins["tostring"] = self._fn_val("tostring", self._b_tostring)
        builtins["toint"] = self._fn_val("toint", self._b_toint)
        builtins["tofloat"] = self._fn_val("tofloat", self._b_tofloat)
        builtins["tobool"] = self._fn_val("tobool", self._b_tobool)
        builtins["len"] = self._fn_val("len", self._b_len)
        builtins["pairs"] = self._fn_val("pairs", self._b_pairs)
        builtins["ipairs"] = self._fn_val("ipairs", self._b_ipairs)
        builtins["range"] = self._fn_val("range", self._b_range)
        builtins["error"] = self._fn_val("error", self._b_error)
        builtins["require"] = self._fn_val("require", self._b_require)

        builtins["io"] = Value("table", self._build_io())
        builtins["math"] = Value("table", self._build_math())
        builtins["table"] = Value("table", self._build_table())
        builtins["string"] = Value("table", self._build_string())
        builtins["color"] = Value("table", self._build_color())
        builtins["Color3"] = Value("table", self._build_color3())
        builtins["task"] = Value("table", self._build_task())

    # --- Core Built-ins ---

    def _b_print(self, args: list[Value], node) -> Value:
        parts: list[str] = []
        for a in args:
            if a.kind == "void":
                continue
            parts.append(self.interp.stringify_value(a, node))
        print(" ".join(parts), file=self.interp.stdout)
        return VOID

    def _b_input(self, args: list[Value], node) -> Value:
        if len(args) > 1:
            raise self._err("input() takes at most 1 argument", node)
        if args:
            self.interp.stdout.write(interpolate(args[0]))
            self.interp.stdout.flush()
        line = self.interp.stdin.readline()
        if line.endswith("\r\n"):
            line = line[:-2]
        elif line.endswith("\n"):
            line = line[:-1]
        return Value("string", line)

    def _b_rich_format(self, args: list[Value], node) -> Value:
        parts: list[str] = []
        for a in args:
            if a.kind == "void":
                continue
            raw = self.interp.stringify_value(a, node)
            parts.append(format_rich_text(raw, NAMED_COLORS))
        return Value("string", " ".join(parts))

    def _b_rich_print(self, args: list[Value], node) -> Value:
        parts: list[str] = []
        for a in args:
            if a.kind == "void":
                continue
            raw = self.interp.stringify_value(a, node)
            parts.append(format_rich_text(raw, NAMED_COLORS))
        print(" ".join(parts), file=self.interp.stdout)
        return VOID

    def _b_rich_input(self, args: list[Value], node) -> Value:
        if len(args) > 1:
            raise self._err("richInput() takes at most 1 argument", node)
        if args and args[0].kind != "void":
            raw = self.interp.stringify_value(args[0], node)
            self.interp.stdout.write(format_rich_text(raw, NAMED_COLORS))
            self.interp.stdout.flush()
        line = self.interp.stdin.readline()
        if line.endswith("\r\n"):
            line = line[:-2]
        elif line.endswith("\n"):
            line = line[:-1]
        return Value("string", line)

    def _b_wait(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("wait() expects 1 number", node)
        secs = float(self._num(args[0], "wait()", node))
        if secs < 0:
            raise self._err("wait() duration cannot be negative", node)
        completed = self.interp.sleep_current_task(secs)
        return TRUE if completed else FALSE

    def _b_type(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("type() expects 1 argument", node)
        v = first_value(args[0])
        if v.kind == "instance":
            return Value("string", v.data.cls.name)
        if v.kind == "struct_instance":
            return Value("string", v.data.struct.name)
        if v.kind == "enum_member":
            return Value("string", v.data.enum.name)
        _S3D = {"glide":"Glide","vec3":"Vec3","vec2":"Vec2","mesh":"Mesh","object3d":"Object3D","camera3d":"Camera","scene3d":"Scene","texture":"Texture","skybox":"Skybox","sound":"Sound","weld":"Weld","link":"Link","bone":"Bone","mouse":"Mouse","gui":"GUI","ui_element":"UIElement","ui_modifier":"UIModifier","emitter2d":"ParticleEmitter2D","emitter3d":"ParticleEmitter3D"}
        if v.kind in _S3D: return Value("string", _S3D[v.kind])
        return Value("string", v.kind)

    def _b_isinstance(self, args: list[Value], node) -> Value:
        if len(args) != 2:
            raise self._err("isinstance() expects (obj, Class/Struct/Enum)", node)
        obj = first_value(args[0])
        cls = first_value(args[1])
        if cls.kind == "class":
            if obj.kind == "instance":
                return TRUE if obj.data.cls.is_subclass_of(cls.data) else FALSE
            return FALSE
        if cls.kind == "struct":
            if obj.kind == "struct_instance":
                return TRUE if obj.data.struct is cls.data else FALSE
            return FALSE
        if cls.kind == "enum":
            if obj.kind == "enum_member":
                return TRUE if obj.data.enum is cls.data else FALSE
            return FALSE
        if cls.kind == "native_type":
            return TRUE if obj.kind == cls.data.value_kind else FALSE
        if cls.kind == "builtin":
            _CK = {"space3d.Vec3":"vec3","space3d.Vec2":"vec2","space3d.Scene":"scene3d","space3d.Skybox":"skybox","space3d.Sound":"sound"}
            if cls.data.name in _CK: return TRUE if obj.kind == _CK[cls.data.name] else FALSE
        if cls.kind == "pyobject" and isinstance(cls.data.obj, type):
            py_obj = olitin_to_py(obj, self.interp, node)
            return TRUE if isinstance(py_obj, cls.data.obj) else FALSE
        raise self._err("isinstance() second argument must be a class, struct, or enum", node)

    def _b_tostring(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("tostring() expects 1 argument", node)
        return Value("string", self.interp.stringify_value(first_value(args[0]), node))

    def _b_toint(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("toint() expects 1 argument", node)
        try:
            return to_int_value(args[0])
        except ValueError as err:
            raise self._err(str(err), node)

    def _b_tofloat(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("tofloat() expects 1 argument", node)
        try:
            return to_float_value(args[0])
        except ValueError as err:
            raise self._err(str(err), node)

    def _b_tobool(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("tobool() expects 1 argument", node)
        try:
            return to_bool_value(args[0])
        except ValueError as err:
            raise self._err(str(err), node)

    def _b_len(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("len() expects 1 argument", node)
        val = first_value(args[0])
        if val.kind == "string":
            return Value("int", len(val.data))
        if val.kind == "table":
            return Value("int", val.data.length())
        if val.kind == "enum":
            return make_int(len(val.data.order))
        if val.kind == "pyobject":
            try:
                return Value("int", len(val.data.obj))
            except TypeError as err:
                raise self._err(f"len() error: {err}", node)
        raise self._err(f"len() does not support {val.kind}", node)

    def _b_pairs(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("pairs() expects 1 table", node)
        tbl = self._table(args[0], "pairs()", node)
        snapshot = list(tbl.entries)
        idx = 0

        def nxt():
            nonlocal idx
            if idx >= len(snapshot):
                return None
            k, v = snapshot[idx]
            idx += 1
            return [k, v]

        return Value("iterator", IteratorValue("pairs", nxt))

    def _b_ipairs(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("ipairs() expects 1 table", node)
        tbl = self._table(args[0], "ipairs()", node)
        idx = 1

        def nxt():
            nonlocal idx
            val = tbl.get(Value("int", idx))
            if val.kind == "null":
                return None
            cur = idx
            idx += 1
            return [Value("int", cur), val]

        return Value("iterator", IteratorValue("ipairs", nxt))

    def _b_range(self, args: list[Value], node) -> Value:
        if not (1 <= len(args) <= 3):
            raise self._err("range() expects 1 to 3 arguments", node)
        if len(args) == 1:
            start, stop, step = 1, self._int(args[0], "range()", node), 1
        elif len(args) == 2:
            start = self._int(args[0], "range()", node)
            stop = self._int(args[1], "range()", node)
            step = 1 if stop >= start else -1
        else:
            start = self._int(args[0], "range()", node)
            stop = self._int(args[1], "range()", node)
            step = self._int(args[2], "range()", node)
        if step == 0:
            raise self._err("range() step cannot be zero", node)
        cur = start

        def nxt():
            nonlocal cur
            if (step > 0 and cur > stop) or (step < 0 and cur < stop):
                return None
            val = cur
            cur += step
            return [Value("int", val)]

        return Value("iterator", IteratorValue("range", nxt))

    def _b_error(self, args: list[Value], node) -> Value:
        val = first_value(args[0]) if args else Value("string", "error")
        raise OlitinError(interpolate(val), node.line, node.column, self.interp.filename, thrown_value=val)

    def _b_require(self, args: list[Value], node) -> Value:
        if len(args) != 1:
            raise self._err("require() expects 1 module path string", node)
        mod_name = self._str(args[0], "require()", node)
        return self.interp.require_module(mod_name, node)

    # --- Luau-style Task & Cancellation Library ---

    def _build_task(self) -> Table:
        tk = Table()

        def _wait(args, node):
            secs = 0.0 if not args else float(self._num(args[0], "task.wait()", node))
            if secs < 0:
                raise self._err("task.wait() duration cannot be negative", node)
            completed = self.interp.sleep_current_task(secs)
            return TRUE if completed else FALSE

        def _spawn(args, node):
            if not args:
                raise self._err("task.spawn() expects (fn, ...args)", node)
            fn = first_value(args[0])
            if fn.kind not in ("function", "method", "builtin"):
                raise self._err("task.spawn() first argument must be a function", node)
            return self.interp.spawn_callable_task(fn, args[1:], node, delay_secs=0.0)

        def _delay(args, node):
            if len(args) < 2:
                raise self._err("task.delay() expects (seconds, fn, ...args)", node)
            secs = float(self._num(args[0], "task.delay()", node))
            if secs < 0:
                raise self._err("task.delay() duration cannot be negative", node)
            fn = first_value(args[1])
            if fn.kind not in ("function", "method", "builtin"):
                raise self._err("task.delay() second argument must be a function", node)
            return self.interp.spawn_callable_task(fn, args[2:], node, delay_secs=secs)

        def _run_file(args, node):
            if len(args) != 1:
                raise self._err("task.runFile() expects 1 file path string", node)
            path_str = self._str(args[0], "task.runFile()", node)
            return self.interp.spawn_file_task(path_str, node)

        def _cancel(args, node):
            if len(args) != 1:
                raise self._err("task.cancel() expects 1 task handle", node)
            handle = self._task(args[0], "task.cancel()", node)
            handle.cancel()
            return VOID

        def _wake(args, node):
            if len(args) != 1:
                raise self._err("task.wake() expects 1 task handle", node)
            handle = self._task(args[0], "task.wake()", node)
            handle.wake()
            return VOID

        def _cancel_all(args, node):
            self.interp.cancel_all_tasks()
            return VOID

        def _is_cancelled(args, node):
            if len(args) != 1:
                raise self._err("task.isCancelled() expects 1 task handle", node)
            return TRUE if self._task(args[0], "task.isCancelled()", node).is_cancelled else FALSE

        def _is_running(args, node):
            if len(args) != 1:
                raise self._err("task.isRunning() expects 1 task handle", node)
            return TRUE if self._task(args[0], "task.isRunning()", node).is_running else FALSE

        def _is_done(args, node):
            if len(args) != 1:
                raise self._err("task.isDone() expects 1 task handle", node)
            return TRUE if self._task(args[0], "task.isDone()", node).is_done else FALSE

        def _join(args, node):
            if len(args) not in (1, 2):
                raise self._err("task.join() expects (handle [, timeout])", node)
            handle = self._task(args[0], "task.join()", node)
            timeout = None if len(args) == 1 else float(self._num(args[1], "task.join()", node))
            return handle.join(timeout=timeout)

        def _current(args, node):
            return Value("task", self.interp.current_task)

        def _register(args, node):
            if len(args) not in (1, 2):
                raise self._err("task.register() expects (name [, handle])", node)
            name = self._str(args[0], "task.register()", node)
            handle = self.interp.current_task if len(args) == 1 else self._task(args[1], "task.register()", node)
            self.interp.register_named_task(name, handle)
            return Value("task", handle)

        def _get(args, node):
            if len(args) != 1:
                raise self._err("task.get() expects 1 task name string", node)
            name = self._str(args[0], "task.get()", node)
            found = self.interp.get_named_task(name)
            return Value("task", found) if found is not None else NULL

        for name, fn in [
            ("wait", _wait),
            ("spawn", _spawn),
            ("delay", _delay),
            ("runFile", _run_file),
            ("cancel", _cancel),
            ("wake", _wake),
            ("cancelAll", _cancel_all),
            ("isCancelled", _is_cancelled),
            ("isRunning", _is_running),
            ("isDone", _is_done),
            ("join", _join),
            ("current", _current),
            ("register", _register),
            ("get", _get),
        ]:
            tk.set(Value("string", name), self._fn_val(f"task.{name}", fn))
        return tk

    # --- IO Library ---

    def _build_io(self) -> Table:
        t = Table()
        t.set(Value("string", "read"), self._fn_val("io.read", self._io_read))
        t.set(Value("string", "write"), self._fn_val("io.write", self._io_write))
        t.set(Value("string", "open"), self._fn_val("io.open", self._io_open))
        return t

    def _io_read(self, args: list[Value], node) -> Value:
        mode = interpolate(args[0]) if args else "*l"
        line = self.interp.stdin.readline()
        if line == "":
            return NULL
        if line.endswith("\r\n"):
            line = line[:-2]
        elif line.endswith("\n"):
            line = line[:-1]
        if mode in ("*n", "n", "number"):
            stripped = line.strip()
            try:
                return Value("float", float(stripped)) if "." in stripped else Value("int", int(stripped))
            except ValueError:
                return NULL
        return Value("string", line)

    def _io_write(self, args: list[Value], node) -> Value:
        for a in args:
            if a.kind != "void":
                self.interp.stdout.write(interpolate(a))
        self.interp.stdout.flush()
        return VOID

    def _io_open(self, args: list[Value], node) -> Value:
        if not (1 <= len(args) <= 2):
            raise self._err("io.open() expects (path [, mode])", node)
        path = self._str(args[0], "io.open()", node)
        mode = self._str(args[1], "io.open()", node) if len(args) == 2 else "r"
        try:
            fp = open(path, mode, encoding="utf-8") if "b" not in mode else open(path, mode)
        except OSError as err:
            raise self._err(f"io.open() failed: {err}", node)
        return Value("file", FileHandle(path, mode, fp))

    # --- Full Luau Math Library ---

    def _build_math(self) -> Table:
        m = Table()
        m.set(Value("string", "pi"), Value("float", math.pi))
        m.set(Value("string", "huge"), Value("float", math.inf))
        m.set(Value("string", "e"), Value("float", math.e))
        m.set(Value("string", "tau"), Value("float", math.tau))

        def wrap1(name: str, fn, preserve_int: bool = False):
            def inner(args, node):
                if len(args) != 1:
                    raise self._err(f"math.{name}() expects 1 number", node)
                v = first_value(args[0])
                x = self._num(v, f"math.{name}()", node)
                res = fn(x)
                if preserve_int and v.kind == "int":
                    return Value("int", int(res))
                return Value("int" if isinstance(res, int) else "float", res)
            return self._fn_val(f"math.{name}", inner)

        for nm, fn in [
            ("abs", abs), ("acos", math.acos), ("asin", math.asin), ("atan", math.atan),
            ("ceil", math.ceil), ("cos", math.cos), ("cosh", math.cosh), ("deg", math.degrees),
            ("exp", math.exp), ("floor", math.floor), ("log10", math.log10), ("rad", math.radians),
            ("sin", math.sin), ("sinh", math.sinh), ("sqrt", math.sqrt), ("tan", math.tan), ("tanh", math.tanh),
        ]:
            m.set(Value("string", nm), wrap1(nm, fn, preserve_int=(nm == "abs")))

        def _atan2(args, node):
            if len(args) != 2:
                raise self._err("math.atan2() expects 2 numbers", node)
            return Value("float", math.atan2(self._num(args[0], "math.atan2()", node), self._num(args[1], "math.atan2()", node)))

        def _clamp(args, node):
            if len(args) != 3:
                raise self._err("math.clamp() expects (x, min, max)", node)
            x, lo, hi = [self._num(a, "math.clamp()", node) for a in args]
            if lo > hi:
                raise self._err("math.clamp() min cannot be greater than max", node)
            res = max(lo, min(hi, x))
            return Value("int" if isinstance(res, int) else "float", res)

        def _fmod(args, node):
            if len(args) != 2:
                raise self._err("math.fmod() expects 2 numbers", node)
            return Value("float", math.fmod(self._num(args[0], "math.fmod()", node), self._num(args[1], "math.fmod()", node)))

        def _frexp(args, node):
            if len(args) != 1:
                raise self._err("math.frexp() expects 1 number", node)
            mant, exp = math.frexp(self._num(args[0], "math.frexp()", node))
            return pack_multi([Value("float", mant), Value("int", exp)])

        def _ldexp(args, node):
            if len(args) != 2:
                raise self._err("math.ldexp() expects (x, exp)", node)
            return Value("float", math.ldexp(self._num(args[0], "math.ldexp()", node), self._int(args[1], "math.ldexp()", node)))

        def _lerp_fn(args, node):
            if len(args) != 3:
                raise self._err("math.lerp() expects (a, b, t)", node)
            a, b, t = [float(self._num(x, "math.lerp()", node)) for x in args]
            return Value("float", a + (b - a) * t)

        def _log(args, node):
            if len(args) == 1:
                return Value("float", math.log(self._num(args[0], "math.log()", node)))
            if len(args) == 2:
                return Value("float", math.log(self._num(args[0], "math.log()", node), self._num(args[1], "math.log()", node)))
            raise self._err("math.log() expects 1 or 2 numbers", node)

        def _map_fn(args, node):
            if len(args) != 5:
                raise self._err("math.map() expects (x, inmin, inmax, outmin, outmax)", node)
            x, inmin, inmax, outmin, outmax = [float(self._num(a, "math.map()", node)) for a in args]
            if inmax == inmin:
                raise self._err("math.map() input range cannot be zero", node)
            return Value("float", outmin + (x - inmin) * (outmax - outmin) / (inmax - inmin))

        def _max(args, node):
            if not args:
                raise self._err("math.max() expects at least 1 number", node)
            nums = [first_value(a) for a in args]
            for v in nums:
                self._num(v, "math.max()", node)
            return max(nums, key=lambda v: v.data)

        def _min(args, node):
            if not args:
                raise self._err("math.min() expects at least 1 number", node)
            nums = [first_value(a) for a in args]
            for v in nums:
                self._num(v, "math.min()", node)
            return min(nums, key=lambda v: v.data)

        def _modf(args, node):
            if len(args) != 1:
                raise self._err("math.modf() expects 1 number", node)
            frac, whole = math.modf(float(self._num(args[0], "math.modf()", node)))
            return pack_multi([Value("int", int(whole)), Value("float", frac)])

        def _noise(args, node):
            if not (1 <= len(args) <= 3):
                raise self._err("math.noise() expects 1 to 3 numbers", node)
            coords = [float(self._num(a, "math.noise()", node)) for a in args]
            while len(coords) < 3:
                coords.append(0.0)
            return Value("float", _perlin3(coords[0], coords[1], coords[2]))

        def _pow(args, node):
            if len(args) != 2:
                raise self._err("math.pow() expects 2 numbers", node)
            a, b = self._num(args[0], "math.pow()", node), self._num(args[1], "math.pow()", node)
            res = a ** b
            return Value("int", int(res)) if isinstance(a, int) and isinstance(b, int) and b >= 0 else Value("float", float(res))

        def _random(args, node):
            if len(args) == 0:
                return Value("float", self.rng.random())
            if len(args) == 1:
                hi = self._int(args[0], "math.random()", node)
                if hi < 1:
                    raise self._err("math.random(n) requires n >= 1", node)
                return Value("int", self.rng.randint(1, hi))
            if len(args) == 2:
                lo, hi = self._int(args[0], "math.random()", node), self._int(args[1], "math.random()", node)
                if lo > hi:
                    raise self._err("math.random(m, n) requires m <= n", node)
                return Value("int", self.rng.randint(lo, hi))
            raise self._err("math.random() takes 0, 1, or 2 arguments", node)

        def _randomseed(args, node):
            if len(args) != 1:
                raise self._err("math.randomseed() expects 1 number", node)
            self.rng.seed(self._num(args[0], "math.randomseed()", node))
            return VOID

        def _round(args, node):
            if len(args) != 1:
                raise self._err("math.round() expects 1 number", node)
            x = float(self._num(args[0], "math.round()", node))
            return Value("int", int(math.floor(x + 0.5)) if x >= 0 else int(math.ceil(x - 0.5)))

        def _sign(args, node):
            if len(args) != 1:
                raise self._err("math.sign() expects 1 number", node)
            x = self._num(args[0], "math.sign()", node)
            return Value("int", 1 if x > 0 else (-1 if x < 0 else 0))

        for nm, fn in [
            ("atan2", _atan2), ("clamp", _clamp), ("fmod", _fmod), ("frexp", _frexp),
            ("ldexp", _ldexp), ("lerp", _lerp_fn), ("log", _log), ("map", _map_fn),
            ("max", _max), ("min", _min), ("modf", _modf), ("noise", _noise),
            ("pow", _pow), ("random", _random), ("randomseed", _randomseed),
            ("round", _round), ("sign", _sign),
        ]:
            m.set(Value("string", nm), self._fn_val(f"math.{nm}", fn))
        return m

    # --- Full Luau Table Library ---

    def _build_table(self) -> Table:
        tb = Table()

        def _check_frozen(tbl: Table, node):
            if tbl.frozen:
                raise self._err("attempt to modify a frozen table", node)

        def _insert(args, node):
            if len(args) not in (2, 3):
                raise self._err("table.insert() expects (t, val) or (t, pos, val)", node)
            tbl = self._table(args[0], "table.insert()", node)
            _check_frozen(tbl, node)
            n = tbl.array_length()
            if len(args) == 2:
                tbl.set(Value("int", n + 1), first_value(args[1]))
            else:
                pos = self._int(args[1], "table.insert()", node)
                val = first_value(args[2])
                if pos < 1 or pos > n + 1:
                    raise self._err(f"table.insert() position {pos} out of bounds", node)
                for idx in range(n, pos - 1, -1):
                    tbl.set(Value("int", idx + 1), tbl.get(Value("int", idx)))
                tbl.set(Value("int", pos), val)
            return VOID

        def _remove(args, node):
            if len(args) not in (1, 2):
                raise self._err("table.remove() expects (t [, pos])", node)
            tbl = self._table(args[0], "table.remove()", node)
            _check_frozen(tbl, node)
            n = tbl.array_length()
            if n == 0:
                return NULL
            pos = n if len(args) == 1 else self._int(args[1], "table.remove()", node)
            if pos < 1 or pos > n:
                return NULL
            removed = tbl.get(Value("int", pos))
            for idx in range(pos, n):
                tbl.set(Value("int", idx), tbl.get(Value("int", idx + 1)))
            tbl.set(Value("int", n), NULL)
            return removed

        def _find(args, node):
            if len(args) not in (2, 3):
                raise self._err("table.find() expects (t, value [, init])", node)
            tbl = self._table(args[0], "table.find()", node)
            needle = first_value(args[1])
            init = 1 if len(args) == 2 else self._int(args[2], "table.find()", node)
            n = tbl.array_length()
            for idx in range(max(1, init), n + 1):
                if values_equal(tbl.get(Value("int", idx)), needle):
                    return Value("int", idx)
            return NULL

        def _contains(args, node):
            if len(args) != 2:
                raise self._err("table.contains() expects (t, value)", node)
            tbl = self._table(args[0], "table.contains()", node)
            needle = first_value(args[1])
            for _, v in tbl.entries:
                if values_equal(v, needle):
                    return TRUE
            return FALSE

        def _concat(args, node):
            if not (1 <= len(args) <= 4):
                raise self._err("table.concat() expects (t [, sep [, i [, j]]])", node)
            tbl = self._table(args[0], "table.concat()", node)
            sep = "" if len(args) < 2 else self._str(args[1], "table.concat()", node)
            i = 1 if len(args) < 3 else self._int(args[2], "table.concat()", node)
            j = tbl.array_length() if len(args) < 4 else self._int(args[3], "table.concat()", node)
            parts: list[str] = []
            for idx in range(i, j + 1):
                v = tbl.get(Value("int", idx))
                if v.kind == "null":
                    raise self._err(f"table.concat() encountered null at index {idx}", node)
                parts.append(interpolate(v))
            return Value("string", sep.join(parts))

        def _sort(args, node):
            if len(args) not in (1, 2):
                raise self._err("table.sort() expects (t [, comp])", node)
            tbl = self._table(args[0], "table.sort()", node)
            _check_frozen(tbl, node)
            items = tbl.items
            if len(args) == 2:
                comp_fn = first_value(args[1])

                def cmp(a: Value, b: Value) -> int:
                    if is_truthy(self.interp.call_value(comp_fn, [a, b], node)):
                        return -1
                    if is_truthy(self.interp.call_value(comp_fn, [b, a], node)):
                        return 1
                    return 0

                items.sort(key=cmp_to_key(cmp))
            else:
                try:
                    items.sort(key=lambda v: v.data)
                except TypeError:
                    raise self._err("table.sort() cannot compare mixed element types", node)
            for idx, val in enumerate(items, start=1):
                tbl.set(Value("int", idx), val)
            return VOID

        def _clone(args, node):
            if len(args) != 1:
                raise self._err("table.clone() expects 1 table", node)
            return Value("table", self._table(args[0], "table.clone()", node).clone())

        def _clear(args, node):
            if len(args) != 1:
                raise self._err("table.clear() expects 1 table", node)
            try:
                self._table(args[0], "table.clear()", node).clear()
            except TableFrozenError as err:
                raise self._err(str(err), node)
            return VOID

        def _freeze(args, node):
            if len(args) != 1:
                raise self._err("table.freeze() expects 1 table", node)
            tbl = self._table(args[0], "table.freeze()", node)
            tbl.frozen = True
            return args[0]

        def _isfrozen(args, node):
            if len(args) != 1:
                raise self._err("table.isfrozen() expects 1 table", node)
            return TRUE if self._table(args[0], "table.isfrozen()", node).frozen else FALSE

        def _create(args, node):
            if len(args) not in (1, 2):
                raise self._err("table.create() expects (count [, value])", node)
            count = self._int(args[0], "table.create()", node)
            if count < 0:
                raise self._err("table.create() count cannot be negative", node)
            new_t = Table()
            if len(args) == 2:
                val = first_value(args[1])
                if val.kind != "null":
                    for i in range(1, count + 1):
                        new_t.set(Value("int", i), val)
            return Value("table", new_t)

        def _move(args, node):
            if len(args) not in (4, 5):
                raise self._err("table.move() expects (a1, f, e, t [, a2])", node)
            src = self._table(args[0], "table.move()", node)
            f, e, dst_idx = [self._int(args[i], "table.move()", node) for i in (1, 2, 3)]
            dst = src if len(args) == 4 else self._table(args[4], "table.move()", node)
            _check_frozen(dst, node)
            if e >= f:
                vals = [src.get(Value("int", i)) for i in range(f, e + 1)]
                for offset, val in enumerate(vals):
                    dst.set(Value("int", dst_idx + offset), val)
            return Value("table", dst)

        def _pack(args, node):
            res = Table()
            for i, val in enumerate(args, start=1):
                res.set(Value("int", i), first_value(val))
            res.set(Value("string", "n"), Value("int", len(args)))
            return Value("table", res)

        def _unpack(args, node):
            if not (1 <= len(args) <= 3):
                raise self._err("table.unpack() expects (t [, i [, j]])", node)
            tbl = self._table(args[0], "table.unpack()", node)
            i = 1 if len(args) < 2 else self._int(args[1], "table.unpack()", node)
            j = tbl.array_length() if len(args) < 3 else self._int(args[2], "table.unpack()", node)
            return pack_multi([tbl.get(Value("int", idx)) for idx in range(i, j + 1)])

        def _maxn(args, node):
            if len(args) != 1:
                raise self._err("table.maxn() expects 1 table", node)
            tbl = self._table(args[0], "table.maxn()", node)
            best = 0
            for k, _ in tbl.entries:
                if k.kind == "int" and k.data > best:
                    best = k.data
            return Value("int", best)

        def _keys(args, node):
            if len(args) != 1:
                raise self._err("table.keys() expects 1 table", node)
            tbl = self._table(args[0], "table.keys()", node)
            out = Table()
            for idx, (k, _) in enumerate(tbl.entries, start=1):
                out.set(Value("int", idx), k)
            return Value("table", out)

        def _values(args, node):
            if len(args) != 1:
                raise self._err("table.values() expects 1 table", node)
            tbl = self._table(args[0], "table.values()", node)
            out = Table()
            for idx, (_, v) in enumerate(tbl.entries, start=1):
                out.set(Value("int", idx), v)
            return Value("table", out)

        for name, fn in [
            ("insert", _insert), ("remove", _remove), ("find", _find), ("contains", _contains),
            ("concat", _concat), ("sort", _sort), ("clone", _clone), ("clear", _clear),
            ("freeze", _freeze), ("isfrozen", _isfrozen), ("create", _create), ("move", _move),
            ("pack", _pack), ("unpack", _unpack), ("maxn", _maxn), ("keys", _keys), ("values", _values),
        ]:
            tb.set(Value("string", name), self._fn_val(f"table.{name}", fn))
        return tb

    # --- Full Luau String Library ---

    def _build_string(self) -> Table:
        st = Table()

        def _upper(args, node):
            if len(args) != 1:
                raise self._err("string.upper() expects 1 string", node)
            return Value("string", self._str(args[0], "string.upper()", node).upper())

        def _lower(args, node):
            if len(args) != 1:
                raise self._err("string.lower() expects 1 string", node)
            return Value("string", self._str(args[0], "string.lower()", node).lower())

        def _len(args, node):
            if len(args) != 1:
                raise self._err("string.len() expects 1 string", node)
            return Value("int", len(self._str(args[0], "string.len()", node)))

        def _reverse(args, node):
            if len(args) != 1:
                raise self._err("string.reverse() expects 1 string", node)
            return Value("string", self._str(args[0], "string.reverse()", node)[::-1])

        def _trim(args, node):
            if len(args) not in (1, 2):
                raise self._err("string.trim() expects (s [, chars])", node)
            s = self._str(args[0], "string.trim()", node)
            return Value("string", s.strip(self._str(args[1], "string.trim()", node)) if len(args) == 2 else s.strip())

        def _rep(args, node):
            if len(args) not in (2, 3):
                raise self._err("string.rep() expects (s, n [, sep])", node)
            s = self._str(args[0], "string.rep()", node)
            n = self._int(args[1], "string.rep()", node)
            sep = "" if len(args) == 2 else self._str(args[2], "string.rep()", node)
            return Value("string", "" if n <= 0 else sep.join([s] * n))

        def _sub(args, node):
            if len(args) not in (2, 3):
                raise self._err("string.sub() expects (s, i [, j])", node)
            s = self._str(args[0], "string.sub()", node)
            i = self._int(args[1], "string.sub()", node)
            j = len(s) if len(args) == 2 else self._int(args[2], "string.sub()", node)
            lo, hi = _lua_slice_bounds(len(s), i, j)
            return Value("string", "" if lo >= hi else s[lo:hi])

        def _split(args, node):
            if len(args) not in (1, 2):
                raise self._err("string.split() expects (s [, sep])", node)
            s = self._str(args[0], "string.split()", node)
            sep = "," if len(args) == 1 else self._str(args[1], "string.split()", node)
            parts = list(s) if sep == "" else s.split(sep)
            tbl = Table()
            for idx, p in enumerate(parts, start=1):
                tbl.set(Value("int", idx), Value("string", p))
            return Value("table", tbl)

        def _byte(args, node):
            if not (1 <= len(args) <= 3):
                raise self._err("string.byte() expects (s [, i [, j]])", node)
            s = self._str(args[0], "string.byte()", node)
            i = 1 if len(args) < 2 else self._int(args[1], "string.byte()", node)
            j = i if len(args) < 3 else self._int(args[2], "string.byte()", node)
            lo, hi = _lua_slice_bounds(len(s), i, j)
            return VOID if lo >= hi else pack_multi([Value("int", ord(ch)) for ch in s[lo:hi]])

        def _char(args, node):
            chars = []
            for a in args:
                code = self._int(a, "string.char()", node)
                try:
                    chars.append(chr(code))
                except ValueError:
                    raise self._err(f"invalid character code {code}", node)
            return Value("string", "".join(chars))

        def _find(args, node):
            if not (2 <= len(args) <= 4):
                raise self._err("string.find() expects (s, pattern [, init [, plain]])", node)
            s = self._str(args[0], "string.find()", node)
            pat = self._str(args[1], "string.find()", node)
            init = 1 if len(args) < 3 else self._int(args[2], "string.find()", node)
            plain = False if len(args) < 4 else is_truthy(args[3])
            if init < 0:
                init = max(1, len(s) + init + 1)
            start0 = max(0, init - 1)
            if plain:
                pos = s.find(pat, start0)
                return NULL if pos == -1 else pack_multi([Value("int", pos + 1), Value("int", pos + len(pat))])
            try:
                m = re.search(_lua_pattern_to_regex(pat), s[start0:])
            except re.error as err:
                raise self._err(f"invalid pattern: {err}", node)
            if not m:
                return NULL
            res = [Value("int", start0 + m.start() + 1), Value("int", start0 + m.end())]
            for g in m.groups():
                res.append(Value("string", g) if g is not None else NULL)
            return pack_multi(res)

        def _match(args, node):
            if not (2 <= len(args) <= 3):
                raise self._err("string.match() expects (s, pattern [, init])", node)
            s = self._str(args[0], "string.match()", node)
            pat = self._str(args[1], "string.match()", node)
            init = 1 if len(args) < 3 else self._int(args[2], "string.match()", node)
            if init < 0:
                init = max(1, len(s) + init + 1)
            start0 = max(0, init - 1)
            try:
                m = re.search(_lua_pattern_to_regex(pat), s[start0:])
            except re.error as err:
                raise self._err(f"invalid pattern: {err}", node)
            if not m:
                return NULL
            if m.groups():
                return pack_multi([Value("string", g) if g is not None else NULL for g in m.groups()])
            return Value("string", m.group(0))

        def _gmatch(args, node):
            if len(args) != 2:
                raise self._err("string.gmatch() expects (s, pattern)", node)
            s = self._str(args[0], "string.gmatch()", node)
            pat = self._str(args[1], "string.gmatch()", node)
            try:
                matches = list(re.finditer(_lua_pattern_to_regex(pat), s))
            except re.error as err:
                raise self._err(f"invalid pattern: {err}", node)
            idx = 0

            def nxt():
                nonlocal idx
                if idx >= len(matches):
                    return None
                m = matches[idx]
                idx += 1
                if m.groups():
                    return [Value("string", g) if g is not None else NULL for g in m.groups()]
                return [Value("string", m.group(0))]

            return Value("iterator", IteratorValue("string.gmatch", nxt))

        def _gsub(args, node):
            if not (3 <= len(args) <= 4):
                raise self._err("string.gsub() expects (s, pattern, repl [, n])", node)
            s = self._str(args[0], "string.gsub()", node)
            pat = self._str(args[1], "string.gsub()", node)
            repl = first_value(args[2])
            count = 0 if len(args) < 4 else max(0, self._int(args[3], "string.gsub()", node))
            try:
                regex = re.compile(_lua_pattern_to_regex(pat))
            except re.error as err:
                raise self._err(f"invalid pattern: {err}", node)

            if repl.kind == "string":
                new_s, num = regex.subn(repl.data, s, count=count)
                return pack_multi([Value("string", new_s), Value("int", num)])
            if repl.kind in ("function", "method", "builtin"):
                def py_repl(m):
                    call_args = (
                        [Value("string", g) if g is not None else NULL for g in m.groups()]
                        if m.groups()
                        else [Value("string", m.group(0))]
                    )
                    out = first_value(self.interp.call_value(repl, call_args, node))
                    return m.group(0) if out.kind in ("null", "void") else interpolate(out)

                new_s, num = regex.subn(py_repl, s, count=count)
                return pack_multi([Value("string", new_s), Value("int", num)])
            if repl.kind == "table":
                def tbl_repl(m):
                    key = m.group(1) if m.groups() else m.group(0)
                    out = repl.data.get(Value("string", key))
                    return m.group(0) if out.kind == "null" else interpolate(out)

                new_s, num = regex.subn(tbl_repl, s, count=count)
                return pack_multi([Value("string", new_s), Value("int", num)])
            raise self._err("string.gsub() replacement must be a string, table, or function", node)

        def _format(args, node):
            if not args:
                raise self._err("string.format() expects a format string", node)
            fmt = self._str(args[0], "string.format()", node)
            py_args = tuple(
                (interpolate(a) if a.kind not in ("int", "float", "string") else a.data)
                for a in args[1:]
            )
            try:
                return Value("string", fmt % py_args)
            except (TypeError, ValueError) as err:
                raise self._err(f"string.format() error: {err}", node)

        def _startswith(args, node):
            if len(args) != 2:
                raise self._err("string.startswith() expects (s, prefix)", node)
            return TRUE if self._str(args[0], "string.startswith()", node).startswith(self._str(args[1], "string.startswith()", node)) else FALSE

        def _endswith(args, node):
            if len(args) != 2:
                raise self._err("string.endswith() expects (s, suffix)", node)
            return TRUE if self._str(args[0], "string.endswith()", node).endswith(self._str(args[1], "string.endswith()", node)) else FALSE

        def _replace(args, node):
            if len(args) not in (3, 4):
                raise self._err("string.replace() expects (s, old, new [, count])", node)
            s = self._str(args[0], "string.replace()", node)
            old = self._str(args[1], "string.replace()", node)
            new = self._str(args[2], "string.replace()", node)
            if len(args) == 4:
                return Value("string", s.replace(old, new, self._int(args[3], "string.replace()", node)))
            return Value("string", s.replace(old, new))

        self._string_funcs = {
            "upper": _upper, "lower": _lower, "len": _len, "reverse": _reverse,
            "trim": _trim, "rep": _rep, "sub": _sub, "split": _split,
            "byte": _byte, "char": _char, "find": _find, "match": _match,
            "gmatch": _gmatch, "gsub": _gsub, "format": _format,
            "startswith": _startswith, "endswith": _endswith, "replace": _replace,
        }
        for name, fn in self._string_funcs.items():
            st.set(Value("string", name), self._fn_val(f"string.{name}", fn))
        return st

    # --- Color & Luau Color3 Libraries ---

    def _color_new(self, args, node) -> Value:
        if len(args) == 0:
            return Value("color", Color.new(0, 0, 0))
        if len(args) != 3:
            raise self._err("Color3.new() expects 0 or 3 numbers (0..1)", node)
        return Value("color", Color.new(*[self._num(a, "Color3.new()", node) for a in args]))

    def _color_rgb(self, args, node) -> Value:
        if len(args) != 3:
            raise self._err("Color3.fromRGB() expects 3 numbers (0..255)", node)
        return Value("color", Color.from_rgb(*[self._num(a, "Color3.fromRGB()", node) for a in args]))

    def _color_hsv(self, args, node) -> Value:
        if len(args) != 3:
            raise self._err("Color3.fromHSV() expects 3 numbers (h, s, v in 0..1)", node)
        return Value("color", Color.from_hsv(*[self._num(a, "Color3.fromHSV()", node) for a in args]))

    def _color_hsl(self, args, node) -> Value:
        if len(args) != 3:
            raise self._err("Color3.fromHSL() expects 3 numbers (h, s, l in 0..1)", node)
        return Value("color", Color.from_hsl(*[self._num(a, "Color3.fromHSL()", node) for a in args]))

    def _color_hex(self, args, node) -> Value:
        if len(args) != 1:
            raise self._err("Color3.fromHex() expects 1 hex string", node)
        try:
            return Value("color", Color.from_hex(self._str(args[0], "Color3.fromHex()", node)))
        except ValueError as err:
            raise self._err(str(err), node)

    def _build_color3(self) -> Table:
        c3 = Table()
        c3.set(Value("string", "new"), self._fn_val("Color3.new", self._color_new))
        c3.set(Value("string", "fromRGB"), self._fn_val("Color3.fromRGB", self._color_rgb))
        c3.set(Value("string", "fromHSV"), self._fn_val("Color3.fromHSV", self._color_hsv))
        c3.set(Value("string", "fromHSL"), self._fn_val("Color3.fromHSL", self._color_hsl))
        c3.set(Value("string", "fromHex"), self._fn_val("Color3.fromHex", self._color_hex))
        return c3

    def _build_color(self) -> Table:
        ct = Table()
        for name, (r, g, b) in NAMED_COLORS.items():
            ct.set(Value("string", name), Value("color", Color.from_rgb(r, g, b)))

        ct.set(Value("string", "new"), self._fn_val("color.new", self._color_new))
        ct.set(Value("string", "rgb"), self._fn_val("color.rgb", self._color_rgb))
        ct.set(Value("string", "hsv"), self._fn_val("color.hsv", self._color_hsv))
        ct.set(Value("string", "hsl"), self._fn_val("color.hsl", self._color_hsl))
        ct.set(Value("string", "hex"), self._fn_val("color.hex", self._color_hex))

        def _set(args, node):
            if len(args) != 1:
                raise self._err("color.set() expects 1 color", node)
            self.interp.stdout.write(self._color(args[0], "color.set()", node).ansi_fg())
            self.interp.stdout.flush()
            return VOID

        def _bg(args, node):
            if len(args) != 1:
                raise self._err("color.bg() expects 1 color", node)
            self.interp.stdout.write(self._color(args[0], "color.bg()", node).ansi_bg())
            self.interp.stdout.flush()
            return VOID

        def _reset(args, node):
            self.interp.stdout.write("\033[0m")
            self.interp.stdout.flush()
            return VOID

        def _paint(args, node):
            if len(args) not in (2, 3):
                raise self._err("color.paint() expects (text, fgColor [, bgColor])", node)
            txt = interpolate(first_value(args[0]))
            fg = self._color(args[1], "color.paint()", node)
            prefix = fg.ansi_fg()
            if len(args) == 3:
                prefix += self._color(args[2], "color.paint()", node).ansi_bg()
            return Value("string", f"{prefix}{txt}\033[0m")

        ct.set(Value("string", "set"), self._fn_val("color.set", _set))
        ct.set(Value("string", "bg"), self._fn_val("color.bg", _bg))
        ct.set(Value("string", "reset"), self._fn_val("color.reset", _reset))
        ct.set(Value("string", "paint"), self._fn_val("color.paint", _paint))
        return ct

    # --- Chained Dot Properties & Methods ---

    def eval_auto_prop(self, target: Value, prop: str, node) -> Value:
        if prop == "tostring":
            return Value("string", self.interp.stringify_value(target, node))
        if prop == "toint":
            return self._b_toint([target], node)
        if prop == "tofloat":
            return self._b_tofloat([target], node)
        if prop == "tobool":
            return self._b_tobool([target], node)
        if prop == "type":
            if target.kind == "instance":
                return Value("string", target.data.cls.name)
            if target.kind == "struct_instance":
                return Value("string", target.data.struct.name)
            if target.kind == "enum_member":
                return Value("string", target.data.enum.name)
            _S3D = {"glide":"Glide","vec3":"Vec3","vec2":"Vec2","mesh":"Mesh","object3d":"Object3D","camera3d":"Camera","scene3d":"Scene","texture":"Texture","skybox":"Skybox","sound":"Sound","weld":"Weld","link":"Link","bone":"Bone","mouse":"Mouse","gui":"GUI","ui_element":"UIElement","ui_modifier":"UIModifier","emitter2d":"ParticleEmitter2D","emitter3d":"ParticleEmitter3D"}
            if target.kind in _S3D: return Value("string", _S3D[target.kind])
            return Value("string", target.kind)
        if prop == "len":
            return self._b_len([target], node)
        raise self._err(f"unknown property '.{prop}'", node)

    def resolve_member(self, target: Value, member: str, node) -> Value:
        # Python object attribute access!
        if target.kind == "pyobject":
            py_obj = target.data.obj
            if hasattr(py_obj, member):
                try:
                    return py_to_olitin(getattr(py_obj, member))
                except Exception as err:
                    raise self._err(f"Python attribute error on '.{member}': {err}", node)
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"Python object has no attribute '{member}'", node)

        # Class static fields & methods (`ClassName.staticMember`)
        if target.kind == "class":
            cls_obj: OlitinClass = target.data
            sf = cls_obj.lookup_static_field(member)
            if sf is not None:
                binding, owner = sf
                self.interp.check_member_access(owner, binding.visibility, binding.is_protected, member, node)
                return binding.value
            sm = cls_obj.lookup_static_method(member)
            if sm is not None:
                fn, owner = sm
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("static_method", StaticMethod(fn, owner))
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"class '{cls_obj.name}' has no @Static member '{member}'", node)

        # Struct static fields & methods (`StructName.staticMember`)
        if target.kind == "struct":
            st_obj: OlitinStruct = target.data
            sf = st_obj.lookup_static_field(member)
            if sf is not None:
                binding, owner = sf
                self.interp.check_member_access(owner, binding.visibility, binding.is_protected, member, node)
                return binding.value
            sm = st_obj.lookup_static_method(member)
            if sm is not None:
                fn, owner = sm
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("static_method", StaticMethod(fn, owner))
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"struct '{st_obj.name}' has no @Static member '{member}'", node)

        # Enum members & helpers (`Yon.Kuzey`, `Yon.values()`, `Yon.fromValue(v)`)
        if target.kind == "enum":
            en: OlitinEnum = target.data
            if en.deprecated_msg is not None:
                self.interp.warn_deprecated(en.name, en.deprecated_msg)
            if member in en.members:
                return Value("enum_member", en.members[member])
            if member == "values":
                def _en_values(args, n):
                    t = Table()
                    for idx, em in enumerate(en.order, start=1):
                        t.set(make_int(idx), Value("enum_member", em))
                    return Value("table", t)
                return self._fn_val(f"{en.name}.values", _en_values)
            if member == "fromValue":
                def _en_from_val(args, n):
                    if len(args) != 1:
                        raise self._err(f"{en.name}.fromValue() expects 1 argument", n)
                    needle = first_value(args[0])
                    for em in en.order:
                        if values_equal(em.value, needle):
                            return Value("enum_member", em)
                    return NULL
                return self._fn_val(f"{en.name}.fromValue", _en_from_val)
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"enum '{en.name}' has no member '{member}'", node)

        # Enum member properties (`.name`, `.value`, `.enum`)
        if target.kind == "enum_member":
            em: EnumMember = target.data
            if member == "name":
                return Value("string", em.name)
            if member == "value":
                return em.value
            if member == "enum":
                return Value("enum", em.enum)
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"enum member '{em.enum.name}.{em.name}' has no property '.{member}'", node)

        # Class instance fields & methods (with local private / @Protected enforcement + static fallback)
        if target.kind == "instance":
            inst: OlitinInstance = target.data
            if member in inst.fields:
                b = inst.fields[member]
                self.interp.check_member_access(b.owner_class or inst.cls, b.visibility, b.is_protected, member, node)
                return b.value
            found = inst.cls.lookup_method(member)
            if found is not None:
                fn, owner = found
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("method", BoundMethod(inst, fn, owner))
            sf = inst.cls.lookup_static_field(member)
            if sf is not None:
                binding, owner = sf
                self.interp.check_member_access(owner, binding.visibility, binding.is_protected, member, node)
                return binding.value
            sm = inst.cls.lookup_static_method(member)
            if sm is not None:
                fn, owner = sm
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("static_method", StaticMethod(fn, owner))
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"'{inst.cls.name}' instance has no field or method '{member}'", node)

        # Struct instance fields & methods
        if target.kind == "struct_instance":
            si: OlitinStructInstance = target.data
            if member in si.fields:
                b = si.fields[member]
                self.interp.check_member_access(b.owner_class or si.struct, b.visibility, b.is_protected, member, node)
                return b.value
            found = si.struct.lookup_method(member)
            if found is not None:
                fn, owner = found
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("method", BoundMethod(si, fn, owner))
            sf = si.struct.lookup_static_field(member)
            if sf is not None:
                binding, owner = sf
                self.interp.check_member_access(owner, binding.visibility, binding.is_protected, member, node)
                return binding.value
            sm = si.struct.lookup_static_method(member)
            if sm is not None:
                fn, owner = sm
                self.interp.check_member_access(owner, fn.visibility, fn.is_protected, member, node)
                return Value("static_method", StaticMethod(fn, owner))
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"'{si.struct.name}' struct has no field or method '{member}'", node)

        # TaskHandle convenient methods (`t.cancel()`, `t.wake()`, `t.join()`, `t.isCancelled`, etc.)
        if target.kind == "glide":
            anim = target.data
            if member == "play":
                def _g_play(args, n):
                    anim.play()
                    return VOID
                return self._fn_val("Glide.play", _g_play)
            if member == "pause":
                def _g_pause(args, n):
                    anim.pause()
                    return VOID
                return self._fn_val("Glide.pause", _g_pause)
            if member == "resume":
                def _g_resume(args, n):
                    anim.resume()
                    return VOID
                return self._fn_val("Glide.resume", _g_resume)
            if member == "cancel":
                def _g_cancel(args, n):
                    anim.cancel()
                    return VOID
                return self._fn_val("Glide.cancel", _g_cancel)
            if member == "wait":
                def _g_wait(args, n):
                    anim.wait()
                    return VOID
                return self._fn_val("Glide.wait", _g_wait)
            if member == "state":
                return Value("string", anim.state)
            if member == "progress":
                return Value("float", float(anim.progress))
            if member == "duration":
                return Value("float", float(anim.duration))
            if member == "isPlaying":
                return TRUE if anim.state == "Playing" else FALSE
            if member == "isPaused":
                return TRUE if anim.state == "Paused" else FALSE
            if member == "isCancelled":
                return TRUE if anim.state == "Cancelled" else FALSE
            if member == "isDone":
                return TRUE if anim.state in ("Completed", "Cancelled") else FALSE
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"Glide has no property or method '.{member}'", node)

        if target.kind in ("vec3","vec2","mesh","object3d","camera3d","scene3d","texture","skybox","sound","weld","link","bone","mouse","gui","ui_element","ui_modifier","emitter2d","emitter3d"):
            from olitin.libs.space3d import resolve_space3d_member
            found = resolve_space3d_member(self, target, member, node)
            if found is not None: return found
            if member in AUTO_PROPS: return self.eval_auto_prop(target, member, node)
            raise self._err(f"{target.kind} has no property or method '.{member}'", node)

        if target.kind == "task":
            h: TaskHandle = target.data
            if member == "cancel":
                return self._fn_val("task.cancel", lambda args, n: (h.cancel(), VOID)[1])
            if member == "wake":
                return self._fn_val("task.wake", lambda args, n: (h.wake(), VOID)[1])
            if member == "join":
                return self._fn_val(
                    "task.join",
                    lambda args, n: h.join(None if not args else float(self._num(args[0], "task.join()", n))),
                )
            if member == "isCancelled":
                return TRUE if h.is_cancelled else FALSE
            if member == "isRunning":
                return TRUE if h.is_running else FALSE
            if member == "isDone":
                return TRUE if h.is_done else FALSE
            if member == "id":
                return Value("int", h.id)
            if member == "name":
                return Value("string", h.name)
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            raise self._err(f"task has no property or method '.{member}'", node)

        # Tables check their own keys FIRST, then fall back to universal auto-props
        if target.kind == "table":
            found = target.data.get(Value("string", member))
            if found.kind != "null":
                return found
            if member in AUTO_PROPS:
                return self.eval_auto_prop(target, member, node)
            return NULL

        if member in AUTO_PROPS:
            return self.eval_auto_prop(target, member, node)

        if target.kind == "string":
            if member in self._string_funcs and member != "char":
                fn = self._string_funcs[member]
                return self._fn_val(f"string.{member}", lambda args, n: fn([target, *args], n))
            raise self._err(f"string has no property or method '.{member}'", node)

        if target.kind == "color":
            c: Color = target.data
            if member in ("R", "r"):
                return Value("float", c.r)
            if member in ("G", "g"):
                return Value("float", c.g)
            if member in ("B", "b"):
                return Value("float", c.b)
            if member == "r255":
                return Value("int", c.r255)
            if member == "g255":
                return Value("int", c.g255)
            if member == "b255":
                return Value("int", c.b255)
            if member == "hex":
                return Value("string", c.to_hex())
            if member == "ansi":
                return Value("string", c.ansi_fg())
            if member == "bg":
                return Value("string", c.ansi_bg())
            if member in ("ToHex", "toHex"):
                return self._fn_val("Color3.ToHex", lambda args, n: Value("string", c.to_hex()))
            if member in ("ToHSV", "toHSV"):
                def _to_hsv(args, n):
                    h, s, v = c.to_hsv()
                    return pack_multi([Value("float", h), Value("float", s), Value("float", v)])
                return self._fn_val("Color3.ToHSV", _to_hsv)
            if member in ("ToHSL", "toHSL"):
                def _to_hsl(args, n):
                    h, s, l = c.to_hsl()
                    return pack_multi([Value("float", h), Value("float", s), Value("float", l)])
                return self._fn_val("Color3.ToHSL", _to_hsl)
            if member in ("ToRGB", "toRGB"):
                return self._fn_val(
                    "Color3.ToRGB",
                    lambda args, n: pack_multi([Value("int", c.r255), Value("int", c.g255), Value("int", c.b255)]),
                )
            if member in ("Lerp", "lerp"):
                def _c_lerp(args, n):
                    if len(args) != 2:
                        raise self._err("Color3.Lerp() expects (otherColor, alpha)", n)
                    return Value("color", c.lerp(self._color(args[0], "Color3.Lerp()", n), self._num(args[1], "Color3.Lerp()", n)))
                return self._fn_val("Color3.Lerp", _c_lerp)
            if member == "paint":
                def _c_paint(args, n):
                    if len(args) != 1:
                        raise self._err("color.paint() expects 1 text argument", n)
                    return Value("string", f"{c.ansi_fg()}{interpolate(first_value(args[0]))}\033[0m")
                return self._fn_val("color.paint", _c_paint)
            raise self._err(f"color has no property or method '.{member}'", node)

        if target.kind == "file":
            fh: FileHandle = target.data
            if member == "read":
                def _f_read(args, n):
                    size = -1 if not args else self._int(args[0], "file.read()", n)
                    try:
                        return Value("string", fh.fp.read(size))
                    except OSError as err:
                        raise self._err(f"file.read() failed: {err}", n)
                return self._fn_val("file.read", _f_read)
            if member == "readline":
                def _f_rl(args, n):
                    line = fh.fp.readline()
                    return NULL if line == "" else Value("string", line.rstrip("\r\n"))
                return self._fn_val("file.readline", _f_rl)
            if member == "write":
                def _f_write(args, n):
                    try:
                        for a in args:
                            fh.fp.write(interpolate(first_value(a)))
                        fh.fp.flush()
                    except OSError as err:
                        raise self._err(f"file.write() failed: {err}", n)
                    return VOID
                return self._fn_val("file.write", _f_write)
            if member == "close":
                return self._fn_val("file.close", lambda args, n: (fh.close(), VOID)[1])
            if member == "closed":
                return TRUE if fh.fp.closed else FALSE
            raise self._err(f"file has no property or method '.{member}'", node)

        raise self._err(f"cannot access '.{member}' on {target.kind}", node)
