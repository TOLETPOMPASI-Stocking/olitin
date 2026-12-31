"""Olitin built-in `glide` library: smooth value & property tweening with In/Out/InOut/OutIn easing."""

import math
import threading
import time

from olitin.errors import OlitinError
from olitin.values import (
    BuiltinFunc,
    Color,
    FALSE,
    NULL,
    NativeType,
    OlitinInstance,
    OlitinStructInstance,
    TRUE,
    Table,
    TableFrozenError,
    TaskCancelledSignal,
    TaskHandle,
    VOID,
    Value,
    first_value,
    is_truthy,
    make_int,
)

GLIDE_TYPE = NativeType(name="Glide", value_kind="glide")


def _ease_in_linear(t: float) -> float:
    return t


def _ease_in_quad(t: float) -> float:
    return t * t


def _ease_in_cubic(t: float) -> float:
    return t * t * t


def _ease_in_quart(t: float) -> float:
    return t * t * t * t


def _ease_in_quint(t: float) -> float:
    return t * t * t * t * t


def _ease_in_sine(t: float) -> float:
    return 1.0 - math.cos((t * math.pi) / 2.0)


def _ease_in_expo(t: float) -> float:
    return 0.0 if t <= 0.0 else math.pow(2.0, 10.0 * t - 10.0)


def _ease_in_circ(t: float) -> float:
    return 1.0 - math.sqrt(max(0.0, 1.0 - t * t))


