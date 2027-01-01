"""Runtime values: primitives, color, tables, functions, classes, structs, enums, tasks, Python objects."""

import colorsys
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
import math
import re
import threading
import time
from typing import Any, Callable


class TableFrozenError(Exception):
    """Raised internally when attempting to mutate a frozen table."""


class TaskCancelledSignal(Exception):
    """Internal control-flow exception raised when a running task is cancelled."""


@dataclass
class Table:
    """Lua-style 1-based unified table preserving insertion order, with Luau freeze support."""

    entries: list[tuple["Value", "Value"]] = field(default_factory=list)
    frozen: bool = False

    def get(self, key: "Value") -> "Value":
        for existing, val in self.entries:
            if same_key(existing, key):
                return val
        return NULL

    def set(self, key: "Value", value: "Value") -> None:
        if self.frozen:
            raise TableFrozenError("attempt to modify a frozen table")
        if value.kind == "null":
            self.entries = [(k, v) for k, v in self.entries if not same_key(k, key)]
            return
        for index, (existing, _) in enumerate(self.entries):
            if same_key(existing, key):
                self.entries[index] = (key, value)
                return
        self.entries.append((key, value))

    def clear(self) -> None:
        if self.frozen:
            raise TableFrozenError("attempt to modify a frozen table")
        self.entries.clear()

    def clone(self) -> "Table":
        return Table(entries=list(self.entries), frozen=False)

    def length(self) -> int:
        idx = 1
        while self.get(Value("int", idx)).kind != "null":
            idx += 1
        if idx > 1:
            return idx - 1
        return len(self.entries)

    def array_length(self) -> int:
        idx = 1
        while self.get(Value("int", idx)).kind != "null":
            idx += 1
        return idx - 1

    @property
    def items(self) -> list["Value"]:
        result: list[Value] = []
        idx = 1
        while True:
            val = self.get(Value("int", idx))
            if val.kind == "null":
                break
            result.append(val)
            idx += 1
        return result

    @property
    def fields(self) -> list[tuple["Value", "Value"]]:
        seq_len = len(self.items)
        result: list[tuple[Value, Value]] = []
        for k, v in self.entries:
            if k.kind == "int" and 1 <= k.data <= seq_len:
                continue
            result.append((k, v))
        return result


