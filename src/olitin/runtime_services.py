"""Runtime services for Olitin v0.5.7: signal, tagger (ObjectTag), decay (Debris), coroutine, and flow."""

from __future__ import annotations

import threading
import time

from olitin.ast import Node
from olitin.errors import OlitinError
from olitin.values import FALSE, NULL, TRUE, VOID, Table, Value, first_value, make_int, pack_multi


_CORO_TLS = threading.local()


def _current_coro() -> "OlitinCoroutine | None":
    return getattr(_CORO_TLS, "coro", None)


def _current_flow() -> "OlitinFlow | None":
    return getattr(_CORO_TLS, "flow", None)


class _CoroCloseSignal(BaseException):
    """Internal control signal used to cleanly unwind a closed coroutine or flow."""


class SignalConnection:
    def __init__(self, signal_obj: "OlitinSignal", callback: Value, once: bool = False):
        self.signal = signal_obj
        self.callback = callback
        self.once = once
        self.connected = True

    def disconnect(self) -> None:
        if self.connected:
            self.connected = False
            self.signal._remove_connection(self)


class OlitinSignal:
    def __init__(self, name: str = "Signal"):
        self.name = str(name)
        self.connections: list[SignalConnection] = []
        self._lock = threading.RLock()
        self._waiters: list[tuple[threading.Event, list[list[Value]]]] = []

    def connect(self, callback: Value, *, once: bool = False) -> SignalConnection:
        conn = SignalConnection(self, callback, once=once)
        with self._lock:
            self.connections.append(conn)
        return conn

    def _remove_connection(self, conn: SignalConnection) -> None:
        with self._lock:
            if conn in self.connections:
                self.connections.remove(conn)

    def disconnect_all(self) -> None:
        with self._lock:
            for c in list(self.connections):
                c.connected = False
            self.connections.clear()

    def fire(self, interp, args: list[Value], node: Node | None = None) -> None:
        call_node = node if node is not None else Node(1, 1)
        with self._lock:
            snapshot = list(self.connections)
            waiters = list(self._waiters)
            self._waiters.clear()

        for ev, box in waiters:
            box.append(list(args))
            ev.set()

        for conn in snapshot:
            if not conn.connected:
                continue
            if conn.once:
                conn.disconnect()
            interp.call_value(conn.callback, list(args), call_node)

    def wait(self, timeout: float | None = None) -> list[Value] | None:
        ev = threading.Event()
        box: list[list[Value]] = []
        with self._lock:
            self._waiters.append((ev, box))
        ok = ev.wait(timeout=timeout)
        if not ok:
            with self._lock:
                self._waiters = [w for w in self._waiters if w[0] is not ev]
            return None
        return box[0] if box else []


def _tag_obj_key(val: Value) -> int:
    v = first_value(val)
    if v.kind in ("null", "void"):
        raise ValueError("cannot tag null or void")
    return id(v.data)