def _ease_in_back(t: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1.0
    return c3 * t * t * t - c1 * t * t


def _ease_in_elastic(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    c4 = (2.0 * math.pi) / 3.0
    return -math.pow(2.0, 10.0 * t - 10.0) * math.sin((t * 10.0 - 10.75) * c4)


def _ease_out_bounce(t: float) -> float:
    n1 = 7.5625
    d1 = 2.75
    if t < 1.0 / d1:
        return n1 * t * t
    if t < 2.0 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def _ease_in_bounce(t: float) -> float:
    return 1.0 - _ease_out_bounce(1.0 - t)


_STYLE_FUNCS = {
    "Linear": _ease_in_linear,
    "Quad": _ease_in_quad,
    "Cubic": _ease_in_cubic,
    "Quart": _ease_in_quart,
    "Quint": _ease_in_quint,
    "Sine": _ease_in_sine,
    "Expo": _ease_in_expo,
    "Circ": _ease_in_circ,
    "Back": _ease_in_back,
    "Elastic": _ease_in_elastic,
    "Bounce": _ease_in_bounce,
}

_STYLE_NAMES = tuple(_STYLE_FUNCS.keys())
_DIRECTION_NAMES = ("In", "Out", "InOut", "OutIn")


def eval_ease(t: float, style: str = "Linear", direction: str = "Out") -> float:
    t = max(0.0, min(1.0, float(t)))
    fn_in = _STYLE_FUNCS.get(style)
    if fn_in is None:
        raise ValueError(f"unknown glide style '{style}'")
    if style == "Linear":
        return t
    if direction == "In":
        return fn_in(t)
    if direction == "Out":
        return 1.0 - fn_in(1.0 - t)
    if direction == "InOut":
        if t < 0.5:
            return 0.5 * fn_in(2.0 * t)
        return 0.5 + 0.5 * (1.0 - fn_in(2.0 - 2.0 * t))
    if direction == "OutIn":
        if t < 0.5:
            return 0.5 * (1.0 - fn_in(1.0 - 2.0 * t))
        return 0.5 + 0.5 * fn_in(2.0 * t - 1.0)
    raise ValueError(f"unknown glide direction '{direction}'")


def _safe_char(code: int) -> str:
    if code < 32:
        code = 32
    elif 127 <= code <= 159:
        code = 160
    elif 0xD800 <= code <= 0xDFFF:
        code = 32
    elif code > 0x10FFFF:
        code = 0x10FFFF
    return chr(code)


def lerp_string(a: str, b: str, alpha: float, mode: str = "morph") -> str:
    if alpha <= 0.0:
        return a
    if alpha >= 1.0:
        return b

    if mode == "typewriter":
        prefix_len = 0
        limit = min(len(a), len(b))
        while prefix_len < limit and a[prefix_len] == b[prefix_len]:
            prefix_len += 1
        del_count = len(a) - prefix_len
        add_count = len(b) - prefix_len
        total_steps = del_count + add_count
        if total_steps == 0:
            return b
        step = int(round(alpha * total_steps))
        if step <= del_count:
            return a[: len(a) - step]
        return b[: prefix_len + (step - del_count)]

    max_len = max(len(a), len(b))
    chars: list[str] = []
    for i in range(max_len):
        ca = ord(a[i]) if i < len(a) else 32
        cb = ord(b[i]) if i < len(b) else 32
        code = int(round(ca + (cb - ca) * alpha))
        chars.append(_safe_char(code))
    return "".join(chars)


def lerp_value(start: Value, end: Value, alpha: float, string_mode: str = "morph") -> Value | None:
    """Interpolate between two Olitin values. Returns None for unsupported/ignored kinds like bool."""
    sk, ek = start.kind, end.kind
    if sk == "bool" or ek == "bool":
        return None
    if sk in ("int", "float") and ek in ("int", "float"):
        val = float(start.data) + (float(end.data) - float(start.data)) * alpha
        if sk == "int" and ek == "int":
            return make_int(int(round(val)))
        return Value("float", val)
    if sk == "color" and ek == "color":
        return Value("color", start.data.lerp(end.data, alpha))
    if sk == "vec3" and ek == "vec3":
        return Value("vec3", start.data.lerp(end.data, alpha))
    if sk == "vec2" and ek == "vec2":
        return Value("vec2", start.data.lerp(end.data, alpha))
    if sk == "string" and ek == "string":
        return Value("string", lerp_string(start.data, end.data, alpha, mode=string_mode))
    return None


class GlideAnim:
    """Controllable smooth animation object returned by `glide.create()` and `glide.value()`."""

    def __init__(
        self,
        interp,
        *,
        node,
        target: Value | None,
        goals: list[tuple[str, Value]] | None,
        value_pair: tuple[Value, Value] | None,
        duration: float,
        style: str,
        direction: str,
        delay: float,
        repeat: int,
        yoyo: bool,
        fps: float,
        string_mode: str,
        on_play: Value | None,
        on_cancel: Value | None,
        on_pause: Value | None,
        on_resume: Value | None,
        on_update: Value | None,
        on_complete: Value | None,
    ):
        self.interp = interp
        self.node = node
        self.target = target
        self.goals = goals
        self.value_pair = value_pair
        self.duration = max(0.0, float(duration))
        self.style = style
        self.direction = direction
        self.delay = max(0.0, float(delay))
        self.repeat = int(repeat)
        self.yoyo = bool(yoyo)
        self.fps = max(1.0, min(240.0, float(fps)))
        self.string_mode = string_mode

        self.on_play = on_play
        self.on_cancel = on_cancel
        self.on_pause = on_pause
        self.on_resume = on_resume
        self.on_update = on_update
        self.on_complete = on_complete

        self._cond = threading.Condition()
        self.state = "Idle"
        self.progress = 0.0
        self._run_gen = 0
        self._task_handle: TaskHandle | None = None
        self._thread: threading.Thread | None = None
        self._starts: list[tuple[str, Value, Value]] = []

    def _fire_callback(self, cb: Value | None, args: list[Value]) -> None:
        if cb is None or cb.kind in ("null", "void"):
            return
        # Always use a fresh, uncancelled TaskHandle so lifecycle callbacks (especially onCancel) run cleanly!
        cb_handle = TaskHandle(name="glide-cb")
        sub = self.interp._make_child_interp(
            filename=self.interp.filename,
            root_scope=self.interp.root_scope,
            task_handle=cb_handle,
        )
        with self.interp._runtime["lock"]:
            sub.call_value(cb, args, self.node)

    def _snapshot_starts(self) -> list[tuple[str, Value, Value]]:
        if self.target is None or self.goals is None:
            return []
        snaps: list[tuple[str, Value, Value]] = []
        with self.interp._runtime["lock"]:
            for prop, goal_val in self.goals:
                if goal_val.kind == "bool":
                    continue
                if self.target.kind == "table":
                    start_val = self.target.data.get(Value("string", prop))
                elif self.target.kind == "instance":
                    b = self.target.data.fields.get(prop)
                    if b is None:
                        continue
                    start_val = b.value
                elif self.target.kind in ("object3d", "camera3d", "bone", "ui_element", "ui_modifier", "emitter2d", "emitter3d"):
                    from olitin.libs.space3d import resolve_space3d_member
                    rv = resolve_space3d_member(self.interp.stdlib, self.target, prop, self.node)
                    if rv is None:
                        continue
                    start_val = rv
                else:
                    continue
                if start_val.kind == "bool":
                    continue
                if lerp_value(start_val, goal_val, 0.5, self.string_mode) is not None:
                    snaps.append((prop, start_val, goal_val))
        return snaps

    def _apply_alpha(self, alpha: float, raw_progress: float) -> None:
        if self.value_pair is not None:
            start_v, end_v = self.value_pair
            cur_v = lerp_value(start_v, end_v, alpha, self.string_mode)
            if cur_v is not None:
                self._fire_callback(self.on_update, [cur_v, Value("float", raw_progress)])
            return

        with self.interp._runtime["lock"]:
            for prop, start_v, end_v in self._starts:
                cur_v = lerp_value(start_v, end_v, alpha, self.string_mode)
                if cur_v is None:
                    continue
                if self.target.kind == "table":
                    try:
                        self.target.data.set(Value("string", prop), cur_v)
                    except TableFrozenError as err:
                        raise OlitinError(str(err), self.node.line, self.node.column, self.interp.filename)
                elif self.target.kind == "instance":
                    b = self.target.data.fields.get(prop)
                    if b is not None and not b.const:
                        if b.locked_type == "int" and cur_v.kind == "float":
                            cur_v = make_int(int(round(cur_v.data)))
                        elif b.locked_type == "float" and cur_v.kind == "int":
                            cur_v = Value("float", float(cur_v.data))
                        b.value = cur_v
                elif self.target.kind in ("object3d", "camera3d", "bone", "ui_element", "ui_modifier", "emitter2d", "emitter3d"):
                    from olitin.libs.space3d import assign_space3d_member
                    assign_space3d_member(self.interp, self.target, prop, "=", cur_v, self.node, self.node)

        self._fire_callback(self.on_update, [Value("float", raw_progress)])

    def _sleep_step(self, secs: float, gen: int, handle: TaskHandle) -> bool:
        if secs <= 0:
            return True
        if self.interp.sleep_fn is not None:
            self.interp.sleep_fn(secs)
            with self._cond:
                return self._run_gen == gen and self.state == "Playing" and not handle._cancelled

        deadline = time.monotonic() + secs
        with self._cond:
            while True:
                if self._run_gen != gen or self.state == "Cancelled" or handle._cancelled:
                    return False
                if self.state == "Paused":
                    pause_start = time.monotonic()
                    while self.state == "Paused" and self._run_gen == gen and not handle._cancelled:
                        self._cond.wait(timeout=0.05)
                    deadline += time.monotonic() - pause_start
                    continue
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return True
                self._cond.wait(timeout=min(rem, 0.02))

    def play(self) -> None:
        fire_play = False
        fire_resume = False
        gen = 0
        handle: TaskHandle | None = None

        with self._cond:
            if self.state == "Playing":
                return
            if self.state == "Paused":
                self.state = "Playing"
                self._cond.notify_all()
                fire_resume = True
            else:
                self._run_gen += 1
                gen = self._run_gen
                self.state = "Playing"
                self.progress = 0.0
                handle = TaskHandle(name="glide")
                self._task_handle = handle
                fire_play = True
                self._cond.notify_all()

        if fire_resume:
            self._fire_callback(self.on_resume, [])
            return

        if not fire_play or handle is None:
            return

        self._starts = self._snapshot_starts()
        self._fire_callback(self.on_play, [])

        def worker():
            try:
                if self.delay > 0:
                    if not self._sleep_step(self.delay, gen, handle):
                        handle.mark_done(NULL)
                        return

                total_cycles = -1 if self.repeat < 0 else (self.repeat + 1)
                cycle = 0
                frame_dt = 1.0 / self.fps

                while total_cycles < 0 or cycle < total_cycles:
                    passes = (False, True) if self.yoyo else (False,)
                    for reverse in passes:
                        if self.duration <= 0:
                            raw_t = 0.0 if reverse else 1.0
                            eased = eval_ease(raw_t, self.style, self.direction)
                            with self._cond:
                                if self._run_gen != gen or self.state != "Playing" or handle._cancelled:
                                    handle.mark_done(NULL)
                                    return
                                self.progress = raw_t
                            self._apply_alpha(eased, raw_t)
                            continue

                        elapsed = 0.0
                        last_ts = time.monotonic()

                        while True:
                            with self._cond:
                                while self.state == "Paused" and self._run_gen == gen and not handle._cancelled:
                                    self._cond.wait(timeout=0.05)
                                    last_ts = time.monotonic()
                                if self._run_gen != gen or self.state == "Cancelled" or handle._cancelled:
                                    handle.mark_done(NULL)
                                    return

                            now = time.monotonic()
                            if self.interp.sleep_fn is not None:
                                elapsed += frame_dt
                            else:
                                elapsed += max(0.0, now - last_ts)
                                last_ts = now

                            t = min(1.0, elapsed / self.duration)
                            raw_t = (1.0 - t) if reverse else t
                            eased = eval_ease(raw_t, self.style, self.direction)

                            with self._cond:
                                if self._run_gen != gen or self.state != "Playing" or handle._cancelled:
                                    handle.mark_done(NULL)
                                    return
                                self.progress = raw_t

                            self._apply_alpha(eased, raw_t)

                            if t >= 1.0:
                                break
                            if not self._sleep_step(frame_dt, gen, handle):
                                handle.mark_done(NULL)
                                return

                    cycle += 1

                with self._cond:
                    if self._run_gen == gen and self.state == "Playing" and not handle._cancelled:
                        self.state = "Completed"
                        self.progress = 0.0 if self.yoyo else 1.0
                        self._cond.notify_all()
                        completed_ok = True
                    else:
                        completed_ok = False

                if completed_ok:
                    self._fire_callback(self.on_complete, [])
                handle.mark_done(NULL)
            except TaskCancelledSignal:
                with self._cond:
                    if self._run_gen == gen:
                        self.state = "Cancelled"
                        self._cond.notify_all()
                handle.mark_done(NULL)
            except Exception as err:
                with self._cond:
                    if self._run_gen == gen:
                        self.state = "Cancelled"
                        self._cond.notify_all()
                handle.mark_done(NULL, error=err)
                with self.interp._runtime["lock"]:
                    self.interp._runtime["thread_errors"].append(err)

        th = threading.Thread(target=worker, daemon=False)
        handle.thread = th
        self._thread = th
        with self.interp._runtime["lock"]:
            self.interp._runtime["tasks"].append(handle)
        th.start()

    def pause(self) -> None:
        fire = False
        with self._cond:
            if self.state == "Playing":
                self.state = "Paused"
                self._cond.notify_all()
                fire = True
        if fire:
            self._fire_callback(self.on_pause, [])

    def resume(self) -> None:
        fire = False
        with self._cond:
            if self.state == "Paused":
                self.state = "Playing"
                self._cond.notify_all()
                fire = True
        if fire:
            self._fire_callback(self.on_resume, [])

    def cancel(self) -> None:
        fire = False
        with self._cond:
            if self.state in ("Playing", "Paused"):
                self.state = "Cancelled"
                if self._task_handle is not None:
                    self._task_handle.cancel()
                self._cond.notify_all()
                fire = True
        if fire:
            self._fire_callback(self.on_cancel, [])

    def wait(self) -> None:
        caller_task = self.interp.current_task
        with self._cond:
            while self.state in ("Playing", "Paused"):
                if caller_task._cancelled:
                    raise TaskCancelledSignal()
                self._cond.wait(timeout=0.02)
        th = self._thread
        if th is not None and th.is_alive() and th is not threading.current_thread():
            th.join(timeout=1.0)


def _extract_info(info_val: Value, interp, node) -> dict:
    cfg = {
        "duration": 1.0,
        "style": "Linear",
        "direction": "Out",
        "delay": 0.0,
        "repeat": 0,
        "yoyo": False,
        "fps": 60.0,
        "stringMode": "morph",
        "onPlay": None,
        "onCancel": None,
        "onPause": None,
        "onResume": None,
        "onUpdate": None,
        "onComplete": None,
        "autoPlay": None,
    }
    info_val = first_value(info_val)
    if info_val.kind in ("int", "float"):
        cfg["duration"] = float(info_val.data)
        return cfg
    if info_val.kind != "table":
        raise OlitinError("glide info must be a duration number or options table", node.line, node.column, interp.filename)

    tbl: Table = info_val.data

    def get_key(k: str) -> Value:
        return tbl.get(Value("string", k))

    for num_key in ("duration", "delay", "fps"):
        v = get_key(num_key)
        if v.kind != "null":
            if v.kind not in ("int", "float"):
                raise OlitinError(f"glide '{num_key}' must be a number", node.line, node.column, interp.filename)
            cfg[num_key] = float(v.data)

    rep_v = get_key("repeat")
    if rep_v.kind != "null":
        if rep_v.kind != "int":
            raise OlitinError("glide 'repeat' must be an int", node.line, node.column, interp.filename)
        cfg["repeat"] = int(rep_v.data)

    yoyo_v = get_key("yoyo")
    if yoyo_v.kind != "null":
        cfg["yoyo"] = is_truthy(yoyo_v)

    auto_v = get_key("autoPlay")
    if auto_v.kind != "null":
        cfg["autoPlay"] = is_truthy(auto_v)

    style_v = get_key("style")
    if style_v.kind != "null":
        if style_v.kind != "string" or style_v.data not in _STYLE_FUNCS:
            raise OlitinError(f"unknown glide style {style_v.data!r}", node.line, node.column, interp.filename)
        cfg["style"] = style_v.data

    dir_v = get_key("direction")
    if dir_v.kind != "null":
        if dir_v.kind != "string" or dir_v.data not in _DIRECTION_NAMES:
            raise OlitinError(f"unknown glide direction {dir_v.data!r}", node.line, node.column, interp.filename)
        cfg["direction"] = dir_v.data

    sm_v = get_key("stringMode")
    if sm_v.kind != "null":
        if sm_v.kind != "string" or sm_v.data not in ("morph", "typewriter"):
            raise OlitinError("glide 'stringMode' must be 'morph' or 'typewriter'", node.line, node.column, interp.filename)
        cfg["stringMode"] = sm_v.data

    for cb_key in ("onPlay", "onCancel", "onPause", "onResume", "onUpdate", "onComplete"):
        v = get_key(cb_key)
        if v.kind != "null":
            if v.kind not in ("function", "method", "static_method", "builtin", "pyobject"):
                raise OlitinError(f"glide '{cb_key}' must be a function", node.line, node.column, interp.filename)
            cfg[cb_key] = v

    return cfg


def build_glide_module(interp) -> Value:
    """Construct the `glide` built-in library table for `import glide`."""
    tbl = Table()

    style_tbl = Table()
    for name in _STYLE_NAMES:
        style_tbl.set(Value("string", name), Value("string", name))
    style_tbl.frozen = True
    tbl.set(Value("string", "Style"), Value("table", style_tbl))

    dir_tbl = Table()
    for name in _DIRECTION_NAMES:
        dir_tbl.set(Value("string", name), Value("string", name))
    dir_tbl.frozen = True
    tbl.set(Value("string", "Direction"), Value("table", dir_tbl))

    tbl.set(Value("string", "Glide"), Value("native_type", GLIDE_TYPE))

    def _fn(name, py_fn):
        return Value("builtin", BuiltinFunc(f"glide.{name}", py_fn))

    def _create(args: list[Value], node) -> Value:
        if len(args) != 3:
            raise OlitinError("glide.create() expects (target, info, goals)", node.line, node.column, interp.filename)
        target = first_value(args[0])
        if target.kind == "struct_instance":
            raise OlitinError(
                "glide.create() cannot mutate a value-type struct in place; use a class/table or glide.value()",
                node.line,
                node.column,
                interp.filename,
            )
        if target.kind not in ("table", "instance", "object3d", "camera3d", "bone", "ui_element", "ui_modifier", "emitter2d", "emitter3d"):
            raise OlitinError(
                f"glide.create() target must be a table or class instance, got {target.kind}",
                node.line,
                node.column,
                interp.filename,
            )
        cfg = _extract_info(args[1], interp, node)
        goals_val = first_value(args[2])
        if goals_val.kind != "table":
            raise OlitinError("glide.create() goals must be a table", node.line, node.column, interp.filename)

        goals: list[tuple[str, Value]] = []
        for k, v in goals_val.data.entries:
            if k.kind != "string":
                raise OlitinError("glide.create() goal keys must be strings", node.line, node.column, interp.filename)
            goals.append((k.data, v))

        anim = GlideAnim(
            interp,
            node=node,
            target=target,
            goals=goals,
            value_pair=None,
            duration=cfg["duration"],
            style=cfg["style"],
            direction=cfg["direction"],
            delay=cfg["delay"],
            repeat=cfg["repeat"],
            yoyo=cfg["yoyo"],
            fps=cfg["fps"],
            string_mode=cfg["stringMode"],
            on_play=cfg["onPlay"],
            on_cancel=cfg["onCancel"],
            on_pause=cfg["onPause"],
            on_resume=cfg["onResume"],
            on_update=cfg["onUpdate"],
            on_complete=cfg["onComplete"],
        )
        if cfg["autoPlay"] is True:
            anim.play()
        return Value("glide", anim)

    def _value(args: list[Value], node) -> Value:
        if len(args) < 3 or len(args) > 6:
            raise OlitinError(
                "glide.value() expects (start, end, infoOrDuration, [style], [direction], [onUpdate])",
                node.line,
                node.column,
                interp.filename,
            )
        start_v = first_value(args[0])
        end_v = first_value(args[1])
        cfg = _extract_info(args[2], interp, node)

        rest = [first_value(a) for a in args[3:]]
        for item in rest:
            if item.kind in ("function", "method", "static_method", "builtin", "pyobject"):
                cfg["onUpdate"] = item
            elif item.kind == "string":
                if item.data in _STYLE_FUNCS:
                    cfg["style"] = item.data
                elif item.data in _DIRECTION_NAMES:
                    cfg["direction"] = item.data
                else:
                    raise OlitinError(f"unknown glide style/direction '{item.data}'", node.line, node.column, interp.filename)
            elif item.kind == "null":
                continue
            else:
                raise OlitinError(f"unexpected argument of type {item.kind} in glide.value()", node.line, node.column, interp.filename)

        anim = GlideAnim(
            interp,
            node=node,
            target=None,
            goals=None,
            value_pair=(start_v, end_v),
            duration=cfg["duration"],
            style=cfg["style"],
            direction=cfg["direction"],
            delay=cfg["delay"],
            repeat=cfg["repeat"],
            yoyo=cfg["yoyo"],
            fps=cfg["fps"],
            string_mode=cfg["stringMode"],
            on_play=cfg["onPlay"],
            on_cancel=cfg["onCancel"],
            on_pause=cfg["onPause"],
            on_resume=cfg["onResume"],
            on_update=cfg["onUpdate"],
            on_complete=cfg["onComplete"],
        )
        if cfg["autoPlay"] is not False:
            anim.play()
        return Value("glide", anim)

    def _eval(args: list[Value], node) -> Value:
        if len(args) < 1 or len(args) > 3:
            raise OlitinError("glide.eval() expects (alpha, [style], [direction])", node.line, node.column, interp.filename)
        t_v = first_value(args[0])
        if t_v.kind not in ("int", "float"):
            raise OlitinError("glide.eval() alpha must be a number", node.line, node.column, interp.filename)
        style = first_value(args[1]).data if len(args) >= 2 else "Linear"
        direction = first_value(args[2]).data if len(args) >= 3 else "Out"
        try:
            res = eval_ease(float(t_v.data), style, direction)
        except ValueError as err:
            raise OlitinError(str(err), node.line, node.column, interp.filename)
        return Value("float", res)

    def _lerp(args: list[Value], node) -> Value:
        if len(args) < 3 or len(args) > 4:
            raise OlitinError("glide.lerp() expects (a, b, alpha, [stringMode])", node.line, node.column, interp.filename)
        a = first_value(args[0])
        b = first_value(args[1])
        alpha_v = first_value(args[2])
        if alpha_v.kind not in ("int", "float"):
            raise OlitinError("glide.lerp() alpha must be a number", node.line, node.column, interp.filename)
        mode = first_value(args[3]).data if len(args) == 4 else "morph"
        res = lerp_value(a, b, float(alpha_v.data), string_mode=mode)
        if res is None:
            return a
        return res

    tbl.set(Value("string", "create"), _fn("create", _create))
    tbl.set(Value("string", "value"), _fn("value", _value))
    tbl.set(Value("string", "eval"), _fn("eval", _eval))
    tbl.set(Value("string", "lerp"), _fn("lerp", _lerp))

    return Value("table", tbl)