@dataclass(frozen=True)
class Color:
    """First-class Color / Luau Color3 value (channels stored in 0.0..1.0)."""

    r: float
    g: float
    b: float

    @staticmethod
    def _clamp01(x: float) -> float:
        return max(0.0, min(1.0, float(x)))

    @classmethod
    def new(cls, r: float = 0.0, g: float = 0.0, b: float = 0.0) -> "Color":
        return cls(cls._clamp01(r), cls._clamp01(g), cls._clamp01(b))

    @classmethod
    def from_rgb(cls, r: float, g: float, b: float) -> "Color":
        return cls(cls._clamp01(r / 255.0), cls._clamp01(g / 255.0), cls._clamp01(b / 255.0))

    @classmethod
    def from_hsv(cls, h: float, s: float, v: float) -> "Color":
        r, g, b = colorsys.hsv_to_rgb(float(h) % 1.0, cls._clamp01(s), cls._clamp01(v))
        return cls(r, g, b)

    @classmethod
    def from_hsl(cls, h: float, s: float, l: float) -> "Color":
        r, g, b = colorsys.hls_to_rgb(float(h) % 1.0, cls._clamp01(l), cls._clamp01(s))
        return cls(r, g, b)

    @classmethod
    def from_hex(cls, hex_str: str) -> "Color":
        s = hex_str.strip()
        if s.startswith("#"):
            s = s[1:]
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        if len(s) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in s):
            raise ValueError(f"invalid hex color '{hex_str}'")
        return cls.from_rgb(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    @property
    def r255(self) -> int:
        return int(round(self.r * 255))

    @property
    def g255(self) -> int:
        return int(round(self.g * 255))

    @property
    def b255(self) -> int:
        return int(round(self.b * 255))

    def to_hex(self) -> str:
        return f"#{self.r255:02X}{self.g255:02X}{self.b255:02X}"

    def to_hsv(self) -> tuple[float, float, float]:
        return colorsys.rgb_to_hsv(self.r, self.g, self.b)

    def to_hsl(self) -> tuple[float, float, float]:
        h, l, s = colorsys.rgb_to_hls(self.r, self.g, self.b)
        return (h, s, l)

    def lerp(self, other: "Color", alpha: float) -> "Color":
        a = float(alpha)
        return Color.new(
            self.r + (other.r - self.r) * a,
            self.g + (other.g - self.g) * a,
            self.b + (other.b - self.b) * a,
        )

    def ansi_fg(self) -> str:
        return f"\033[38;2;{self.r255};{self.g255};{self.b255}m"

    def ansi_bg(self) -> str:
        return f"\033[48;2;{self.r255};{self.g255};{self.b255}m"


class TaskHandle:
    """Cancellable & wakeable handle for `delay`, `task.spawn`, `task.runFile`, and main script."""

    _next_id = 1
    _id_lock = threading.Lock()

    def __init__(self, name: str = "task"):
        with TaskHandle._id_lock:
            self.id = TaskHandle._next_id
            TaskHandle._next_id += 1
        self.name = name
        self._cond = threading.Condition()
        self._cancelled = False
        self._woke = False
        self._done = False
        self.thread: threading.Thread | None = None
        self.result: "Value" = NULL
        self.error: Exception | None = None

    def cancel(self) -> None:
        with self._cond:
            self._cancelled = True
            self._cond.notify_all()

    def wake(self) -> None:
        """Interrupt an active `wait()` early without cancelling the task."""
        with self._cond:
            self._woke = True
            self._cond.notify_all()

    def mark_done(self, result: "Value | None" = None, error: Exception | None = None) -> None:
        with self._cond:
            if result is not None:
                self.result = result
            self.error = error
            self._done = True
            self._cond.notify_all()

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled

    @property
    def is_done(self) -> bool:
        return self._done

    @property
    def is_running(self) -> bool:
        return not self._done and not self._cancelled

    def check_cancelled(self) -> None:
        if self._cancelled:
            raise TaskCancelledSignal()

    def sleep(self, seconds: float, custom_sleep_fn=None) -> bool:
        if self._cancelled:
            raise TaskCancelledSignal()
        if custom_sleep_fn is not None:
            custom_sleep_fn(seconds)
            if self._cancelled:
                raise TaskCancelledSignal()
            with self._cond:
                if self._woke:
                    self._woke = False
                    return False
            return True

        deadline = time.monotonic() + seconds
        with self._cond:
            while True:
                if self._cancelled:
                    raise TaskCancelledSignal()
                if self._woke:
                    self._woke = False
                    return False
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return True
                self._cond.wait(timeout=remaining)

    def join(self, timeout: float | None = None) -> "Value":
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=timeout)
        return self.result


@dataclass(frozen=True)
class BuiltinFunc:
    name: str
    fn: Callable


@dataclass
class OlitinFunc:
    name: str
    params: list
    body: list
    closure: Any  # Scope
    return_type: str | None = None
    is_void: bool = False
    no_nullable: bool = False
    visibility: str = "global"
    is_override: bool = False
    is_final: bool = False
    is_abstract: bool = False
    is_static: bool = False
    is_protected: bool = False
    is_cached: bool = False
    deprecated_msg: str | None = None
    cache: dict | None = None


@dataclass
class OlitinClass:
    name: str
    parent: "OlitinClass | None"
    fields: list  # instance field Declare nodes
    methods: dict[str, OlitinFunc]
    closure: Any  # Scope
    is_final: bool = False
    is_abstract: bool = False
    deprecated_msg: str | None = None
    static_fields: dict[str, Any] = field(default_factory=dict)  # str -> Binding
    static_methods: dict[str, OlitinFunc] = field(default_factory=dict)
    abstract_methods: set[str] = field(default_factory=set)

    def lookup_method(self, name: str) -> tuple[OlitinFunc, "OlitinClass"] | None:
        cur: OlitinClass | None = self
        while cur is not None:
            if name in cur.methods:
                return cur.methods[name], cur
            cur = cur.parent
        return None

    def lookup_static_field(self, name: str) -> tuple[Any, "OlitinClass"] | None:
        cur: OlitinClass | None = self
        while cur is not None:
            if name in cur.static_fields:
                return cur.static_fields[name], cur
            cur = cur.parent
        return None

    def lookup_static_method(self, name: str) -> tuple[OlitinFunc, "OlitinClass"] | None:
        cur: OlitinClass | None = self
        while cur is not None:
            if name in cur.static_methods:
                return cur.static_methods[name], cur
            cur = cur.parent
        return None

    def is_subclass_of(self, other: "OlitinClass") -> bool:
        cur: OlitinClass | None = self
        while cur is not None:
            if cur is other:
                return True
            cur = cur.parent
        return False