class TaggerService:
    """Attach named ObjectTags to any Olitin object (Object3D, UIElement, Table, Instance, etc.)."""

    def __init__(self):
        self._lock = threading.RLock()
        self._tag_to_ids: dict[str, list[int]] = {}
        self._id_to_tags: dict[int, list[str]] = {}
        self._id_to_val: dict[int, Value] = {}
        self._added_signals: dict[str, OlitinSignal] = {}
        self._removed_signals: dict[str, OlitinSignal] = {}

    def add(self, val: Value, tag: str, interp=None, node: Node | None = None) -> bool:
        v = first_value(val)
        key = _tag_obj_key(v)
        t = str(tag)
        sig = None
        with self._lock:
            tags = self._id_to_tags.setdefault(key, [])
            if t in tags:
                return False
            tags.append(t)
            self._id_to_val[key] = v
            ids = self._tag_to_ids.setdefault(t, [])
            if key not in ids:
                ids.append(key)
            sig = self._added_signals.get(t)
        if sig is not None and interp is not None:
            sig.fire(interp, [v, Value("string", t)], node)
        return True

    def remove(self, val: Value, tag: str, interp=None, node: Node | None = None) -> bool:
        v = first_value(val)
        key = _tag_obj_key(v)
        t = str(tag)
        sig = None
        with self._lock:
            tags = self._id_to_tags.get(key)
            if not tags or t not in tags:
                return False
            tags.remove(t)
            if not tags:
                self._id_to_tags.pop(key, None)
                self._id_to_val.pop(key, None)
            ids = self._tag_to_ids.get(t)
            if ids and key in ids:
                ids.remove(key)
                if not ids:
                    self._tag_to_ids.pop(t, None)
            sig = self._removed_signals.get(t)
        if sig is not None and interp is not None:
            sig.fire(interp, [v, Value("string", t)], node)
        return True

    def clear_object(self, val: Value, interp=None, node: Node | None = None) -> None:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return
        key = id(v.data)
        with self._lock:
            tags = list(self._id_to_tags.get(key, ()))
        for t in tags:
            self.remove(v, t, interp=interp, node=node)

    def clear_by_raw(self, raw_obj, interp=None) -> None:
        key = id(raw_obj)
        with self._lock:
            v = self._id_to_val.get(key)
        if v is not None:
            self.clear_object(v, interp=interp)

    def has(self, val: Value, tag: str) -> bool:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return False
        with self._lock:
            tags = self._id_to_tags.get(id(v.data))
            return bool(tags and str(tag) in tags)

    def get_tagged(self, tag: str) -> list[Value]:
        t = str(tag)
        with self._lock:
            ids = list(self._tag_to_ids.get(t, ()))
            return [self._id_to_val[k] for k in ids if k in self._id_to_val]

    def get_tags(self, val: Value) -> list[str]:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return []
        with self._lock:
            return list(self._id_to_tags.get(id(v.data), ()))

    def all_tags(self) -> list[str]:
        with self._lock:
            return sorted(self._tag_to_ids.keys())

    def on_added(self, tag: str, cb: Value) -> SignalConnection:
        t = str(tag)
        with self._lock:
            sig = self._added_signals.setdefault(t, OlitinSignal(f"tagger.added:{t}"))
        return sig.connect(cb)

    def on_removed(self, tag: str, cb: Value) -> SignalConnection:
        t = str(tag)
        with self._lock:
            sig = self._removed_signals.setdefault(t, OlitinSignal(f"tagger.removed:{t}"))
        return sig.connect(cb)


def destroy_olitin_value(val: Value, interp=None) -> bool:
    """Safely destroy/remove an Object3D, UIElement, ParticleEmitter, Sound, Instance, or Table without raising."""
    v = first_value(val)
    if v.kind in ("null", "void"):
        return False

    if interp is not None:
        tagger: TaggerService | None = interp._runtime.get("tagger")
        if tagger is not None:
            try:
                tagger.clear_object(v, interp=interp)
            except Exception:
                pass

    kind = v.kind
    data = v.data

    if kind == "object3d":
        sc = getattr(data, "scene", None)
        if sc is not None:
            try:
                sc.remove_object(data)
            except Exception:
                pass
        data.visible = False
        data.render = False
        return True

    if kind == "ui_element":
        try:
            if getattr(data, "parent", None) is not None:
                data.parent.remove(data)
            elif getattr(data, "scene", None) is not None and data in data.scene.gui.roots:
                data.scene.gui.roots.remove(data)
            data.visible = False
            data.render = False
        except Exception:
            pass
        return True

    if kind in ("emitter2d", "emitter3d"):
        try:
            data.enabled = False
            data.render = False
            data.clear()
            sc = getattr(data, "scene", None)
            if sc is not None and data in sc.emitters:
                sc.emitters.remove(data)
            parent = getattr(data, "parent", None)
            if parent is not None and hasattr(parent, "emitters") and data in parent.emitters:
                parent.emitters.remove(data)
        except Exception:
            pass
        return True

    if kind == "sound":
        try:
            data.stop()
            sc = getattr(data, "scene", None)
            if sc is not None and data in sc.sounds:
                sc.sounds.remove(data)
        except Exception:
            pass
        return True

    if kind == "table":
        if interp is not None:
            hook = data.get(Value("string", "__destroy"))
            if hook.kind in ("function", "method", "builtin"):
                try:
                    interp.call_value(hook, [v], Node(1, 1))
                except Exception:
                    pass
        try:
            if not data.frozen:
                data.clear()
        except Exception:
            pass
        return True

    if kind == "instance" and interp is not None:
        found = data.cls.lookup_method("destroy")
        if found is not None:
            fn, owner = found
            from olitin.values import BoundMethod
            try:
                interp.call_value(Value("method", BoundMethod(data, fn, owner)), [], Node(1, 1))
            except Exception:
                pass
        return True

    return False


