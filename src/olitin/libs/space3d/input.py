"""Mouse, Keyboard, Keybind (`closeKeybind`), and 3D Raycast helpers for space3d."""

import math

from olitin.libs.space3d.math3d import Vec2, Vec3, basis_vectors

VALID_MOUSE_BEHAVIORS = ("Default", "LockCenter", "LockCurrent")
VALID_CURSORS = ("arrow", "hand", "crosshair", "ibeam", "wait", "sizeall")


def normalize_key_name(raw: str) -> str:
    s = str(raw).strip().upper()
    aliases = {
        "ESC": "ESCAPE",
        "RETURN": "ENTER",
        "SPACEBAR": "SPACE",
        " ": "SPACE",
        "CONTROL": "CTRL",
        "LCTRL": "CTRL",
        "RCTRL": "CTRL",
        "LEFT CTRL": "CTRL",
        "RIGHT CTRL": "CTRL",
        "CONTROL_L": "CTRL",
        "CONTROL_R": "CTRL",
        "LALT": "ALT",
        "RALT": "ALT",
        "LEFT ALT": "ALT",
        "RIGHT ALT": "ALT",
        "ALT_L": "ALT",
        "ALT_R": "ALT",
        "LSHIFT": "SHIFT",
        "RSHIFT": "SHIFT",
        "LEFT SHIFT": "SHIFT",
        "RIGHT SHIFT": "SHIFT",
        "SHIFT_L": "SHIFT",
        "SHIFT_R": "SHIFT",
        "BACKSPACE": "BACKSPACE",
    }
    return aliases.get(s, s)


def parse_keybind(spec: str | None) -> tuple[set[str], str] | None:
    """Parse a keybind like 'Alt+F4', 'Ctrl+Q', or 'F10' into (modifiers_set, main_key)."""
    if spec is None or not str(spec).strip():
        return None
    parts = [normalize_key_name(p) for p in str(spec).split("+") if p.strip()]
    if not parts:
        return None
    mods: set[str] = set()
    main_key = parts[-1]
    for p in parts[:-1]:
        if p in ("ALT", "CTRL", "SHIFT"):
            mods.add(p)
        else:
            mods.add(p)
    return mods, main_key


def matches_keybind(spec: str | None, pressed_key: str, keys_down: set[str]) -> bool:
    parsed = parse_keybind(spec)
    if parsed is None:
        return False
    mods, main_key = parsed
    pk = normalize_key_name(pressed_key)
    if pk != main_key:
        return False
    for m in mods:
        if m not in keys_down:
            return False
    return True


def normalize_mouse_button(btn) -> str:
    if isinstance(btn, int):
        return {1: "left", 2: "middle", 3: "right"}.get(btn, "left")
    s = str(btn).strip().lower()
    if s in ("left", "lmb", "1", "primary"):
        return "left"
    if s in ("right", "rmb", "3", "secondary"):
        return "right"
    if s in ("middle", "mmb", "2"):
        return "middle"
    return s