@dataclass
class OlitinInstance:
    cls: OlitinClass
    fields: dict[str, Any] = field(default_factory=dict)  # str -> Binding


@dataclass
class OlitinStruct:
    name: str
    fields: list  # instance field Declare nodes
    methods: dict[str, OlitinFunc]
    closure: Any  # Scope
    deprecated_msg: str | None = None
    static_fields: dict[str, Any] = field(default_factory=dict)
    static_methods: dict[str, OlitinFunc] = field(default_factory=dict)

    def lookup_method(self, name: str) -> tuple[OlitinFunc, "OlitinStruct"] | None:
        if name in self.methods:
            return self.methods[name], self
        return None

    def lookup_static_field(self, name: str) -> tuple[Any, "OlitinStruct"] | None:
        if name in self.static_fields:
            return self.static_fields[name], self
        return None

    def lookup_static_method(self, name: str) -> tuple[OlitinFunc, "OlitinStruct"] | None:
        if name in self.static_methods:
            return self.static_methods[name], self
        return None


@dataclass
class OlitinStructInstance:
    struct: OlitinStruct
    fields: dict[str, Any] = field(default_factory=dict)  # str -> Binding

    def clone(self) -> "OlitinStructInstance":
        cloned_fields = {}
        for k, b in self.fields.items():
            # Avoid circular import by constructing same Binding class dynamically
            cloned_fields[k] = type(b)(
                value=clone_if_struct(b.value),
                const=b.const,
                locked_type=b.locked_type,
                visibility=b.visibility,
                no_nullable=b.no_nullable,
                is_protected=b.is_protected,
                owner_class=b.owner_class,
            )
        return OlitinStructInstance(struct=self.struct, fields=cloned_fields)


@dataclass
class OlitinEnum:
    name: str
    members: dict[str, "EnumMember"] = field(default_factory=dict)
    order: list["EnumMember"] = field(default_factory=list)
    deprecated_msg: str | None = None


@dataclass(frozen=True)
class EnumMember:
    enum: OlitinEnum
    name: str
    value: "Value"


@dataclass(frozen=True)
class BoundMethod:
    instance: Any  # OlitinInstance or OlitinStructInstance
    func: OlitinFunc
    owner_class: Any  # OlitinClass or OlitinStruct


@dataclass(frozen=True)
class StaticMethod:
    func: OlitinFunc
    owner_class: Any  # OlitinClass or OlitinStruct


@dataclass(frozen=True)
class SuperRef:
    instance: OlitinInstance
    parent_class: OlitinClass


@dataclass(frozen=True)
class NativeType:
    """Built-in runtime type descriptor for custom type locking & isinstance() (e.g. Glide, Task)."""
    name: str
    value_kind: str


@dataclass
class PyObjectValue:
    obj: Any


@dataclass
class FileHandle:
    path: str
    mode: str
    fp: Any

    def close(self) -> None:
        if not self.fp.closed:
            self.fp.close()


@dataclass
class IteratorValue:
    name: str
    next_fn: Callable[[], "list[Value] | None"]


@dataclass(frozen=True)
class MultiValue:
    values: tuple["Value", ...]


class Value:
    __slots__ = ("kind", "data")

    def __init__(self, kind: str, data: object):
        self.kind = kind
        self.data = data

    def __repr__(self) -> str:
        return f"Value(kind={self.kind!r}, data={self.data!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Value):
            return NotImplemented
        return self.kind == other.kind and self.data == other.data


NULL = Value("null", None)
VOID = Value("void", None)
TRUE = Value("bool", True)
FALSE = Value("bool", False)

_SMALL_INT_MIN = -128
_SMALL_INT_MAX = 4096
_SMALL_INTS = tuple(Value("int", i) for i in range(_SMALL_INT_MIN, _SMALL_INT_MAX + 1))