class DecayService:
    """Schedule safe timed cleanup of any object (Object3D, UIElement, ParticleEmitter, Sound, etc.)."""

    def __init__(self):
        self._lock = threading.RLock()
        self._entries: dict[int, tuple[threading.Timer, float, Value]] = {}

    def after(
        self,
        val: Value,
        seconds: float,
        interp,
        on_expire: Value | None = None,
    ) -> None:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return
        delay = max(0.0, float(seconds))
        key = id(v.data)
        deadline = time.monotonic() + delay

        def _fire():
            with self._lock:
                cur = self._entries.get(key)
                if cur is None or cur[1] != deadline:
                    return
                self._entries.pop(key, None)
            if on_expire is not None and on_expire.kind in ("function", "method", "builtin"):
                try:
                    child = interp._make_child_interp(root_scope=interp.root_scope)
                    child.call_value(on_expire, [v], Node(1, 1))
                except Exception:
                    pass
            destroy_olitin_value(v, interp=interp)

        if delay <= 0.0:
            self.cancel(v)
            if on_expire is not None and on_expire.kind in ("function", "method", "builtin"):
                try:
                    interp.call_value(on_expire, [v], Node(1, 1))
                except Exception:
                    pass
            destroy_olitin_value(v, interp=interp)
            return

        with self._lock:
            old = self._entries.pop(key, None)
            if old is not None:
                old[0].cancel()
            timer = threading.Timer(delay, _fire)
            timer.daemon = True
            self._entries[key] = (timer, deadline, v)
            timer.start()

    def cancel(self, val: Value) -> bool:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return False
        with self._lock:
            old = self._entries.pop(id(v.data), None)
            if old is not None:
                old[0].cancel()
                return True
            return False

    def remaining(self, val: Value) -> float | None:
        v = first_value(val)
        if v.kind in ("null", "void"):
            return None
        with self._lock:
            entry = self._entries.get(id(v.data))
            if entry is None:
                return None
            return max(0.0, entry[1] - time.monotonic())

    def count(self) -> int:
        with self._lock:
            return len(self._entries)

    def clear(self) -> None:
        with self._lock:
            for timer, _, _ in self._entries.values():
                timer.cancel()
            self._entries.clear()