class MouseState:
    """Full Roblox-inspired mouse controller (`LockCenter`, `LockCurrent`, `Default`, independent `visible`, delta, wheel, raycast)."""

    def __init__(self, scene):
        self.scene = scene
        self.position = Vec2(0.0, 0.0)
        self.delta = Vec2(0.0, 0.0)
        self.wheel = 0.0
        self._behavior = "Default"
        self._visible = True
        self._cursor = "arrow"
        self.is_over_ui = False

        self._buttons_down: set[str] = set()
        self._buttons_pressed: set[str] = set()
        self._buttons_released: set[str] = set()

        self._lock_anchor: Vec2 | None = None
        self._pending_warp: Vec2 | None = None
        self._discard_next_motion = False
        self._visibility_dirty = True
        self._cursor_dirty = False

    @property
    def behavior(self) -> str:
        return self._behavior

    @behavior.setter
    def behavior(self, val: str) -> None:
        if val not in VALID_MOUSE_BEHAVIORS:
            raise ValueError(f"unknown MouseBehavior '{val}' (valid: {', '.join(VALID_MOUSE_BEHAVIORS)})")
        if val != self._behavior:
            self._behavior = val
            if val == "LockCurrent":
                self._lock_anchor = Vec2(float(int(round(self.position.x))), float(int(round(self.position.y))))
                self._discard_next_motion = True
            elif val == "LockCenter":
                self._lock_anchor = Vec2(float(self.scene.width // 2), float(self.scene.height // 2))
                self._pending_warp = self._lock_anchor
                self._discard_next_motion = True
            else:
                self._lock_anchor = None
                self._discard_next_motion = False

    @property
    def visible(self) -> bool:
        return self._visible

    @visible.setter
    def visible(self, val: bool) -> None:
        b = bool(val)
        if b != self._visible:
            self._visible = b
            self._visibility_dirty = True

    @property
    def cursor(self) -> str:
        return self._cursor

    def set_cursor(self, name: str) -> None:
        self._cursor = str(name)
        self._cursor_dirty = True

    def set_position(self, pos: Vec2) -> None:
        self.position = pos
        self._pending_warp = pos

    def is_down(self, btn="left") -> bool:
        return normalize_mouse_button(btn) in self._buttons_down

    def was_pressed(self, btn="left") -> bool:
        return normalize_mouse_button(btn) in self._buttons_pressed

    def was_released(self, btn="left") -> bool:
        return normalize_mouse_button(btn) in self._buttons_released

    def begin_frame(self) -> None:
        self.delta = Vec2(0.0, 0.0)
        self.wheel = 0.0
        self._buttons_pressed.clear()
        self._buttons_released.clear()

    def record_down(self, btn) -> str:
        b = normalize_mouse_button(btn)
        if b not in self._buttons_down:
            self._buttons_pressed.add(b)
        self._buttons_down.add(b)
        return b

    def record_up(self, btn) -> str:
        b = normalize_mouse_button(btn)
        self._buttons_down.discard(b)
        self._buttons_released.add(b)
        return b

    def record_motion(self, x: float, y: float, dx: float | None = None, dy: float | None = None) -> None:
        new_pos = Vec2(float(x), float(y))
        if dx is None or dy is None:
            dx = new_pos.x - self.position.x
            dy = new_pos.y - self.position.y
        self.delta = self.delta + Vec2(float(dx), float(dy))
        self.position = new_pos

    def ray_from_screen(self) -> tuple[Vec3, Vec3]:
        """Return (origin, normalized_dir) in world space from camera through mouse (or center when LockCenter)."""
        cam = self.scene.camera
        right, up, look = basis_vectors(cam.rotation)
        w = max(1.0, float(self.scene.width))
        h = max(1.0, float(self.scene.height))
        if self._behavior == "LockCenter":
            sx, sy = w * 0.5, h * 0.5
        else:
            sx, sy = self.position.x, self.position.y
        aspect = w / h
        tan_half = math.tan(math.radians(cam.fov) * 0.5)
        ndc_x = (2.0 * (sx / w) - 1.0) * aspect * tan_half
        ndc_y = (1.0 - 2.0 * (sy / h)) * tan_half
        direction = (look + right * ndc_x + up * ndc_y).normalize()
        return cam.position, direction

    def raycast(self, max_distance: float = 500.0, ignore_list=None) -> dict:
        origin, direction = self.ray_from_screen()
        return raycast_scene(self.scene, origin, direction, max_distance=max_distance, ignore_list=ignore_list)


def ray_aabb_intersect(origin: Vec3, direction: Vec3, bmin: Vec3, bmax: Vec3) -> tuple[float, Vec3] | None:
    """Slab ray-AABB intersection. Returns (t_hit, hit_normal) or None."""
    tmin = -1e18
    tmax = 1e18
    hit_axis = 0
    hit_sign = -1.0

    for axis, (o, d, mn, mx) in enumerate(
        (
            (origin.x, direction.x, bmin.x, bmax.x),
            (origin.y, direction.y, bmin.y, bmax.y),
            (origin.z, direction.z, bmin.z, bmax.z),
        )
    ):
        if abs(d) < 1e-8:
            if o < mn or o > mx:
                return None
            continue
        inv_d = 1.0 / d
        t1 = (mn - o) * inv_d
        t2 = (mx - o) * inv_d
        sign = -1.0
        if t1 > t2:
            t1, t2 = t2, t1
            sign = 1.0
        if t1 > tmin:
            tmin = t1
            hit_axis = axis
            hit_sign = sign
        if t2 < tmax:
            tmax = t2
        if tmin > tmax:
            return None

    if tmax < 0.0:
        return None
    t_hit = tmin if tmin >= 0.0 else tmax
    if hit_axis == 0:
        normal = Vec3(hit_sign, 0.0, 0.0)
    elif hit_axis == 1:
        normal = Vec3(0.0, hit_sign, 0.0)
    else:
        normal = Vec3(0.0, 0.0, hit_sign)
    return t_hit, normal


def raycast_scene(
    scene,
    origin: Vec3,
    direction: Vec3,
    *,
    max_distance: float = 500.0,
    ignore_list=None,
) -> dict:
    """Cast a 3D ray against scene objects (AABB). Returns {hit, object, point, normal, distance}."""
    d = direction.normalize()
    if d.length <= 1e-9:
        return {"hit": False, "object": None, "point": None, "normal": None, "distance": 0.0}
    ignore_ids = {id(o) for o in (ignore_list or ())}
    best_t = float(max_distance)
    best_obj = None
    best_norm = None

    for obj in scene.objects:
        if not obj.visible or not obj.render or id(obj) in ignore_ids:
            continue
        bmin, bmax = obj.world_aabb()
        res = ray_aabb_intersect(origin, d, bmin, bmax)
        if res is not None:
            t_hit, norm = res
            if 0.0 <= t_hit <= best_t:
                best_t = t_hit
                best_obj = obj
                best_norm = norm

    if best_obj is None:
        return {"hit": False, "object": None, "point": None, "normal": None, "distance": 0.0}
    return {
        "hit": True,
        "object": best_obj,
        "point": origin + d * best_t,
        "normal": best_norm,
        "distance": best_t,
    }