def make_int(n: int) -> Value:
    if _SMALL_INT_MIN <= n <= _SMALL_INT_MAX:
        return _SMALL_INTS[n - _SMALL_INT_MIN]
    return Value("int", n)


def clone_if_struct(val: Value) -> Value:
    """Copy-by-value semantics for `struct` instances."""
    if val.kind == "struct_instance":
        return Value("struct_instance", val.data.clone())
    return val


def first_value(val: Value) -> Value:
    if val.kind == "multi":
        vals = val.data.values
        return vals[0] if vals else NULL
    return val


def unpack_values(val: Value) -> list[Value]:
    if val.kind == "multi":
        return list(val.data.values)
    if val.kind == "void":
        return []
    return [val]


def pack_multi(vals: list[Value]) -> Value:
    if len(vals) == 0:
        return VOID
    if len(vals) == 1:
        return vals[0]
    return Value("multi", MultiValue(tuple(vals)))


def is_truthy(value: Value) -> bool:
    value = first_value(value)
    if value.kind in ("null", "void"):
        return False
    if value.kind == "bool":
        return bool(value.data)
    if value.kind == "pyobject":
        return bool(value.data.obj)
    return True


def same_key(left: Value, right: Value) -> bool:
    if left.kind != right.kind:
        return False
    if left.kind in (
        "table", "scope", "builtin", "function", "method", "static_method",
        "class", "instance", "struct", "enum", "enum_member",
        "file", "iterator", "task", "super", "glide", "native_type", "mesh", "object3d", "camera3d", "scene3d", "texture", "skybox", "sound", "weld", "link", "bone", "mouse", "gui", "ui_element", "ui_modifier", "emitter2d", "emitter3d", "touch", "coroutine", "flow", "signal", "signal_connection",
    ):
        return left.data is right.data
    if left.kind == "struct_instance":
        return values_equal(left, right)
    if left.kind == "pyobject":
        return left.data.obj == right.data.obj
    return left.data == right.data


def values_equal(left: Value, right: Value) -> bool:
    left = first_value(left)
    right = first_value(right)
    if left.kind in ("int", "float") and right.kind in ("int", "float"):
        return left.data == right.data
    if left.kind != right.kind:
        return False
    if left.kind == "color":
        return (left.data.r255, left.data.g255, left.data.b255) == (right.data.r255, right.data.g255, right.data.b255)
    if left.kind == "vec3":
        return abs(left.data.x - right.data.x) < 1e-6 and abs(left.data.y - right.data.y) < 1e-6 and abs(left.data.z - right.data.z) < 1e-6
    if left.kind == "vec2":
        return abs(left.data.x - right.data.x) < 1e-6 and abs(left.data.y - right.data.y) < 1e-6
    if left.kind == "struct_instance":
        a: OlitinStructInstance = left.data
        b: OlitinStructInstance = right.data
        if a.struct is not b.struct or a.fields.keys() != b.fields.keys():
            return False
        return all(values_equal(a.fields[k].value, b.fields[k].value) for k in a.fields)
    if left.kind == "pyobject":
        return bool(left.data.obj == right.data.obj)
    if left.kind in (
        "table", "scope", "builtin", "function", "method", "static_method",
        "class", "instance", "struct", "enum", "enum_member",
        "file", "iterator", "task", "super", "glide", "native_type", "mesh", "object3d", "camera3d", "scene3d", "texture", "skybox", "sound", "weld", "link", "bone", "mouse", "gui", "ui_element", "ui_modifier", "emitter2d", "emitter3d", "touch", "coroutine", "flow", "signal", "signal_connection",
    ):
        return left.data is right.data
    return left.data == right.data


def put_field(table: Table, key: Value, value: Value) -> None:
    table.set(key, value)


_IR_STEP_RE = re.compile(r"^ir([1-9][0-9]*)$")