class OlitinCoroutine:
    def __init__(self, interp, fn_val: Value):
        self._parent_interp = interp
        self.fn_val = fn_val
        self.status = "suspended"
        self._started = False
        self._closed = False
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._turn = "caller"
        self._to_worker: list[Value] = []
        self._to_caller: list[Value] = []
        self._error: OlitinError | None = None
        self._thread: threading.Thread | None = None

    def _worker_main(self) -> None:
        _CORO_TLS.coro = self
        try:
            with self._cond:
                while self._turn != "worker" and not self._closed:
                    self._cond.wait()
                if self._closed:
                    return
                init_args = list(self._to_worker)

            child = self._parent_interp._make_child_interp(root_scope=self._parent_interp.root_scope)
            res = child.call_value(self.fn_val, init_args, Node(1, 1))
            if res.kind == "multi":
                ret_list = list(res.data.values)
            elif res.kind == "void":
                ret_list = []
            else:
                ret_list = [res]

            with self._cond:
                self.status = "dead"
                self._to_caller = ret_list
                self._turn = "caller"
                self._cond.notify_all()
        except _CoroCloseSignal:
            with self._cond:
                self.status = "dead"
                self._to_caller = []
                self._turn = "caller"
                self._cond.notify_all()
        except OlitinError as err:
            with self._cond:
                self.status = "dead"
                self._error = err
                self._turn = "caller"
                self._cond.notify_all()
        except Exception as err:
            with self._cond:
                self.status = "dead"
                self._error = OlitinError(f"coroutine error: {err}", 1, 1, self._parent_interp.filename)
                self._turn = "caller"
                self._cond.notify_all()
        finally:
            _CORO_TLS.coro = None

    def resume(self, args: list[Value]) -> tuple[bool, list[Value], str | None]:
        caller_coro = _current_coro()
        with self._cond:
            if self.status == "dead":
                return False, [], "cannot resume dead coroutine"
            if self.status in ("running", "normal"):
                return False, [], "cannot resume non-suspended coroutine"

            if not self._started:
                self._started = True
                self._thread = threading.Thread(target=self._worker_main, daemon=True)
                self._thread.start()

            if caller_coro is not None:
                caller_coro.status = "normal"
            self.status = "running"
            self._error = None
            self._to_worker = list(args)
            self._turn = "worker"
            self._cond.notify_all()

            while self._turn != "caller":
                self._cond.wait()

            if caller_coro is not None:
                caller_coro.status = "running"

            if self._error is not None:
                return False, [], str(self._error.message)
            return True, list(self._to_caller), None

    def yield_values(self, values: list[Value]) -> list[Value]:
        with self._cond:
            self.status = "suspended"
            self._to_caller = list(values)
            self._turn = "caller"
            self._cond.notify_all()

            while self._turn != "worker" and not self._closed:
                self._cond.wait()

            if self._closed:
                raise _CoroCloseSignal()
            return list(self._to_worker)

    def close(self) -> tuple[bool, str | None]:
        with self._cond:
            if self.status == "running":
                return False, "cannot close a running coroutine"
            if self.status == "dead":
                return True, None
            self._closed = True
            self.status = "dead"
            self._turn = "worker"
            self._cond.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        return True, None


class OlitinFlow:
    """Reusable, for-in iterable generator built cleanly on top of OlitinCoroutine."""

    def __init__(self, interp, fn_val: Value, init_args: list[Value] | None = None):
        self._interp = interp
        self.fn_val = fn_val
        self._init_args = list(init_args) if init_args else []
        self._coro: OlitinCoroutine | None = None
        self.done = False
        self._step_count = 0
        self._emit_fn = Value(
            "builtin",
            interp.stdlib._fn_val("emit", self._on_emit).data,
        )

    def _on_emit(self, args: list[Value], node) -> Value:
        coro = _current_coro()
        if coro is None:
            raise OlitinError("emit() / flow.yield() can only be called inside a flow", node.line, node.column, self._interp.filename)
        sent = coro.yield_values(args if args else [NULL])
        if not sent:
            return NULL
        return sent[0] if len(sent) == 1 else pack_multi(sent)

    @property
    def status(self) -> str:
        if self.done:
            return "done"
        if self._coro is None:
            return "ready"
        return self._coro.status

    def next_step(self, args: list[Value] | None = None) -> tuple[bool, list[Value]]:
        if self.done:
            return False, []
        first_call = self._coro is None
        if first_call:
            self._coro = OlitinCoroutine(self._interp, self.fn_val)
            call_args = [self._emit_fn, *self._init_args]
            if args:
                call_args.extend(args)
        else:
            call_args = list(args) if args else []

        prev_flow = _current_flow()
        _CORO_TLS.flow = self
        try:
            ok, vals, err_msg = self._coro.resume(call_args)
        finally:
            _CORO_TLS.flow = prev_flow

        if not ok:
            self.done = True
            raise OlitinError(err_msg or "flow execution failed", 1, 1, self._interp.filename)

        if self._coro.status == "dead":
            self.done = True
            if vals:
                self._step_count += 1
                return True, vals
            return False, []

        self._step_count += 1
        return True, vals

    def reset(self) -> None:
        if self._coro is not None:
            self._coro.close()
            self._coro = None
        self.done = False
        self._step_count = 0

    def close(self) -> None:
        if self._coro is not None:
            self._coro.close()
            self._coro = None
        self.done = True

    def collect(self, limit: int | None = None) -> Table:
        tbl = Table()
        idx = 1
        while not self.done:
            if limit is not None and idx > limit:
                break
            has_val, vals = self.next_step()
            if not has_val:
                break
            val = vals[0] if len(vals) == 1 else (NULL if not vals else pack_multi(vals))
            tbl.set(make_int(idx), val)
            idx += 1
        return tbl