def convert_number_raw(num: int | float, mode: str) -> Value:
    if mode in ("i", "int", "integer"):
        return make_int(int(num))
    if mode in ("f", "float"):
        return Value("float", float(num))
    if mode == "ir":
        dec = Decimal(str(num))
        rounded = int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return make_int(rounded)
    m = _IR_STEP_RE.match(mode)
    if m:
        step = Decimal(m.group(1))
        dec = Decimal(str(num))
        rounded = int((dec / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step)
        return make_int(rounded)
    if mode == "fr":
        if num >= 0:
            return Value("float", float(math.floor(num) + 0.5))
        return Value("float", float(-math.floor(abs(num)) - 0.5))
    if mode == "fri":
        dec = Decimal(str(num))
        rounded = (dec * Decimal("2")).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / Decimal("2")
        return Value("float", float(rounded))
    raise ValueError(f"unknown conversion '{mode}'")


def is_valid_number_suffix(suffix: str) -> bool:
    if suffix in ("i", "f", "ir", "fr", "fri"):
        return True
    return bool(_IR_STEP_RE.match(suffix))


def to_int_value(val: Value) -> Value:
    val = first_value(val)
    if val.kind == "int":
        return val
    if val.kind == "float":
        return make_int(int(val.data))
    if val.kind == "bool":
        return make_int(1 if val.data else 0)
    if val.kind == "string":
        s = val.data.strip()
        try:
            return make_int(int(s))
        except ValueError:
            try:
                return make_int(int(float(s)))
            except ValueError:
                raise ValueError(f"cannot convert string {val.data!r} to int")
    raise ValueError(f"cannot convert {val.kind} to int")


def to_float_value(val: Value) -> Value:
    val = first_value(val)
    if val.kind == "float":
        return val
    if val.kind == "int":
        return Value("float", float(val.data))
    if val.kind == "bool":
        return Value("float", 1.0 if val.data else 0.0)
    if val.kind == "string":
        try:
            return Value("float", float(val.data.strip()))
        except ValueError:
            raise ValueError(f"cannot convert string {val.data!r} to float")
    raise ValueError(f"cannot convert {val.kind} to float")


def to_bool_value(val: Value) -> Value:
    val = first_value(val)
    if val.kind == "bool":
        return val
    if val.kind == "string":
        if val.data == "true":
            return TRUE
        if val.data == "false":
            return FALSE
        raise ValueError(f"cannot convert string {val.data!r} to bool (expected 'true' or 'false')")
    if val.kind in ("int", "float"):
        return TRUE if val.data > 0 else FALSE
    raise ValueError(f"cannot convert {val.kind} to bool")


def quote_string(text: str) -> str:
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _ident_key(text: str) -> bool:
    if not text:
        return False
    first, rest = text[0], text[1:]
    if not (first.isalpha() or first == "_"):
        return False
    return all(ch.isalnum() or ch == "_" for ch in rest)


def display(value: Value, seen: set[int] | None = None) -> str:
    if value.kind == "multi":
        return ", ".join(display(v, seen) for v in value.data.values)
    if value.kind in ("null", "void"):
        return "null"
    if value.kind == "bool":
        return "true" if value.data else "false"
    if value.kind == "int":
        return str(value.data)
    if value.kind == "float":
        return repr(value.data)
    if value.kind == "string":
        return quote_string(value.data)
    if value.kind == "color":
        c: Color = value.data
        return f"Color3({c.r255}, {c.g255}, {c.b255}, {c.to_hex()})"
    if value.kind == "table":
        return display_table(value.data, seen)
    if value.kind == "builtin":
        return f"<builtin {value.data.name}>"
    if value.kind == "function":
        return f"<function {value.data.name}>"
    if value.kind == "method":
        return f"<method {value.data.owner_class.name}.{value.data.func.name}>"
    if value.kind == "static_method":
        return f"<static method {value.data.owner_class.name}.{value.data.func.name}>"
    if value.kind == "class":
        return f"<class {value.data.name}>"
    if value.kind == "instance":
        return f"<{value.data.cls.name} instance>"
    if value.kind == "struct":
        return f"<struct {value.data.name}>"
    if value.kind == "struct_instance":
        si: OlitinStructInstance = value.data
        parts = [f"{k} = {display(b.value, seen)}" for k, b in si.fields.items() if b.visibility != "local"]
        return f"{si.struct.name}({', '.join(parts)})"
    if value.kind == "enum":
        return f"<enum {value.data.name}>"
    if value.kind == "enum_member":
        em: EnumMember = value.data
        return f"{em.enum.name}.{em.name}"
    if value.kind == "coroutine":
        return f"<coroutine {value.data.status}>"
    if value.kind == "flow":
        return f"<flow {value.data.status}>"
    if value.kind == "signal":
        return f"<signal '{value.data.name}' ({len(value.data.connections)} listeners)>"
    if value.kind == "signal_connection":
        return f"<connection {'connected' if value.data.connected else 'disconnected'}>"
    if value.kind == "touch":
        return f"<touch ({len(value.data.fingers)} fingers)>"
    if value.kind == "task":
        t: TaskHandle = value.data
        state = "cancelled" if t.is_cancelled else ("done" if t.is_done else "running")
        return f"<task #{t.id} {t.name} ({state})>"
    if value.kind == "glide":
        g = value.data
        return f"<Glide ({g.state}, {int(round(g.progress * 100))}%)>"
    if value.kind == "vec3":
        v = value.data
        return f"Vec3({v.x:g}, {v.y:g}, {v.z:g})"
    if value.kind == "vec2":
        v = value.data
        return f"Vec2({v.x:g}, {v.y:g})"
    if value.kind == "mesh":
        m = value.data
        return f"<Mesh {m.name} ({len(m.vertices)}v, {len(m.faces)}f)>"
    if value.kind == "object3d":
        o = value.data
        return f"<Object3D {o.name} ({o.material})>"
    if value.kind == "camera3d": return "<Camera3D>"
    if value.kind == "scene3d":
        s = value.data
        return f"<Scene '{s.title}' ({s.width}x{s.height}, {s.active_backend})>"
    if value.kind == "texture": return f"<Texture {value.data.width}x{value.data.height}>"
    if value.kind == "skybox": return "<Skybox>"
    if value.kind == "sound": return f"<Sound {value.data.path!r}>"
    if value.kind == "weld": return f"<Weld {value.data.part0.name} -> {value.data.part1.name}>"
    if value.kind == "link": return f"<Link {value.data.part_a.name} <-> {value.data.part_b.name}>"
    if value.kind == "bone": return f"<Bone {value.data.name}>"
    if value.kind == "mouse": return f"<Mouse ({value.data.behavior})>"
    if value.kind == "gui": return f"<GUI ({len(value.data.roots)} roots)>"
    if value.kind == "ui_element": return f"<{value.data.kind} {value.data.name!r}>"
    if value.kind == "ui_modifier": return f"<{type(value.data).__name__}>"
    if value.kind == "emitter2d": return f"<ParticleEmitter2D ({value.data.particle_count} active)>"
    if value.kind == "emitter3d": return f"<ParticleEmitter3D ({value.data.particle_count} active)>"
    if value.kind == "native_type":
        return f"<type {value.data.name}>"
    if value.kind == "pyobject":
        return str(value.data.obj)
    if value.kind == "file":
        return f"<file {value.data.path!r}>"
    if value.kind == "iterator":
        return f"<iterator {value.data.name}>"
    if value.kind == "scope":
        return "<scope>"
    if value.kind == "super":
        return f"<super {value.data.parent_class.name}>"
    return str(value.data)


def display_table(table: Table, seen: set[int] | None = None) -> str:
    seen = set() if seen is None else set(seen)
    marker = id(table)
    if marker in seen:
        return "{...}"
    seen.add(marker)
    seq_items = table.items
    parts: list[str] = [display(item, seen) for item in seq_items]
    for key, val in table.fields:
        shown = display(val, seen)
        if key.kind == "string" and _ident_key(key.data):
            parts.append(f"{key.data} = {shown}")
        else:
            parts.append(f"[{display(key, seen)}] = {shown}")
    if not parts:
        return "{}"
    return "{ " + ", ".join(parts) + " }"


def interpolate(value: Value) -> str:
    if value.kind == "multi":
        return " ".join(interpolate(v) for v in value.data.values if v.kind != "void")
    if value.kind == "string":
        return value.data
    if value.kind == "void":
        return ""
    return display(value)


def format_binding(
    name: str,
    value: Value,
    const: bool,
    locked_type: str | None,
    visibility: str = "global",
) -> str:
    shown = display(value)
    prefix = "local " if visibility == "local" else ""
    if const and locked_type:
        return f"{prefix}const {locked_type} {name} = {shown}"
    if locked_type:
        return f"{prefix}{locked_type} {name} = {shown}"
    if const:
        return f"{prefix}const {name} = {shown} ({value.kind})"
    return f"{prefix}{name} = {shown} ({value.kind})"
