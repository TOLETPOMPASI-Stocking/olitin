"""Olitin built-in `space3d` library v0.5.6: 3D Engine, Mouse & Keybinds, Roblox-style GUI/Layouts/Modifiers/BillboardGui, ParticleEmitter2D/3D, Metal + materialAffectsMass, AnimatedTexture, Frustum Culling, Collisions & Raycast."""

from pathlib import Path

from olitin.errors import OlitinError
from olitin.libs.space3d.audio import SoundHandle
from olitin.libs.space3d.gui import (
    GUIManager,
    UIAspectRatioConstraint,
    UICorner,
    UIElement,
    UIGradient,
    UIGridLayout,
    UIListLayout,
    UIPadding,
    UIScale,
    UIShadow,
    UIStroke,
    UI_MODIFIER_TYPES,
)
from olitin.libs.space3d.input import (
    TouchState,
    MouseState,
    VALID_MOUSE_BEHAVIORS,
    normalize_key_name,
    raycast_scene,
)
from olitin.libs.space3d.math3d import Vec2, Vec3
from olitin.libs.space3d.models import (
    Bone, Mesh, load_fbx, load_gltf, load_mesh, load_obj, load_ply, load_stl,
    make_box, make_cube, make_cylinder, make_plane, make_pyramid, make_sphere,
)
from olitin.libs.space3d.particles import ParticleEmitter2D, ParticleEmitter3D
from olitin.libs.space3d.physics import (
    MATERIAL_DENSITIES,
    VALID_MATERIALS,
    Camera3D,
    MutualLink,
    Object3D,
    Weld,
    step_scene_physics,
)
from olitin.libs.space3d.renderer import detect_best_backend, render_terminal_frame, run_scene_loop, save_frame_png
from olitin.libs.space3d.textures import AnimatedTexture, Skybox, Texture
from olitin.values import BuiltinFunc, Color, FALSE, NULL, NativeType, TRUE, Table, VOID, Value, first_value, is_truthy, make_int

OBJECT3D_TYPE = NativeType(name="Object3D", value_kind="object3d")
CAMERA3D_TYPE = NativeType(name="Camera", value_kind="camera3d")
WELD_TYPE = NativeType(name="Weld", value_kind="weld")
LINK_TYPE = NativeType(name="Link", value_kind="link")
BONE_TYPE = NativeType(name="Bone", value_kind="bone")
MOUSE_TYPE = NativeType(name="Mouse", value_kind="mouse")
GUI_TYPE = NativeType(name="GUI", value_kind="gui")
UI_ELEMENT_TYPE = NativeType(name="UIElement", value_kind="ui_element")
EMITTER2D_TYPE = NativeType(name="ParticleEmitter2D", value_kind="emitter2d")
EMITTER3D_TYPE = NativeType(name="ParticleEmitter3D", value_kind="emitter3d")

ALL_SPACE3D_KINDS = (
    "vec3", "vec2", "mesh", "object3d", "camera3d", "scene3d", "texture",
    "skybox", "sound", "weld", "link", "bone", "mouse", "touch", "gui",
    "ui_element", "ui_modifier", "emitter2d", "emitter3d",
)
WRITABLE_SPACE3D_KINDS = (
    "object3d", "camera3d", "scene3d", "sound", "weld", "link", "bone",
    "mouse", "touch", "texture", "ui_element", "ui_modifier", "emitter2d", "emitter3d",
)


class Scene3D:
    def __init__(
        self,
        interp,
        *,
        width: int = 800,
        height: int = 600,
        title: str = "Olitin space3d",
        backend: str = "auto",
        target_fps: int = 60,
        max_frames: int = 0,
        fullscreen: bool = False,
        resizable: bool = False,
        close_keybind: str | None = "Alt+F4",
        backface_culling: bool = True,
    ):
        self.interp = interp
        self.width, self.height = max(64, int(width)), max(64, int(height))
        self.title, self.backend = str(title), str(backend)
        self.active_backend = detect_best_backend(self.backend)
        self.target_fps, self.max_frames = max(1, int(target_fps)), max(0, int(max_frames))
        self.fps = float(self.target_fps)
        self.fullscreen = bool(fullscreen)
        self.resizable = bool(resizable)
        self.maximized = False
        self._windowed_size = (self.width, self.height)
        self._pending_resize: tuple[int, int] | None = None
        self._pending_maximized: bool | None = None
        self.close_keybind: str | None = close_keybind

        self.camera = Camera3D(scene=self)
        self.mouse = MouseState(self)
        self.touch = TouchState(self)
        self.gui = GUIManager(self)

        self.objects: list[Object3D] = []
        self.welds: list[Weld] = []
        self.links: list[MutualLink] = []
        self.sounds: list[SoundHandle] = []
        self.emitters: list[object] = []

        self.bg_color = Color.from_rgb(18, 22, 34)
        self.skybox: Skybox | None = Skybox()
        self.sun_direction = Vec3(0.45, 0.85, -0.35).normalize()
        self.ambient_light = 0.25
        self.wireframe = False
        self.backface_culling = bool(backface_culling)

        # Fog
        self.fog_enabled = False
        self.fog_color = Color.from_rgb(180, 200, 225)
        self.fog_start = 15.0
        self.fog_end = 60.0

        # Physics
        self.gravity_enabled = True
        self.gravity = Vec3(0.0, -9.81, 0.0)
        self.floor_y: float | None = None
        self.material_affects_mass = False

        # Window icon
        self.icon_path: str | None = None
        self.icon_texture: Texture | None = None
        self._icon_dirty: bool = False

        # Input state & callbacks
        self.running = False
        self._keys_down: set[str] = set()
        self._keys_pressed: set[str] = set()
        self._keys_released: set[str] = set()
        self.on_mouse_down = None
        self.on_mouse_up = None
        self.on_mouse_move = None
        self.on_mouse_wheel = None
        self.on_key_down = None
        self.on_key_up = None

    def _begin_frame_input(self) -> None:
        self._keys_pressed.clear()
        self._keys_released.clear()
        self.mouse.begin_frame()
        self.touch.begin_frame()

    def _fire_cb(self, cb, args: list[Value]) -> None:
        if cb is None or cb.kind in ("null", "void") or self.interp is None:
            return
        from olitin.ast import Node
        self.interp.call_value(cb, args, Node(1, 1))

    def _record_key_down(self, key: str) -> None:
        k = normalize_key_name(key)
        if k not in self._keys_down:
            self._keys_pressed.add(k)
        self._keys_down.add(k)
        self._fire_cb(self.on_key_down, [Value("string", k)])

    def _record_key_up(self, key: str) -> None:
        k = normalize_key_name(key)
        self._keys_down.discard(k)
        self._keys_released.add(k)
        self._fire_cb(self.on_key_up, [Value("string", k)])

    def _fire_mouse_down(self, btn: str, pos: Vec2) -> None:
        self._fire_cb(self.on_mouse_down, [Value("string", btn), Value("vec2", pos)])

    def _fire_mouse_up(self, btn: str, pos: Vec2) -> None:
        self._fire_cb(self.on_mouse_up, [Value("string", btn), Value("vec2", pos)])

    def _fire_mouse_move(self, pos: Vec2, delta: Vec2) -> None:
        self._fire_cb(self.on_mouse_move, [Value("vec2", pos), Value("vec2", delta)])

    def _fire_mouse_wheel(self, scroll: float) -> None:
        self._fire_cb(self.on_mouse_wheel, [Value("float", scroll)])

    def add_object(self, obj: Object3D) -> Object3D:
        obj.scene = self
        self.objects.append(obj)
        for em in obj.emitters:
            em.scene = self
            if em not in self.emitters:
                self.emitters.append(em)
        return obj

    def remove_object(self, obj: Object3D) -> None:
        if obj in self.objects:
            self.objects.remove(obj)
        self.welds = [w for w in self.welds if w.part0 is not obj and w.part1 is not obj]
        for lnk in list(obj._links):
            lnk.destroy()
        for em in obj.emitters:
            if em in self.emitters:
                self.emitters.remove(em)

    def add_emitter(self, em) -> object:
        em.scene = self
        if em not in self.emitters:
            self.emitters.append(em)
        return em


def _resolve_asset(interp, raw_path: str) -> Path:
    p = Path(raw_path)
    if p.is_file() or p.is_absolute():
        return p
    if interp and interp.filename and interp.filename not in ("<stdin>", "<repl>"):
        rel = Path(interp.filename).resolve().parent / p
        if rel.is_file():
            return rel
    return p


def _num_arg(val: Value, label: str, interp, node) -> float:
    v = first_value(val)
    if v.kind not in ("int", "float"):
        raise OlitinError(f"{label} expects a number, got {v.kind}", node.line, node.column, interp.filename)
    return float(v.data)


def _tbl_get(tbl: Table, key: str) -> Value:
    return tbl.get(Value("string", key))


def _load_tex_or_path(val: Value, interp, node) -> Texture | None:
    v = first_value(val)
    if v.kind == "null": return None
    if v.kind == "texture": return v.data
    if v.kind == "string":
        try: return Texture.load(_resolve_asset(interp, v.data))
        except Exception as err: raise OlitinError(str(err), node.line, node.column, interp.filename)
    raise OlitinError(f"texture must be a Texture or file path string, got {v.kind}", node.line, node.column, interp.filename)


def _apply_scene_icon_val(sc: Scene3D, val: Value, interp, node) -> None:
    v = first_value(val)
    if v.kind == "null":
        sc.icon_path = None; sc.icon_texture = None; sc._icon_dirty = True; return
    if v.kind == "texture":
        sc.icon_path = None; sc.icon_texture = v.data; sc._icon_dirty = True; return
    if v.kind == "string":
        p = _resolve_asset(interp, v.data)
        if not p.is_file():
            raise OlitinError(f"icon file not found: '{p}'", node.line, node.column, interp.filename)
        sc.icon_path = str(p); sc.icon_texture = None; sc._icon_dirty = True; return
    raise OlitinError(f"scene icon must be a file path (.ico/.png/.jpg), Texture, or null, got {v.kind}", node.line, node.column, interp.filename)


def _build_skybox_from_val(val: Value, interp, node) -> Skybox | None:
    v = first_value(val)
    if v.kind == "null": return None
    if v.kind == "skybox": return v.data
    if v.kind == "texture": return Skybox(image=v.data)
    if v.kind == "string": return Skybox(image=_load_tex_or_path(v, interp, node))
    if v.kind == "color": return Skybox(image=None, top_color=v.data, bottom_color=v.data)
    if v.kind == "table":
        tbl: Table = v.data
        if (img_v := _tbl_get(tbl, "image")).kind != "null":
            return Skybox(image=_load_tex_or_path(img_v, interp, node))
        faces = {}
        for fkey in ("front", "back", "left", "right", "up", "down"):
            if (fv := _tbl_get(tbl, fkey)).kind != "null":
                tex = _load_tex_or_path(fv, interp, node)
                if tex is not None: faces[fkey] = tex
        if faces:
            return Skybox(faces=faces)
        top_v, bot_v = _tbl_get(tbl, "top"), _tbl_get(tbl, "bottom")
        return Skybox(None, top_color=top_v.data if top_v.kind == "color" else Color.from_rgb(35, 78, 150), bottom_color=bot_v.data if bot_v.kind == "color" else Color.from_rgb(135, 195, 245))
    raise OlitinError(f"invalid Skybox value of type {v.kind}", node.line, node.column, interp.filename)


def _raycast_dict_to_table(res: dict) -> Value:
    t = Table()
    t.set(Value("string", "hit"), TRUE if res["hit"] else FALSE)
    t.set(Value("string", "object"), NULL if res["object"] is None else Value("object3d", res["object"]))
    t.set(Value("string", "point"), NULL if res["point"] is None else Value("vec3", res["point"]))
    t.set(Value("string", "normal"), NULL if res["normal"] is None else Value("vec3", res["normal"]))
    t.set(Value("string", "distance"), Value("float", float(res["distance"])))
    return Value("table", t)


def _build_object_from_opts(mesh: Mesh, opts_val: Value | None, scene: Scene3D | None, interp, node) -> Object3D:
    kwargs: dict = {"scene": scene}
    if opts_val is not None and (ov := first_value(opts_val)).kind != "null":
        if ov.kind != "table":
            raise OlitinError("Object3D options must be a table", node.line, node.column, interp.filename)
        tbl: Table = ov.data
        if (v := _tbl_get(tbl, "name")).kind == "string": kwargs["name"] = v.data
        if (v := _tbl_get(tbl, "position")).kind == "vec3": kwargs["position"] = v.data
        if (v := _tbl_get(tbl, "rotation")).kind == "vec3": kwargs["rotation"] = v.data
        if (v := _tbl_get(tbl, "scale")).kind == "vec3": kwargs["scale"] = v.data
        elif v.kind in ("int", "float"): kwargs["scale"] = Vec3(float(v.data), float(v.data), float(v.data))
        if (v := _tbl_get(tbl, "color")).kind == "color": kwargs["color"] = v.data
        if (v := _tbl_get(tbl, "material")).kind == "string": kwargs["material"] = v.data
        if (v := _tbl_get(tbl, "texture")).kind != "null": kwargs["texture"] = _load_tex_or_path(v, interp, node)
        if (v := _tbl_get(tbl, "textureScale")).kind == "vec2": kwargs["texture_scale"] = v.data
        if (v := _tbl_get(tbl, "textureOffset")).kind == "vec2": kwargs["texture_offset"] = v.data
        if (v := _tbl_get(tbl, "reflectance")).kind in ("int", "float"): kwargs["reflectance"] = float(v.data)
        if (v := _tbl_get(tbl, "transparency")).kind in ("int", "float"): kwargs["transparency"] = float(v.data)
        if (v := _tbl_get(tbl, "lightRange")).kind in ("int", "float"): kwargs["light_range"] = float(v.data)
        if (v := _tbl_get(tbl, "lightIntensity")).kind in ("int", "float"): kwargs["light_intensity"] = float(v.data)
        if (v := _tbl_get(tbl, "anchored")).kind != "null": kwargs["anchored"] = is_truthy(v)
        if (v := _tbl_get(tbl, "mass")).kind in ("int", "float"): kwargs["mass"] = float(v.data)
        if (v := _tbl_get(tbl, "massless")).kind != "null": kwargs["massless"] = is_truthy(v)
        if (v := _tbl_get(tbl, "materialAffectsMass")).kind != "null": kwargs["material_affects_mass"] = is_truthy(v)
        elif (v := _tbl_get(tbl, "materialEffectsMass")).kind != "null": kwargs["material_affects_mass"] = is_truthy(v)
        if (v := _tbl_get(tbl, "gravityScale")).kind in ("int", "float"): kwargs["gravity_scale"] = float(v.data)
        if (v := _tbl_get(tbl, "canCollide")).kind != "null": kwargs["can_collide"] = is_truthy(v)
        if (v := _tbl_get(tbl, "restitution")).kind in ("int", "float"): kwargs["restitution"] = float(v.data)
        if (v := _tbl_get(tbl, "friction")).kind in ("int", "float"): kwargs["friction"] = float(v.data)
        if (v := _tbl_get(tbl, "visible")).kind != "null": kwargs["visible"] = is_truthy(v)
        if (v := _tbl_get(tbl, "render")).kind != "null": kwargs["render"] = is_truthy(v)
        elif (v := _tbl_get(tbl, "focus")).kind != "null": kwargs["render"] = is_truthy(v)
        if (v := _tbl_get(tbl, "unfocusOnHide")).kind != "null": kwargs["unfocus_on_hide"] = is_truthy(v)
        if (v := _tbl_get(tbl, "doubleSided")).kind != "null": kwargs["double_sided"] = is_truthy(v)
    try:
        return Object3D(mesh, **kwargs)
    except ValueError as err:
        raise OlitinError(str(err), node.line, node.column, interp.filename)


def _build_ui_element(kind: str, opts_val: Value | None, scene: Scene3D | None, interp, node) -> UIElement:
    kw: dict = {"scene": scene}
    if opts_val is not None and (ov := first_value(opts_val)).kind != "null":
        if ov.kind != "table":
            raise OlitinError(f"{kind} options must be a table", node.line, node.column, interp.filename)
        t: Table = ov.data
        if (v := _tbl_get(t, "name")).kind == "string": kw["name"] = v.data
        if (v := _tbl_get(t, "position")).kind == "vec2": kw["position"] = v.data
        if (v := _tbl_get(t, "size")).kind == "vec2": kw["size"] = v.data
        if (v := _tbl_get(t, "anchor")).kind == "string": kw["anchor"] = v.data
        if (v := _tbl_get(t, "color")).kind == "color": kw["color"] = v.data
        if (v := _tbl_get(t, "transparency")).kind in ("int", "float"): kw["transparency"] = float(v.data)
        if (v := _tbl_get(t, "visible")).kind != "null": kw["visible"] = is_truthy(v)
        if (v := _tbl_get(t, "render")).kind != "null": kw["render"] = is_truthy(v)
        elif (v := _tbl_get(t, "focus")).kind != "null": kw["render"] = is_truthy(v)
        if (v := _tbl_get(t, "zIndex")).kind in ("int", "float"): kw["z_index"] = int(v.data)
        if (v := _tbl_get(t, "rotation")).kind in ("int", "float"): kw["rotation"] = float(v.data)
        if (v := _tbl_get(t, "clipDescendants")).kind != "null": kw["clip_descendants"] = is_truthy(v)
        if (v := _tbl_get(t, "text")).kind == "string": kw["text"] = v.data
        if (v := _tbl_get(t, "fontSize")).kind in ("int", "float"): kw["font_size"] = int(v.data)
        if (v := _tbl_get(t, "textColor")).kind == "color": kw["text_color"] = v.data
        if (v := _tbl_get(t, "align")).kind == "string": kw["align"] = v.data
        if (v := _tbl_get(t, "bold")).kind != "null": kw["bold"] = is_truthy(v)
        if (v := _tbl_get(t, "hoverColor")).kind == "color": kw["hover_color"] = v.data
        if (v := _tbl_get(t, "pressedColor")).kind == "color": kw["pressed_color"] = v.data
        if (v := _tbl_get(t, "onClick")).kind != "null": kw["on_click"] = v
        if (v := _tbl_get(t, "onHover")).kind != "null": kw["on_hover"] = v
        if (v := _tbl_get(t, "onLeave")).kind != "null": kw["on_leave"] = v
        if (v := _tbl_get(t, "image")).kind != "null": kw["image"] = _load_tex_or_path(v, interp, node)
        elif (v := _tbl_get(t, "texture")).kind != "null": kw["image"] = _load_tex_or_path(v, interp, node)
        if (v := _tbl_get(t, "value")).kind in ("int", "float"): kw["value"] = float(v.data)
        if (v := _tbl_get(t, "maxValue")).kind in ("int", "float"): kw["max_value"] = float(v.data)
        if (v := _tbl_get(t, "fillColor")).kind == "color": kw["fill_color"] = v.data
        if (v := _tbl_get(t, "bgColor")).kind == "color": kw["bg_color"] = v.data
        if (v := _tbl_get(t, "showText")).kind != "null": kw["show_text"] = is_truthy(v)
        if (v := _tbl_get(t, "placeholder")).kind == "string": kw["placeholder"] = v.data
        if (v := _tbl_get(t, "onSubmit")).kind != "null": kw["on_submit"] = v
        if (v := _tbl_get(t, "onChange")).kind != "null": kw["on_change"] = v
        if (v := _tbl_get(t, "scrollSpeed")).kind in ("int", "float"): kw["scroll_speed"] = float(v.data)
        if (v := _tbl_get(t, "adornee")).kind in ("object3d", "vec3"): kw["adornee"] = v.data
        elif (v := _tbl_get(t, "target")).kind in ("object3d", "vec3"): kw["adornee"] = v.data
        if (v := _tbl_get(t, "studsOffset")).kind == "vec3": kw["studs_offset"] = v.data
        elif (v := _tbl_get(t, "offset")).kind == "vec3": kw["studs_offset"] = v.data
        if (v := _tbl_get(t, "maxDistance")).kind in ("int", "float"): kw["max_distance"] = float(v.data)
        if (v := _tbl_get(t, "cornerRadius")).kind in ("int", "float"): kw["corner_radius"] = float(v.data)
        if (v := _tbl_get(t, "borderWidth")).kind in ("int", "float"): kw["border_width"] = float(v.data)
        if (v := _tbl_get(t, "borderColor")).kind == "color": kw["border_color"] = v.data
    return UIElement(kind, **kw)


def _build_emitter2d(opts_val: Value | None, scene: Scene3D | None, interp, node) -> ParticleEmitter2D:
    kw: dict = {"scene": scene}
    if opts_val is not None and (ov := first_value(opts_val)).kind != "null":
        if ov.kind != "table":
            raise OlitinError("ParticleEmitter2D options must be a table", node.line, node.column, interp.filename)
        t: Table = ov.data
        if (v := _tbl_get(t, "parent")).kind in ("object3d", "ui_element"): kw["parent"] = v.data
        if (v := _tbl_get(t, "position")).kind in ("vec3", "vec2"): kw["position"] = v.data
        if (v := _tbl_get(t, "texture")).kind != "null": kw["texture"] = _load_tex_or_path(v, interp, node)
        if (v := _tbl_get(t, "rate")).kind in ("int", "float"): kw["rate"] = float(v.data)
        if (v := _tbl_get(t, "lifetime")).kind in ("int", "float"): kw["lifetime"] = float(v.data)
        if (v := _tbl_get(t, "speed")).kind in ("int", "float"): kw["speed"] = float(v.data)
        if (v := _tbl_get(t, "spread")).kind in ("int", "float"): kw["spread"] = float(v.data)
        if (v := _tbl_get(t, "direction")).kind in ("vec3", "vec2"): kw["direction"] = v.data
        if (v := _tbl_get(t, "rotationSpeed")).kind in ("int", "float"): kw["rotation_speed"] = float(v.data)
        if (v := _tbl_get(t, "sizeStart")).kind in ("int", "float"): kw["size_start"] = float(v.data)
        if (v := _tbl_get(t, "sizeEnd")).kind in ("int", "float"): kw["size_end"] = float(v.data)
        if (v := _tbl_get(t, "colorStart")).kind == "color": kw["color_start"] = v.data
        elif (v := _tbl_get(t, "color")).kind == "color": kw["color_start"] = v.data
        if (v := _tbl_get(t, "colorEnd")).kind == "color": kw["color_end"] = v.data
        if (v := _tbl_get(t, "transparencyStart")).kind in ("int", "float"): kw["transparency_start"] = float(v.data)
        if (v := _tbl_get(t, "transparencyEnd")).kind in ("int", "float"): kw["transparency_end"] = float(v.data)
        if (v := _tbl_get(t, "gravityScale")).kind in ("int", "float"): kw["gravity_scale"] = float(v.data)
        if (v := _tbl_get(t, "lockedToObject")).kind != "null": kw["locked_to_object"] = is_truthy(v)
        elif (v := _tbl_get(t, "lockedToPart")).kind != "null": kw["locked_to_object"] = is_truthy(v)
        if (v := _tbl_get(t, "maxParticles")).kind in ("int", "float"): kw["max_particles"] = int(v.data)
        if (v := _tbl_get(t, "cullDistance")).kind in ("int", "float"): kw["cull_distance"] = float(v.data)
        if (v := _tbl_get(t, "enabled")).kind != "null": kw["enabled"] = is_truthy(v)
        if (v := _tbl_get(t, "render")).kind != "null": kw["render"] = is_truthy(v)
        elif (v := _tbl_get(t, "focus")).kind != "null": kw["render"] = is_truthy(v)
        if (v := _tbl_get(t, "shape")).kind == "string": kw["shape"] = v.data
    return ParticleEmitter2D(**kw)


def _build_emitter3d(opts_val: Value | None, scene: Scene3D | None, interp, node) -> ParticleEmitter3D:
    kw: dict = {"scene": scene}
    if opts_val is not None and (ov := first_value(opts_val)).kind != "null":
        if ov.kind != "table":
            raise OlitinError("ParticleEmitter3D options must be a table", node.line, node.column, interp.filename)
        t: Table = ov.data
        if (v := _tbl_get(t, "parent")).kind in ("object3d", "ui_element"): kw["parent"] = v.data
        if (v := _tbl_get(t, "position")).kind in ("vec3", "vec2"): kw["position"] = v.data
        if (v := _tbl_get(t, "mesh")).kind == "mesh": kw["meshes"] = [v.data]
        if (v := _tbl_get(t, "meshes")).kind == "table":
            ms = [val.data for _, val in v.data.entries if val.kind == "mesh"]
            if ms: kw["meshes"] = ms
        if (v := _tbl_get(t, "material")).kind == "string": kw["material"] = v.data
        if (v := _tbl_get(t, "texture")).kind != "null": kw["texture"] = _load_tex_or_path(v, interp, node)
        if (v := _tbl_get(t, "rate")).kind in ("int", "float"): kw["rate"] = float(v.data)
        if (v := _tbl_get(t, "lifetime")).kind in ("int", "float"): kw["lifetime"] = float(v.data)
        if (v := _tbl_get(t, "speed")).kind in ("int", "float"): kw["speed"] = float(v.data)
        if (v := _tbl_get(t, "spread")).kind in ("int", "float"): kw["spread"] = float(v.data)
        if (v := _tbl_get(t, "direction")).kind in ("vec3", "vec2"): kw["direction"] = v.data
        if (v := _tbl_get(t, "rotationSpeed")).kind == "vec3": kw["rotation_speed"] = v.data
        elif v.kind in ("int", "float"): kw["rotation_speed"] = Vec3(float(v.data), float(v.data), float(v.data))
        if (v := _tbl_get(t, "sizeStart")).kind in ("int", "float"): kw["size_start"] = float(v.data)
        if (v := _tbl_get(t, "sizeEnd")).kind in ("int", "float"): kw["size_end"] = float(v.data)
        if (v := _tbl_get(t, "colorStart")).kind == "color": kw["color_start"] = v.data
        elif (v := _tbl_get(t, "color")).kind == "color": kw["color_start"] = v.data
        if (v := _tbl_get(t, "colorEnd")).kind == "color": kw["color_end"] = v.data
        if (v := _tbl_get(t, "transparencyStart")).kind in ("int", "float"): kw["transparency_start"] = float(v.data)
        if (v := _tbl_get(t, "transparencyEnd")).kind in ("int", "float"): kw["transparency_end"] = float(v.data)
        if (v := _tbl_get(t, "gravityScale")).kind in ("int", "float"): kw["gravity_scale"] = float(v.data)
        if (v := _tbl_get(t, "lockedToObject")).kind != "null": kw["locked_to_object"] = is_truthy(v)
        elif (v := _tbl_get(t, "lockedToPart")).kind != "null": kw["locked_to_object"] = is_truthy(v)
        if (v := _tbl_get(t, "maxParticles")).kind in ("int", "float"): kw["max_particles"] = int(v.data)
        if (v := _tbl_get(t, "cullDistance")).kind in ("int", "float"): kw["cull_distance"] = float(v.data)
        if (v := _tbl_get(t, "enabled")).kind != "null": kw["enabled"] = is_truthy(v)
        if (v := _tbl_get(t, "render")).kind != "null": kw["render"] = is_truthy(v)
        elif (v := _tbl_get(t, "focus")).kind != "null": kw["render"] = is_truthy(v)
    return ParticleEmitter3D(**kw)


def _create_sound(args: list[Value], scene: Scene3D | None, interp, node, *, auto_play: bool = False) -> Value:
    if len(args) < 1 or len(args) > 2:
        raise OlitinError("Sound expects (filePath, [options])", node.line, node.column, interp.filename)
    path_v = first_value(args[0])
    if path_v.kind != "string":
        raise OlitinError("Sound file path must be a string", node.line, node.column, interp.filename)
    resolved = _resolve_asset(interp, path_v.data)
    volume, loop, position, attach_to, min_dist, max_dist = 1.0, False, None, None, 1.0, 35.0
    if len(args) == 2:
        opt = first_value(args[1])
        if opt.kind in ("vec3", "vec2"): position = opt.data
        elif opt.kind == "object3d": attach_to = opt.data
        elif opt.kind == "table":
            tbl: Table = opt.data
            if (v := _tbl_get(tbl, "volume")).kind in ("int", "float"): volume = float(v.data)
            if (v := _tbl_get(tbl, "loop")).kind != "null": loop = is_truthy(v)
            if (v := _tbl_get(tbl, "position")).kind in ("vec3", "vec2"): position = v.data
            if (v := _tbl_get(tbl, "attachTo")).kind == "object3d": attach_to = v.data
            if (v := _tbl_get(tbl, "minDistance")).kind in ("int", "float"): min_dist = float(v.data)
            if (v := _tbl_get(tbl, "maxDistance")).kind in ("int", "float"): max_dist = float(v.data)
        elif opt.kind != "null":
            raise OlitinError("Sound 2nd argument must be a Vec3, Vec2, Object3D, or options table", node.line, node.column, interp.filename)
    snd = SoundHandle(str(resolved), volume=volume, loop=loop, position=position, attach_to=attach_to, min_distance=min_dist, max_distance=max_dist, scene=scene)
    if scene is not None: scene.sounds.append(snd)
    if auto_play:
        try: snd.play()
        except FileNotFoundError as err: raise OlitinError(str(err), node.line, node.column, interp.filename)
    return Value("sound", snd)


def build_space3d_module(interp) -> Value:
    tbl = Table()
    def _fn(name: str, py_fn): return Value("builtin", BuiltinFunc(f"space3d.{name}", py_fn))

    # Material & MouseBehavior frozen tables
    mat_tbl = Table()
    for m in VALID_MATERIALS: mat_tbl.set(Value("string", m), Value("string", m))
    mat_tbl.frozen = True
    tbl.set(Value("string", "Material"), Value("table", mat_tbl))

    mb_tbl = Table()
    for b in VALID_MOUSE_BEHAVIORS: mb_tbl.set(Value("string", b), Value("string", b))
    mb_tbl.frozen = True
    tbl.set(Value("string", "MouseBehavior"), Value("table", mb_tbl))

    def _vec3_ctor(args, node):
        if len(args) == 0: return Value("vec3", Vec3(0.0, 0.0, 0.0))
        if len(args) == 1:
            v = first_value(args[0])
            if v.kind == "vec3": return v
            s = _num_arg(v, "Vec3()", interp, node)
            return Value("vec3", Vec3(s, s, s))
        if len(args) == 3:
            return Value("vec3", Vec3(_num_arg(args[0], "Vec3.x", interp, node), _num_arg(args[1], "Vec3.y", interp, node), _num_arg(args[2], "Vec3.z", interp, node)))
        raise OlitinError("Vec3() expects 0, 1, or 3 numbers", node.line, node.column, interp.filename)

    def _vec2_ctor(args, node):
        if len(args) == 0: return Value("vec2", Vec2(0.0, 0.0))
        if len(args) == 1:
            v = first_value(args[0])
            if v.kind == "vec2": return v
            s = _num_arg(v, "Vec2()", interp, node)
            return Value("vec2", Vec2(s, s))
        if len(args) == 2:
            return Value("vec2", Vec2(_num_arg(args[0], "Vec2.x", interp, node), _num_arg(args[1], "Vec2.y", interp, node)))
        raise OlitinError("Vec2() expects 0, 1, or 2 numbers", node.line, node.column, interp.filename)

    tbl.set(Value("string", "Vec3"), _fn("Vec3", _vec3_ctor))
    tbl.set(Value("string", "Vec2"), _fn("Vec2", _vec2_ctor))
    tbl.set(Value("string", "Object3D"), Value("native_type", OBJECT3D_TYPE))
    tbl.set(Value("string", "Camera"), Value("native_type", CAMERA3D_TYPE))
    tbl.set(Value("string", "Weld"), Value("native_type", WELD_TYPE))
    tbl.set(Value("string", "Link"), Value("native_type", LINK_TYPE))
    tbl.set(Value("string", "Bone"), Value("native_type", BONE_TYPE))
    tbl.set(Value("string", "Mouse"), Value("native_type", MOUSE_TYPE))
    tbl.set(Value("string", "GUI"), Value("native_type", GUI_TYPE))
    tbl.set(Value("string", "UIElement"), Value("native_type", UI_ELEMENT_TYPE))

    # Mesh namespace
    mesh_tbl = Table()
    def _wrap_loader(loader_fn, label: str):
        def _do(args, node):
            if len(args) != 1 or first_value(args[0]).kind != "string":
                raise OlitinError(f"Mesh.{label}() expects a file path string", node.line, node.column, interp.filename)
            try: return Value("mesh", loader_fn(_resolve_asset(interp, first_value(args[0]).data)))
            except Exception as err: raise OlitinError(str(err), node.line, node.column, interp.filename)
        return _do

    mesh_tbl.set(Value("string", "cube"), _fn("Mesh.cube", lambda a, n: Value("mesh", make_cube(_num_arg(a[0], "size", interp, n) if a else 1.0))))
    mesh_tbl.set(Value("string", "box"), _fn("Mesh.box", lambda a, n: Value("mesh", make_box(_num_arg(a[0], "w", interp, n), _num_arg(a[1], "h", interp, n), _num_arg(a[2], "d", interp, n)))))
    mesh_tbl.set(Value("string", "pyramid"), _fn("Mesh.pyramid", lambda a, n: Value("mesh", make_pyramid(_num_arg(a[0], "size", interp, n) if a else 1.0, _num_arg(a[1], "h", interp, n) if len(a) >= 2 else None))))
    mesh_tbl.set(Value("string", "plane"), _fn("Mesh.plane", lambda a, n: Value("mesh", make_plane(_num_arg(a[0], "w", interp, n) if a else 4.0, _num_arg(a[1], "d", interp, n) if len(a) >= 2 else (_num_arg(a[0], "w", interp, n) if a else 4.0)))))
    mesh_tbl.set(Value("string", "sphere"), _fn("Mesh.sphere", lambda a, n: Value("mesh", make_sphere(_num_arg(a[0], "r", interp, n) if a else 0.5, int(_num_arg(a[1], "seg", interp, n)) if len(a) >= 2 else 16, int(_num_arg(a[2], "rings", interp, n)) if len(a) >= 3 else 12))))
    mesh_tbl.set(Value("string", "cylinder"), _fn("Mesh.cylinder", lambda a, n: Value("mesh", make_cylinder(_num_arg(a[0], "r", interp, n) if a else 0.5, _num_arg(a[1], "h", interp, n) if len(a) >= 2 else 1.0, int(_num_arg(a[2], "seg", interp, n)) if len(a) >= 3 else 16))))
    mesh_tbl.set(Value("string", "load"), _fn("Mesh.load", _wrap_loader(load_mesh, "load")))
    mesh_tbl.set(Value("string", "loadOBJ"), _fn("Mesh.loadOBJ", _wrap_loader(load_obj, "loadOBJ")))
    mesh_tbl.set(Value("string", "loadFBX"), _fn("Mesh.loadFBX", _wrap_loader(load_fbx, "loadFBX")))
    mesh_tbl.set(Value("string", "loadGLTF"), _fn("Mesh.loadGLTF", _wrap_loader(load_gltf, "loadGLTF")))
    mesh_tbl.set(Value("string", "loadSTL"), _fn("Mesh.loadSTL", _wrap_loader(load_stl, "loadSTL")))
    mesh_tbl.set(Value("string", "loadPLY"), _fn("Mesh.loadPLY", _wrap_loader(load_ply, "loadPLY")))
    tbl.set(Value("string", "Mesh"), Value("table", mesh_tbl))

    # Texture namespace (incl. Texture.animated!)
    tex_tbl = Table()
    tex_tbl.set(Value("string", "load"), _fn("Texture.load", lambda a, n: Value("texture", _load_tex_or_path(a[0], interp, n))))
    tex_tbl.set(Value("string", "solid"), _fn("Texture.solid", lambda a, n: Value("texture", Texture.solid(first_value(a[0]).data))))
    tex_tbl.set(Value("string", "checker"), _fn("Texture.checker", lambda a, n: Value("texture", Texture.checker(
        first_value(a[0]).data if len(a) >= 1 and first_value(a[0]).kind == "color" else Color.from_rgb(240, 240, 240),
        first_value(a[1]).data if len(a) >= 2 and first_value(a[1]).kind == "color" else Color.from_rgb(45, 55, 72),
        int(_num_arg(a[2], "size", interp, n)) if len(a) >= 3 else 64,
        int(_num_arg(a[3], "cells", interp, n)) if len(a) >= 4 else 8,
    ))))

    def _t_animated(args, node):
        if len(args) < 1 or len(args) > 2:
            raise OlitinError("Texture.animated() expects (pathOrTexture, [options])", node.line, node.column, interp.filename)
        sheet = _load_tex_or_path(args[0], interp, node)
        if sheet is None:
            raise OlitinError("Texture.animated() requires a valid sprite-sheet image", node.line, node.column, interp.filename)
        kw = {}
        if len(args) == 2 and (ov := first_value(args[1])).kind == "table":
            t = ov.data
            if (v := _tbl_get(t, "frameWidth")).kind in ("int", "float"): kw["frame_width"] = int(v.data)
            if (v := _tbl_get(t, "frameHeight")).kind in ("int", "float"): kw["frame_height"] = int(v.data)
            if (v := _tbl_get(t, "frames")).kind in ("int", "float"): kw["frames"] = int(v.data)
            if (v := _tbl_get(t, "cols")).kind in ("int", "float"): kw["cols"] = int(v.data)
            if (v := _tbl_get(t, "rows")).kind in ("int", "float"): kw["rows"] = int(v.data)
            if (v := _tbl_get(t, "fps")).kind in ("int", "float"): kw["fps"] = float(v.data)
            if (v := _tbl_get(t, "direction")).kind == "string": kw["direction"] = v.data
            if (v := _tbl_get(t, "loop")).kind != "null": kw["loop"] = is_truthy(v)
            if (v := _tbl_get(t, "playing")).kind != "null": kw["playing"] = is_truthy(v)
        return Value("texture", AnimatedTexture(sheet, **kw))

    tex_tbl.set(Value("string", "animated"), _fn("Texture.animated", _t_animated))
    tbl.set(Value("string", "Texture"), Value("table", tex_tbl))

    # Roblox-style UI Widget & Modifier constructors
    for w_kind in ("Frame", "TextLabel", "TextButton", "ImageLabel", "ImageButton", "ProgressBar", "TextBox", "ScrollingFrame", "BillboardGui"):
        tbl.set(Value("string", w_kind), _fn(w_kind, lambda a, n, k=w_kind: Value("ui_element", _build_ui_element(k, a[0] if a else None, None, interp, n))))

    def _ui_corner(a, n):
        r = 8.0
        if a:
            v = first_value(a[0])
            if v.kind in ("int", "float"): r = float(v.data)
            elif v.kind == "table" and (rv := _tbl_get(v.data, "radius")).kind in ("int", "float"): r = float(rv.data)
        return Value("ui_modifier", UICorner(radius=r))

    def _ui_stroke(a, n):
        c, th, tr = Color.from_rgb(255, 255, 255), 2.0, 0.0
        if a and (v := first_value(a[0])).kind == "table":
            if (x := _tbl_get(v.data, "color")).kind == "color": c = x.data
            if (x := _tbl_get(v.data, "thickness")).kind in ("int", "float"): th = float(x.data)
            if (x := _tbl_get(v.data, "transparency")).kind in ("int", "float"): tr = float(x.data)
        elif a:
            if first_value(a[0]).kind == "color": c = first_value(a[0]).data
            if len(a) >= 2 and first_value(a[1]).kind in ("int", "float"): th = float(first_value(a[1]).data)
        return Value("ui_modifier", UIStroke(color=c, thickness=th, transparency=tr))

    def _ui_shadow(a, n):
        c, off, tr, bl = Color.from_rgb(0, 0, 0), Vec2(4.0, 4.0), 0.45, 4.0
        if a and (v := first_value(a[0])).kind == "table":
            if (x := _tbl_get(v.data, "color")).kind == "color": c = x.data
            if (x := _tbl_get(v.data, "offset")).kind == "vec2": off = x.data
            if (x := _tbl_get(v.data, "transparency")).kind in ("int", "float"): tr = float(x.data)
            if (x := _tbl_get(v.data, "blur")).kind in ("int", "float"): bl = float(x.data)
        return Value("ui_modifier", UIShadow(color=c, offset=off, transparency=tr, blur=bl))

    def _ui_padding(a, n):
        top = bot = left = right = 8.0
        if a:
            v = first_value(a[0])
            if v.kind in ("int", "float"):
                top = bot = left = right = float(v.data)
            elif v.kind == "table":
                if (x := _tbl_get(v.data, "all")).kind in ("int", "float"): top = bot = left = right = float(x.data)
                if (x := _tbl_get(v.data, "top")).kind in ("int", "float"): top = float(x.data)
                if (x := _tbl_get(v.data, "bottom")).kind in ("int", "float"): bot = float(x.data)
                if (x := _tbl_get(v.data, "left")).kind in ("int", "float"): left = float(x.data)
                if (x := _tbl_get(v.data, "right")).kind in ("int", "float"): right = float(x.data)
        return Value("ui_modifier", UIPadding(top=top, bottom=bot, left=left, right=right))

    def _ui_gradient(a, n):
        ca, cb, rot = Color.from_rgb(6, 182, 212), Color.from_rgb(168, 85, 247), 0.0
        if a and (v := first_value(a[0])).kind == "table":
            if (x := _tbl_get(v.data, "colorA")).kind == "color": ca = x.data
            if (x := _tbl_get(v.data, "colorB")).kind == "color": cb = x.data
            if (x := _tbl_get(v.data, "rotation")).kind in ("int", "float"): rot = float(x.data)
        elif len(a) >= 2:
            if first_value(a[0]).kind == "color": ca = first_value(a[0]).data
            if first_value(a[1]).kind == "color": cb = first_value(a[1]).data
            if len(a) >= 3 and first_value(a[2]).kind in ("int", "float"): rot = float(first_value(a[2]).data)
        return Value("ui_modifier", UIGradient(color_a=ca, color_b=cb, rotation=rot))

    def _ui_scale(a, n):
        s = 1.0
        if a:
            v = first_value(a[0])
            if v.kind in ("int", "float"): s = float(v.data)
            elif v.kind == "table" and (x := _tbl_get(v.data, "scale")).kind in ("int", "float"): s = float(x.data)
        return Value("ui_modifier", UIScale(scale=s))

    def _ui_aspect(a, n):
        r = 1.0
        if a:
            v = first_value(a[0])
            if v.kind in ("int", "float"): r = float(v.data)
            elif v.kind == "table" and (x := _tbl_get(v.data, "ratio")).kind in ("int", "float"): r = float(x.data)
        return Value("ui_modifier", UIAspectRatioConstraint(ratio=r))

    def _ui_list(a, n):
        direction, pad, ha, va = "vertical", 8.0, "left", "top"
        if a and (v := first_value(a[0])).kind == "table":
            if (x := _tbl_get(v.data, "direction")).kind == "string": direction = x.data
            if (x := _tbl_get(v.data, "padding")).kind in ("int", "float"): pad = float(x.data)
            if (x := _tbl_get(v.data, "horizontalAlign")).kind == "string": ha = x.data
            if (x := _tbl_get(v.data, "verticalAlign")).kind == "string": va = x.data
        return Value("ui_modifier", UIListLayout(direction=direction, padding=pad, horizontal_align=ha, vertical_align=va))

    def _ui_grid(a, n):
        cs, cp, cols = Vec2(64.0, 64.0), Vec2(8.0, 8.0), 0
        if a and (v := first_value(a[0])).kind == "table":
            if (x := _tbl_get(v.data, "cellSize")).kind == "vec2": cs = x.data
            if (x := _tbl_get(v.data, "cellPadding")).kind == "vec2": cp = x.data
            if (x := _tbl_get(v.data, "columns")).kind in ("int", "float"): cols = int(x.data)
        return Value("ui_modifier", UIGridLayout(cell_size=cs, cell_padding=cp, columns=cols))

    tbl.set(Value("string", "UICorner"), _fn("UICorner", _ui_corner))
    tbl.set(Value("string", "UIStroke"), _fn("UIStroke", _ui_stroke))
    tbl.set(Value("string", "UIShadow"), _fn("UIShadow", _ui_shadow))
    tbl.set(Value("string", "UIPadding"), _fn("UIPadding", _ui_padding))
    tbl.set(Value("string", "UIGradient"), _fn("UIGradient", _ui_gradient))
    tbl.set(Value("string", "UIScale"), _fn("UIScale", _ui_scale))
    tbl.set(Value("string", "UIAspectRatioConstraint"), _fn("UIAspectRatioConstraint", _ui_aspect))
    tbl.set(Value("string", "UIListLayout"), _fn("UIListLayout", _ui_list))
    tbl.set(Value("string", "UIGridLayout"), _fn("UIGridLayout", _ui_grid))

    # Particle Emitters
    tbl.set(Value("string", "ParticleEmitter2D"), _fn("ParticleEmitter2D", lambda a, n: Value("emitter2d", _build_emitter2d(a[0] if a else None, None, interp, n))))
    tbl.set(Value("string", "ParticleEmitter3D"), _fn("ParticleEmitter3D", lambda a, n: Value("emitter3d", _build_emitter3d(a[0] if a else None, None, interp, n))))

    # Skybox, Sound, Weld, Link
    tbl.set(Value("string", "Skybox"), _fn("Skybox", lambda a, n: Value("skybox", Skybox()) if not a else (NULL if (sb := _build_skybox_from_val(a[0], interp, n)) is None else Value("skybox", sb))))
    tbl.set(Value("string", "Sound"), _fn("Sound", lambda a, n: _create_sound(a, None, interp, n, auto_play=False)))
    tbl.set(Value("string", "playSound"), _fn("playSound", lambda a, n: _create_sound(a, None, interp, n, auto_play=True)))

    def _weld_fn(args, node):
        if len(args) < 2 or len(args) > 3: raise OlitinError("space3d.weld() expects (part0, part1, [options])", node.line, node.column, interp.filename)
        p0, p1 = first_value(args[0]), first_value(args[1])
        if p0.kind != "object3d" or p1.kind != "object3d": raise OlitinError("space3d.weld() requires two Object3D parts", node.line, node.column, interp.filename)
        off = rot_off = None
        if len(args) == 3 and first_value(args[2]).kind == "table":
            t = first_value(args[2]).data
            if (v := _tbl_get(t, "offset")).kind == "vec3": off = v.data
            if (v := _tbl_get(t, "rotOffset")).kind == "vec3": rot_off = v.data
        sc = p0.data.scene or p1.data.scene
        w = Weld(p0.data, p1.data, offset=off, rot_offset=rot_off, scene=sc)
        if sc is not None: sc.welds.append(w)
        return Value("weld", w)

    def _link_fn(args, node):
        if len(args) != 2: raise OlitinError("space3d.link() expects (partA, partB)", node.line, node.column, interp.filename)
        pa, pb = first_value(args[0]), first_value(args[1])
        if pa.kind != "object3d" or pb.kind != "object3d": raise OlitinError("space3d.link() requires two Object3D parts", node.line, node.column, interp.filename)
        sc = pa.data.scene or pb.data.scene
        lnk = MutualLink(pa.data, pb.data, scene=sc)
        if sc is not None: sc.links.append(lnk)
        return Value("link", lnk)

    tbl.set(Value("string", "weld"), _fn("weld", _weld_fn))
    tbl.set(Value("string", "link"), _fn("link", _link_fn))

    # Scene constructor
    def _scene_ctor(args, node):
        w, h, title, backend, fps, max_f = 800, 600, "Olitin space3d", "auto", 60, 0
        fs, resz, ckb, bfc = False, False, "Alt+F4", True
        icon_val = None

        def read_opts(t: Table):
            nonlocal w, h, title, backend, fps, max_f, fs, resz, ckb, bfc, icon_val
            if (v := _tbl_get(t, "width")).kind in ("int", "float"): w = int(v.data)
            if (v := _tbl_get(t, "height")).kind in ("int", "float"): h = int(v.data)
            if (v := _tbl_get(t, "title")).kind == "string": title = v.data
            if (v := _tbl_get(t, "backend")).kind == "string": backend = v.data
            if (v := _tbl_get(t, "fps")).kind in ("int", "float"): fps = int(v.data)
            if (v := _tbl_get(t, "maxFrames")).kind in ("int", "float"): max_f = int(v.data)
            if (v := _tbl_get(t, "fullscreen")).kind != "null": fs = is_truthy(v)
            if (v := _tbl_get(t, "resizable")).kind != "null": resz = is_truthy(v)
            if (v := _tbl_get(t, "closeKeybind")).kind == "string": ckb = v.data
            elif v.kind == "null":
                # Check if key was explicitly passed as null
                if any(k.kind == "string" and k.data == "closeKeybind" for k, _ in t.entries):
                    ckb = None
            if (v := _tbl_get(t, "icon")).kind != "null": icon_val = v
            if (v := _tbl_get(t, "backfaceCulling")).kind != "null": bfc = is_truthy(v)

        if len(args) == 1 and first_value(args[0]).kind == "table":
            read_opts(first_value(args[0]).data)
        else:
            if len(args) >= 1: w = int(_num_arg(args[0], "Scene width", interp, node))
            if len(args) >= 2: h = int(_num_arg(args[1], "Scene height", interp, node))
            if len(args) >= 3 and first_value(args[2]).kind == "string": title = first_value(args[2]).data
            if len(args) >= 4:
                a3 = first_value(args[3])
                if a3.kind == "string": backend = a3.data
                elif a3.kind == "table": read_opts(a3.data)

        sc = Scene3D(interp, width=w, height=h, title=title, backend=backend, target_fps=fps, max_frames=max_f, fullscreen=fs, resizable=resz, close_keybind=ckb, backface_culling=bfc)
        if icon_val is not None:
            _apply_scene_icon_val(sc, icon_val, interp, node)
        return Value("scene3d", sc)

    tbl.set(Value("string", "Scene"), _fn("Scene", _scene_ctor))
    tbl.set(Value("string", "backend"), _fn("backend", lambda a, n: Value("string", detect_best_backend())))
    return Value("table", tbl)


def resolve_space3d_member(stdlib, target: Value, member: str, node) -> Value | None:
    interp, kind = stdlib.interp, target.kind

    if kind == "vec3":
        v: Vec3 = target.data
        if member == "x": return Value("float", v.x)
        if member == "y": return Value("float", v.y)
        if member == "z": return Value("float", v.z)
        if member in ("length", "magnitude"): return Value("float", v.length)
        if member == "unit": return Value("vec3", v.normalize())
        if member == "normalize": return stdlib._fn_val("Vec3.normalize", lambda a, n: Value("vec3", v.normalize()))
        if member == "dot": return stdlib._fn_val("Vec3.dot", lambda a, n: Value("float", v.dot(first_value(a[0]).data)))
        if member == "cross": return stdlib._fn_val("Vec3.cross", lambda a, n: Value("vec3", v.cross(first_value(a[0]).data)))
        if member == "distance": return stdlib._fn_val("Vec3.distance", lambda a, n: Value("float", v.distance(first_value(a[0]).data)))
        if member == "lerp": return stdlib._fn_val("Vec3.lerp", lambda a, n: Value("vec3", v.lerp(first_value(a[0]).data, _num_arg(a[1], "alpha", interp, n))))
        return None

    if kind == "vec2":
        v2: Vec2 = target.data
        if member == "x": return Value("float", v2.x)
        if member == "y": return Value("float", v2.y)
        if member in ("length", "magnitude"): return Value("float", v2.length)
        if member == "unit": return Value("vec2", v2.normalize())
        if member == "normalize": return stdlib._fn_val("Vec2.normalize", lambda a, n: Value("vec2", v2.normalize()))
        if member == "dot": return stdlib._fn_val("Vec2.dot", lambda a, n: Value("float", v2.dot(first_value(a[0]).data)))
        if member == "distance": return stdlib._fn_val("Vec2.distance", lambda a, n: Value("float", v2.distance(first_value(a[0]).data)))
        if member == "lerp": return stdlib._fn_val("Vec2.lerp", lambda a, n: Value("vec2", v2.lerp(first_value(a[0]).data, _num_arg(a[1], "alpha", interp, n))))
        return None

    if kind == "mesh":
        m: Mesh = target.data
        if member == "name": return Value("string", m.name)
        if member == "vertexCount": return make_int(len(m.vertices))
        if member == "faceCount": return make_int(len(m.faces))
        if member == "hasSkeleton": return TRUE if m.skeleton is not None else FALSE
        if member == "hasTexture": return TRUE if m.default_texture is not None else FALSE
        if member == "texture": return NULL if m.default_texture is None else Value("texture", m.default_texture)
        if member == "bones":
            t = Table()
            if m.skeleton:
                for i, b in enumerate(m.skeleton.bones, 1): t.set(make_int(i), Value("string", b.name))
            return Value("table", t)
        if member == "animations":
            t = Table()
            if m.skeleton:
                for i, aname in enumerate(m.skeleton.clips.keys(), 1): t.set(make_int(i), Value("string", aname))
            return Value("table", t)
        return None

    if kind == "texture":
        tx: Texture = target.data
        if member == "width": return make_int(tx.width)
        if member == "height": return make_int(tx.height)
        if member == "path": return Value("string", tx.path)
        if isinstance(tx, AnimatedTexture):
            if member == "frame": return make_int(tx.frame)
            if member == "frameCount": return make_int(tx.frame_count)
            if member == "fps": return Value("float", tx.fps)
            if member == "loop": return TRUE if tx.loop else FALSE
            if member == "direction": return Value("string", tx.direction)
            if member == "isPlaying": return TRUE if tx.is_playing else FALSE
            if member == "play": return stdlib._fn_val("AnimatedTexture.play", lambda a, n: (tx.play(), VOID)[1])
            if member == "pause": return stdlib._fn_val("AnimatedTexture.pause", lambda a, n: (tx.pause(), VOID)[1])
            if member == "stop": return stdlib._fn_val("AnimatedTexture.stop", lambda a, n: (tx.stop(), VOID)[1])
            if member == "update": return stdlib._fn_val("AnimatedTexture.update", lambda a, n: (tx.update(_num_arg(a[0], "dt", interp, n)), VOID)[1])
        return None

    if kind == "skybox":
        sb: Skybox = target.data
        if member == "topColor": return Value("color", sb.top_color)
        if member == "bottomColor": return Value("color", sb.bottom_color)
        if member == "image": return NULL if sb.image is None else Value("texture", sb.image)
        if member == "hasFaces": return TRUE if sb.faces else FALSE
        return None

    if kind == "touch":
        ts: TouchState = target.data
        if member == "count": return make_int(ts.count)
        if member == "isTouching": return TRUE if ts.is_touching else FALSE
        if member == "enabled": return TRUE if ts.enabled else FALSE
        if member == "simulateWithMouse": return TRUE if ts.simulate_with_mouse else FALSE
        if member == "longPressTime": return Value("float", ts.long_press_time)
        if member == "doubleTapTime": return Value("float", ts.double_tap_time)
        if member == "fingers":
            ft = Table()
            for idx, tp in enumerate(ts.fingers.values(), start=1):
                row = Table()
                row.set(Value("string", "id"), make_int(tp.finger_id))
                row.set(Value("string", "position"), Value("vec2", tp.position))
                row.set(Value("string", "startPosition"), Value("vec2", tp.start_position))
                row.set(Value("string", "delta"), Value("vec2", tp.delta))
                row.set(Value("string", "duration"), Value("float", tp.duration))
                row.set(Value("string", "overUI"), TRUE if tp.over_ui else FALSE)
                ft.set(make_int(idx), Value("table", row))
            return Value("table", ft)
        if member == "recordDown":
            def _tdown(a, n):
                if len(a) < 2: raise stdlib._err("touch.recordDown() expects (fingerId, pos) or (fingerId, x, y)", n)
                fid = int(_num_arg(a[0], "fingerId", interp, n))
                v1 = first_value(a[1])
                if v1.kind == "vec2": ts.record_down(fid, v1.data.x, v1.data.y)
                else: ts.record_down(fid, _num_arg(a[1], "x", interp, n), _num_arg(a[2], "y", interp, n))
                return VOID
            return stdlib._fn_val("Touch.recordDown", _tdown)
        if member == "recordMove":
            def _tmove(a, n):
                if len(a) < 2: raise stdlib._err("touch.recordMove() expects (fingerId, pos) or (fingerId, x, y)", n)
                fid = int(_num_arg(a[0], "fingerId", interp, n))
                v1 = first_value(a[1])
                if v1.kind == "vec2": ts.record_move(fid, v1.data.x, v1.data.y)
                else: ts.record_move(fid, _num_arg(a[1], "x", interp, n), _num_arg(a[2], "y", interp, n))
                return VOID
            return stdlib._fn_val("Touch.recordMove", _tmove)
        if member == "recordUp":
            def _tup(a, n):
                if not a: raise stdlib._err("touch.recordUp() expects (fingerId [, pos])", n)
                fid = int(_num_arg(a[0], "fingerId", interp, n))
                if len(a) >= 2:
                    v1 = first_value(a[1])
                    if v1.kind == "vec2": ts.record_up(fid, v1.data.x, v1.data.y)
                    elif len(a) >= 3: ts.record_up(fid, _num_arg(a[1], "x", interp, n), _num_arg(a[2], "y", interp, n))
                    else: ts.record_up(fid)
                else:
                    ts.record_up(fid)
                return VOID
            return stdlib._fn_val("Touch.recordUp", _tup)
        return None

    if kind == "mouse":
        ms: MouseState = target.data
        if member == "position": return Value("vec2", ms.position)
        if member == "delta": return Value("vec2", ms.delta)
        if member == "wheel": return Value("float", ms.wheel)
        if member == "behavior": return Value("string", ms.behavior)
        if member == "visible": return TRUE if ms.visible else FALSE
        if member == "cursor": return Value("string", ms.cursor)
        if member == "isOverUI": return TRUE if ms.is_over_ui else FALSE
        if member == "isDown": return stdlib._fn_val("Mouse.isDown", lambda a, n: TRUE if ms.is_down(first_value(a[0]).data if a else "left") else FALSE)
        if member == "wasPressed": return stdlib._fn_val("Mouse.wasPressed", lambda a, n: TRUE if ms.was_pressed(first_value(a[0]).data if a else "left") else FALSE)
        if member == "wasReleased": return stdlib._fn_val("Mouse.wasReleased", lambda a, n: TRUE if ms.was_released(first_value(a[0]).data if a else "left") else FALSE)
        if member == "setPosition": return stdlib._fn_val("Mouse.setPosition", lambda a, n: (ms.set_position(first_value(a[0]).data), VOID)[1])
        if member == "setCursor": return stdlib._fn_val("Mouse.setCursor", lambda a, n: (ms.set_cursor(first_value(a[0]).data), VOID)[1])
        if member == "raycast":
            def _mrc(a, n):
                md = _num_arg(a[0], "maxDistance", interp, n) if a else 500.0
                return _raycast_dict_to_table(ms.raycast(max_distance=md))
            return stdlib._fn_val("Mouse.raycast", _mrc)
        return None

    if kind == "gui":
        gm: GUIManager = target.data
        _ADDERS = {
            "addFrame": "Frame",
            "addLabel": "TextLabel",
            "addButton": "TextButton",
            "addImage": "ImageLabel",
            "addImageButton": "ImageButton",
            "addProgressBar": "ProgressBar",
            "addTextBox": "TextBox",
            "addScrollingFrame": "ScrollingFrame",
            "addBillboard": "BillboardGui",
        }
        if member in _ADDERS:
            wkind = _ADDERS[member]
            return stdlib._fn_val(f"GUI.{member}", lambda a, n, wk=wkind: Value("ui_element", gm.add_root(_build_ui_element(wk, a[0] if a else None, gm.scene, interp, n))))
        if member == "add":
            def _g_add(a, n):
                v = first_value(a[0])
                if v.kind == "ui_element": return Value("ui_element", gm.add_root(v.data))
                if v.kind in ("emitter2d", "emitter3d"):
                    gm.scene.add_emitter(v.data); return v
                raise stdlib._err("gui.add() expects a UIElement or ParticleEmitter", n)
            return stdlib._fn_val("GUI.add", _g_add)
        if member == "destroy":
            from olitin.runtime_services import destroy_olitin_value
            return stdlib._fn_val("UIElement.destroy", lambda a, n: (destroy_olitin_value(target, interp=interp), VOID)[1])
        if member == "addTag":
            return stdlib._fn_val("UIElement.addTag", lambda a, n: TRUE if stdlib._get_tagger().add(target, stdlib._str(a[0], "addTag()", n), interp=interp, node=n) else FALSE)
        if member == "removeTag":
            return stdlib._fn_val("UIElement.removeTag", lambda a, n: TRUE if stdlib._get_tagger().remove(target, stdlib._str(a[0], "removeTag()", n), interp=interp, node=n) else FALSE)
        if member == "hasTag":
            return stdlib._fn_val("UIElement.hasTag", lambda a, n: TRUE if stdlib._get_tagger().has(target, stdlib._str(a[0], "hasTag()", n)) else FALSE)
        if member == "getTags":
            def _ugt(a, n):
                rt = Table()
                for idx, tg in enumerate(stdlib._get_tagger().get_tags(target), start=1):
                    rt.set(make_int(idx), Value("string", tg))
                return Value("table", rt)
            return stdlib._fn_val("UIElement.getTags", _ugt)
        if member == "remove": return stdlib._fn_val("GUI.remove", lambda a, n: (gm.remove(first_value(a[0]).data), VOID)[1])
        if member == "clear": return stdlib._fn_val("GUI.clear", lambda a, n: (gm.clear(), VOID)[1])
        if member == "count": return make_int(len(gm.roots))
        return None

    if kind == "ui_element":
        el: UIElement = target.data
        if member == "kind": return Value("string", el.kind)
        if member == "name": return Value("string", el.name)
        if member == "position": return Value("vec2", el.position)
        if member == "size": return Value("vec2", el.size)
        if member == "anchor": return Value("string", el.anchor)
        if member == "color": return Value("color", el.color)
        if member == "transparency": return Value("float", el.transparency)
        if member == "visible": return TRUE if el.visible else FALSE
        if member in ("render", "focus"): return TRUE if el.render else FALSE
        if member == "zIndex": return make_int(el.z_index)
        if member == "rotation": return Value("float", el.rotation)
        if member == "text": return Value("string", el.text)
        if member == "fontSize": return make_int(el.font_size)
        if member == "textColor": return Value("color", el.text_color)
        if member == "align": return Value("string", el.align)
        if member == "bold": return TRUE if el.bold else FALSE
        if member == "image": return NULL if el.image is None else Value("texture", el.image)
        if member == "value": return Value("float", el.value)
        if member == "maxValue": return Value("float", el.max_value)
        if member == "fillColor": return Value("color", el.fill_color)
        if member == "bgColor": return Value("color", el.bg_color)
        if member == "showText": return TRUE if el.show_text else FALSE
        if member == "placeholder": return Value("string", el.placeholder)
        if member == "focused": return TRUE if el.focused else FALSE
        if member == "scrollY": return Value("float", el.scroll_y)
        if member == "maxScroll": return Value("float", el.max_scroll)
        if member == "studsOffset": return Value("vec3", el.studs_offset)
        if member == "absPosition": return Value("vec2", Vec2(el.abs_rect[0], el.abs_rect[1]))
        if member == "absSize": return Value("vec2", Vec2(el.abs_rect[2], el.abs_rect[3]))
        if member == "children":
            t = Table()
            for i, ch in enumerate(el.children, 1): t.set(make_int(i), Value("ui_element", ch))
            return Value("table", t)
        if member == "add":
            def _u_add(a, n):
                v = first_value(a[0])
                if v.kind in ("ui_element", "ui_modifier", "emitter2d", "emitter3d"):
                    el.add(v.data)
                    return v
                raise stdlib._err("UIElement.add() expects a UIElement, UI modifier, or ParticleEmitter", n)
            return stdlib._fn_val("UIElement.add", _u_add)
        if member == "remove": return stdlib._fn_val("UIElement.remove", lambda a, n: (el.remove(first_value(a[0]).data), VOID)[1])
        return None

    if kind == "ui_modifier":
        mod = target.data
        if isinstance(mod, UICorner) and member == "radius": return Value("float", mod.radius)
        if isinstance(mod, UIStroke):
            if member == "color": return Value("color", mod.color)
            if member == "thickness": return Value("float", mod.thickness)
            if member == "transparency": return Value("float", mod.transparency)
        if isinstance(mod, UIShadow):
            if member == "color": return Value("color", mod.color)
            if member == "offset": return Value("vec2", mod.offset)
            if member == "transparency": return Value("float", mod.transparency)
            if member == "blur": return Value("float", mod.blur)
        if isinstance(mod, UIPadding):
            if member in ("top", "bottom", "left", "right"): return Value("float", getattr(mod, member))
        if isinstance(mod, UIGradient):
            if member == "colorA": return Value("color", mod.color_a)
            if member == "colorB": return Value("color", mod.color_b)
            if member == "rotation": return Value("float", mod.rotation)
        if isinstance(mod, UIScale) and member == "scale": return Value("float", mod.scale)
        if isinstance(mod, UIAspectRatioConstraint) and member == "ratio": return Value("float", mod.ratio)
        if isinstance(mod, UIListLayout):
            if member == "direction": return Value("string", mod.direction)
            if member == "padding": return Value("float", mod.padding)
            if member == "horizontalAlign": return Value("string", mod.horizontal_align)
            if member == "verticalAlign": return Value("string", mod.vertical_align)
        if isinstance(mod, UIGridLayout):
            if member == "cellSize": return Value("vec2", mod.cell_size)
            if member == "cellPadding": return Value("vec2", mod.cell_padding)
            if member == "columns": return make_int(mod.columns)
        return None

    if kind in ("emitter2d", "emitter3d"):
        em = target.data
        if member == "enabled": return TRUE if em.enabled else FALSE
        if member in ("render", "focus"): return TRUE if em.render else FALSE
        if member == "rate": return Value("float", em.rate)
        if member == "lifetime": return Value("float", em.lifetime)
        if member == "speed": return Value("float", em.speed)
        if member == "spread": return Value("float", em.spread)
        if member == "sizeStart": return Value("float", em.size_start)
        if member == "sizeEnd": return Value("float", em.size_end)
        if member == "colorStart": return Value("color", em.color_start)
        if member == "colorEnd": return Value("color", em.color_end)
        if member == "gravityScale": return Value("float", em.gravity_scale)
        if member in ("lockedToObject", "lockedToPart"): return TRUE if em.locked_to_object else FALSE
        if member == "maxParticles": return make_int(em.max_particles)
        if member == "cullDistance": return Value("float", em.cull_distance)
        if member == "particleCount": return make_int(em.particle_count)
        if member == "isUIMode": return TRUE if em.is_ui_mode else FALSE
        if member == "emit": return stdlib._fn_val("Emitter.emit", lambda a, n: (em.emit(int(_num_arg(a[0], "count", interp, n)) if a else 1), VOID)[1])
        if member == "clear": return stdlib._fn_val("Emitter.clear", lambda a, n: (em.clear(), VOID)[1])
        return None

    if kind == "camera3d":
        cam: Camera3D = target.data
        if member == "position": return Value("vec3", cam.position)
        if member == "rotation": return Value("vec3", cam.rotation)
        if member == "fov": return Value("float", cam.fov)
        if member == "near": return Value("float", cam.near)
        if member == "far": return Value("float", cam.far)
        if member == "lookVector": return Value("vec3", cam.look_vector)
        if member == "rightVector": return Value("vec3", cam.right_vector)
        if member == "upVector": return Value("vec3", cam.up_vector)
        if member == "lookAt":
            return stdlib._fn_val("Camera.lookAt", lambda a, n: (cam.look_at(first_value(a[0]).data.position if first_value(a[0]).kind == "object3d" else first_value(a[0]).data), VOID)[1])
        if member == "isVisible":
            def _cisv(a, n):
                md = _num_arg(a[1], "maxDistance", interp, n) if len(a) >= 2 else None
                return TRUE if cam.is_visible(first_value(a[0]).data, max_distance=md) else FALSE
            return stdlib._fn_val("Camera.isVisible", _cisv)
        if member == "getVisibleObjects":
            def _cgvo(a, n):
                md = _num_arg(a[0], "maxDistance", interp, n) if a else None
                t = Table()
                for i, o in enumerate(cam.get_visible_objects(max_distance=md), 1):
                    t.set(make_int(i), Value("object3d", o))
                return Value("table", t)
            return stdlib._fn_val("Camera.getVisibleObjects", _cgvo)
        return None

    if kind == "object3d":
        obj: Object3D = target.data
        if member == "name": return Value("string", obj.name)
        if member == "position": return Value("vec3", obj.position)
        if member == "rotation": return Value("vec3", obj.rotation)
        if member == "scale": return Value("vec3", obj.scale)
        if member == "lookVector": return Value("vec3", obj.look_vector)
        if member == "rightVector": return Value("vec3", obj.right_vector)
        if member == "upVector": return Value("vec3", obj.up_vector)
        if member == "color": return Value("color", obj.color)
        if member == "material": return Value("string", obj.material)
        if member == "texture": return NULL if obj.texture is None else Value("texture", obj.texture)
        if member == "textureScale": return Value("vec2", obj.texture_scale)
        if member == "textureOffset": return Value("vec2", obj.texture_offset)
        if member == "reflectance": return Value("float", obj.effective_reflectance)
        if member == "transparency": return Value("float", obj.transparency)
        if member == "lightRange": return Value("float", obj.light_range)
        if member == "lightIntensity": return Value("float", obj.light_intensity)
        if member == "anchored": return TRUE if obj.anchored else FALSE
        if member == "mass": return Value("float", obj.mass)
        if member == "effectiveMass": return Value("float", obj.effective_mass)
        if member == "massless": return TRUE if obj.massless else FALSE
        if member in ("materialAffectsMass", "materialEffectsMass"):
            val_b = obj.material_affects_mass if obj.material_affects_mass is not None else (obj.scene.material_affects_mass if obj.scene else False)
            return TRUE if val_b else FALSE
        if member == "gravityScale": return Value("float", obj.gravity_scale)
        if member == "canCollide": return TRUE if obj.can_collide else FALSE
        if member == "restitution": return Value("float", obj.restitution)
        if member == "friction": return Value("float", obj.friction)
        if member == "velocity": return Value("vec3", obj.velocity)
        if member == "angularVelocity": return Value("vec3", obj.angular_velocity)
        if member == "visible": return TRUE if obj.visible else FALSE
        if member in ("render", "focus"): return TRUE if obj.render else FALSE
        if member == "unfocusOnHide": return TRUE if obj.unfocus_on_hide else FALSE
        if member == "doubleSided": return TRUE if obj.double_sided else FALSE
        if member == "destroy":
            from olitin.runtime_services import destroy_olitin_value
            return stdlib._fn_val("Object3D.destroy", lambda a, n: (destroy_olitin_value(target, interp=interp), VOID)[1])
        if member == "addTag":
            return stdlib._fn_val("Object3D.addTag", lambda a, n: TRUE if stdlib._get_tagger().add(target, stdlib._str(a[0], "addTag()", n), interp=interp, node=n) else FALSE)
        if member == "removeTag":
            return stdlib._fn_val("Object3D.removeTag", lambda a, n: TRUE if stdlib._get_tagger().remove(target, stdlib._str(a[0], "removeTag()", n), interp=interp, node=n) else FALSE)
        if member == "hasTag":
            return stdlib._fn_val("Object3D.hasTag", lambda a, n: TRUE if stdlib._get_tagger().has(target, stdlib._str(a[0], "hasTag()", n)) else FALSE)
        if member == "getTags":
            def _ogt(a, n):
                rt = Table()
                for idx, tg in enumerate(stdlib._get_tagger().get_tags(target), start=1):
                    rt.set(make_int(idx), Value("string", tg))
                return Value("table", rt)
            return stdlib._fn_val("Object3D.getTags", _ogt)
        if member == "mesh": return Value("mesh", obj.mesh)
        if member == "bones":
            t = Table()
            if obj.skeleton:
                for i, b in enumerate(obj.skeleton.bones, 1): t.set(make_int(i), Value("bone", b))
            return Value("table", t)
        if member == "animations":
            t = Table()
            if obj.skeleton:
                for i, aname in enumerate(obj.skeleton.clips.keys(), 1): t.set(make_int(i), Value("string", aname))
            return Value("table", t)
        if member == "intersects":
            return stdlib._fn_val("Object3D.intersects", lambda a, n: TRUE if obj.intersects(first_value(a[0]).data) else FALSE)
        if member == "add":
            def _oadd(a, n):
                v = first_value(a[0])
                if v.kind in ("emitter2d", "emitter3d"):
                    obj.add_emitter(v.data); return v
                raise stdlib._err("Object3D.add() expects a ParticleEmitter2D or ParticleEmitter3D", n)
            return stdlib._fn_val("Object3D.add", _oadd)
        if member == "lookAt":
            return stdlib._fn_val("Object3D.lookAt", lambda a, n: (obj.look_at(first_value(a[0]).data.position if first_value(a[0]).kind == "object3d" else first_value(a[0]).data), VOID)[1])
        if member == "applyForce": return stdlib._fn_val("Object3D.applyForce", lambda a, n: (obj.apply_force(first_value(a[0]).data), VOID)[1])
        if member == "applyImpulse": return stdlib._fn_val("Object3D.applyImpulse", lambda a, n: (obj.apply_impulse(first_value(a[0]).data), VOID)[1])
        if member == "weldTo":
            def _wt(a, n):
                other = first_value(a[0]).data
                off = rot_off = None
                if len(a) >= 2 and first_value(a[1]).kind == "table":
                    t = first_value(a[1]).data
                    if (v := _tbl_get(t, "offset")).kind == "vec3": off = v.data
                    if (v := _tbl_get(t, "rotOffset")).kind == "vec3": rot_off = v.data
                sc = obj.scene or other.scene
                w = Weld(obj, other, offset=off, rot_offset=rot_off, scene=sc)
                if sc is not None: sc.welds.append(w)
                return Value("weld", w)
            return stdlib._fn_val("Object3D.weldTo", _wt)
        if member == "linkWith":
            def _lw(a, n):
                other = first_value(a[0]).data
                sc = obj.scene or other.scene
                lnk = MutualLink(obj, other, scene=sc)
                if sc is not None: sc.links.append(lnk)
                return Value("link", lnk)
            return stdlib._fn_val("Object3D.linkWith", _lw)
        if member == "getBone":
            return stdlib._fn_val("Object3D.getBone", lambda a, n: NULL if obj.skeleton is None or (b := obj.skeleton.find_bone(first_value(a[0]).data)) is None else Value("bone", b))
        if member == "setBoneRotation":
            def _sbr(a, n):
                try: obj.set_bone_rotation(first_value(a[0]).data, first_value(a[1]).data)
                except ValueError as err: raise stdlib._err(str(err), n)
                return VOID
            return stdlib._fn_val("Object3D.setBoneRotation", _sbr)
        if member == "playAnimation":
            def _pa(a, n):
                cname = first_value(a[0]).data if len(a) >= 1 and first_value(a[0]).kind == "string" else None
                loop, speed = True, 1.0
                opt = first_value(a[1]) if len(a) >= 2 else (first_value(a[0]) if len(a) == 1 and first_value(a[0]).kind == "table" else NULL)
                if opt.kind == "table":
                    if (v := _tbl_get(opt.data, "loop")).kind != "null": loop = is_truthy(v)
                    if (v := _tbl_get(opt.data, "speed")).kind in ("int", "float"): speed = float(v.data)
                try: obj.play_animation(cname, loop=loop, speed=speed)
                except ValueError as err: raise stdlib._err(str(err), n)
                return VOID
            return stdlib._fn_val("Object3D.playAnimation", _pa)
        if member == "pauseAnimation": return stdlib._fn_val("Object3D.pauseAnimation", lambda a, n: (obj.pause_animation(), VOID)[1])
        if member == "stopAnimation": return stdlib._fn_val("Object3D.stopAnimation", lambda a, n: (obj.stop_animation(), VOID)[1])
        return None

    if kind == "bone":
        b: Bone = target.data
        if member == "name": return Value("string", b.name)
        if member == "position": return Value("vec3", b.position)
        if member == "rotation": return Value("vec3", b.rotation)
        if member == "scale": return Value("vec3", b.scale)
        return None

    if kind == "weld":
        w: Weld = target.data
        if member == "part0": return Value("object3d", w.part0)
        if member == "part1": return Value("object3d", w.part1)
        if member == "offset": return Value("vec3", w.offset)
        if member == "rotOffset": return Value("vec3", w.rot_offset)
        if member == "enabled": return TRUE if w.enabled else FALSE
        if member == "destroy": return stdlib._fn_val("Weld.destroy", lambda a, n: (w.destroy(), VOID)[1])
        return None

    if kind == "link":
        lnk: MutualLink = target.data
        if member == "partA": return Value("object3d", lnk.part_a)
        if member == "partB": return Value("object3d", lnk.part_b)
        if member == "enabled": return TRUE if lnk.enabled else FALSE
        if member == "destroy": return stdlib._fn_val("Link.destroy", lambda a, n: (lnk.destroy(), VOID)[1])
        return None

    if kind == "sound":
        snd: SoundHandle = target.data
        if member == "play":
            def _sp(a, n):
                try: snd.play()
                except FileNotFoundError as err: raise stdlib._err(str(err), n)
                return VOID
            return stdlib._fn_val("Sound.play", _sp)
        if member == "pause": return stdlib._fn_val("Sound.pause", lambda a, n: (snd.pause(), VOID)[1])
        if member == "resume": return stdlib._fn_val("Sound.resume", lambda a, n: (snd.resume(), VOID)[1])
        if member == "stop": return stdlib._fn_val("Sound.stop", lambda a, n: (snd.stop(), VOID)[1])
        if member == "update": return stdlib._fn_val("Sound.update", lambda a, n: (snd.update_spatial(), VOID)[1])
        if member == "volume": return Value("float", snd.volume)
        if member == "effectiveVolume": return Value("float", snd.effective_volume)
        if member == "pan": return Value("float", snd.pan)
        if member == "leftGain": return Value("float", snd.left_gain)
        if member == "rightGain": return Value("float", snd.right_gain)
        if member == "loop": return TRUE if snd.loop else FALSE
        if member == "isPlaying": return TRUE if snd.is_playing else FALSE
        if member == "position": return NULL if snd.position is None else Value("vec3" if isinstance(snd.position, Vec3) else "vec2", snd.position)
        return None

    if kind == "scene3d":
        sc: Scene3D = target.data
        if member == "camera": return Value("camera3d", sc.camera)
        if member == "mouse": return Value("mouse", sc.mouse)
        if member == "touch": return Value("touch", sc.touch)
        if member == "backfaceCulling": return TRUE if sc.backface_culling else FALSE
        if member == "objects":
            ot = Table()
            for idx, ob in enumerate(sc.objects, start=1):
                ot.set(make_int(idx), Value("object3d", ob))
            return Value("table", ot)
        if member == "gui": return Value("gui", sc.gui)
        if member == "width": return make_int(sc.width)
        if member == "height": return make_int(sc.height)
        if member == "title": return Value("string", sc.title)
        if member == "fps": return Value("float", sc.fps)
        if member == "fullscreen": return TRUE if sc.fullscreen else FALSE
        if member == "resizable": return TRUE if sc.resizable else FALSE
        if member == "maximized": return TRUE if sc.maximized else FALSE
        if member == "setResolution":
            def _sres(a, n):
                if len(a) < 2:
                    raise stdlib._err("scene.setResolution() expects (width, height)", n)
                nw = max(320, int(_num_arg(a[0], "width", interp, n)))
                nh = max(200, int(_num_arg(a[1], "height", interp, n)))
                sc.fullscreen = False
                sc.maximized = False
                sc._pending_maximized = False
                sc._windowed_size = (nw, nh)
                sc._pending_resize = (nw, nh)
                sc.width, sc.height = nw, nh
                return VOID
            return stdlib._fn_val("Scene.setResolution", _sres)
        if member == "maximize":
            def _smax(a, n):
                sc.fullscreen = False
                sc.maximized = True
                sc._pending_maximized = True
                return VOID
            return stdlib._fn_val("Scene.maximize", _smax)
        if member == "restore":
            def _srest(a, n):
                sc.fullscreen = False
                sc.maximized = False
                sc._pending_maximized = False
                sc._pending_resize = sc._windowed_size
                return VOID
            return stdlib._fn_val("Scene.restore", _srest)
        if member == "closeKeybind": return NULL if sc.close_keybind is None else Value("string", sc.close_keybind)
        if member == "icon":
            if sc.icon_texture is not None: return Value("texture", sc.icon_texture)
            return Value("string", sc.icon_path) if sc.icon_path else Value("string", "default")
        if member == "backend": return Value("string", sc.active_backend)
        if member == "gravityEnabled": return TRUE if sc.gravity_enabled else FALSE
        if member == "gravity": return Value("vec3", sc.gravity)
        if member == "floorY": return NULL if sc.floor_y is None else Value("float", sc.floor_y)
        if member in ("materialAffectsMass", "materialEffectsMass"): return TRUE if sc.material_affects_mass else FALSE
        if member == "skybox": return NULL if sc.skybox is None else Value("skybox", sc.skybox)
        if member == "bgColor": return Value("color", sc.bg_color)
        if member == "ambientLight": return Value("float", sc.ambient_light)
        if member == "sunDirection": return Value("vec3", sc.sun_direction)
        if member == "wireframe": return TRUE if sc.wireframe else FALSE
        if member == "fogEnabled": return TRUE if sc.fog_enabled else FALSE
        if member == "fogColor": return Value("color", sc.fog_color)
        if member == "fogStart": return Value("float", sc.fog_start)
        if member == "fogEnd": return Value("float", sc.fog_end)
        if member == "objectCount": return make_int(len(sc.objects))
        if member == "add":
            def _s_add(a, n):
                first = first_value(a[0])
                if first.kind == "object3d": sc.add_object(first.data); return first
                if first.kind in ("emitter2d", "emitter3d"): sc.add_emitter(first.data); return first
                if first.kind == "ui_element": sc.gui.add_root(first.data); return first
                if first.kind != "mesh": raise stdlib._err("scene.add() expects a Mesh, Object3D, UIElement, or ParticleEmitter", n)
                obj = _build_object_from_opts(first.data, a[1] if len(a) >= 2 else None, sc, interp, n)
                sc.add_object(obj)
                return Value("object3d", obj)
            return stdlib._fn_val("Scene.add", _s_add)
        if member == "remove": return stdlib._fn_val("Scene.remove", lambda a, n: (sc.remove_object(first_value(a[0]).data), VOID)[1])
        if member == "weld":
            def _sw(a, n):
                p0, p1 = first_value(a[0]), first_value(a[1])
                off = rot_off = None
                if len(a) >= 3 and first_value(a[2]).kind == "table":
                    t = first_value(a[2]).data
                    if (v := _tbl_get(t, "offset")).kind == "vec3": off = v.data
                    if (v := _tbl_get(t, "rotOffset")).kind == "vec3": rot_off = v.data
                w = Weld(p0.data, p1.data, offset=off, rot_offset=rot_off, scene=sc)
                sc.welds.append(w)
                return Value("weld", w)
            return stdlib._fn_val("Scene.weld", _sw)
        if member == "link":
            def _sl(a, n):
                lnk = MutualLink(first_value(a[0]).data, first_value(a[1]).data, scene=sc)
                sc.links.append(lnk)
                return Value("link", lnk)
            return stdlib._fn_val("Scene.link", _sl)
        if member == "raycast":
            def _src(a, n):
                if len(a) < 2 or first_value(a[0]).kind != "vec3" or first_value(a[1]).kind != "vec3":
                    raise stdlib._err("scene.raycast() expects (originVec3, dirVec3, [maxDistance])", n)
                md = _num_arg(a[2], "maxDistance", interp, n) if len(a) >= 3 else 500.0
                return _raycast_dict_to_table(raycast_scene(sc, first_value(a[0]).data, first_value(a[1]).data, max_distance=md))
            return stdlib._fn_val("Scene.raycast", _src)
        if member == "getCollisions":
            def _sgc(a, n):
                target_o = first_value(a[0]).data
                t = Table()
                idx = 1
                for o in sc.objects:
                    if o is not target_o and target_o.intersects(o):
                        t.set(make_int(idx), Value("object3d", o))
                        idx += 1
                return Value("table", t)
            return stdlib._fn_val("Scene.getCollisions", _sgc)
        if member == "setSkybox": return stdlib._fn_val("Scene.setSkybox", lambda a, n: (setattr(sc, "skybox", _build_skybox_from_val(a[0], interp, n)), VOID)[1])
        if member == "setIcon": return stdlib._fn_val("Scene.setIcon", lambda a, n: (_apply_scene_icon_val(sc, a[0] if a else NULL, interp, n), VOID)[1])
        if member == "playSound": return stdlib._fn_val("Scene.playSound", lambda a, n: _create_sound(a, sc, interp, n, auto_play=True))
        if member == "createSound": return stdlib._fn_val("Scene.createSound", lambda a, n: _create_sound(a, sc, interp, n, auto_play=False))
        if member == "isKeyDown": return stdlib._fn_val("Scene.isKeyDown", lambda a, n: TRUE if normalize_key_name(first_value(a[0]).data) in sc._keys_down else FALSE)
        if member == "wasKeyPressed": return stdlib._fn_val("Scene.wasKeyPressed", lambda a, n: TRUE if normalize_key_name(first_value(a[0]).data) in sc._keys_pressed else FALSE)
        if member == "wasKeyReleased": return stdlib._fn_val("Scene.wasKeyReleased", lambda a, n: TRUE if normalize_key_name(first_value(a[0]).data) in sc._keys_released else FALSE)
        if member == "step": return stdlib._fn_val("Scene.step", lambda a, n: (step_scene_physics(sc, _num_arg(a[0], "dt", interp, n) if a else (1.0/60.0)), VOID)[1])
        if member == "renderText": return stdlib._fn_val("Scene.renderText", lambda a, n: Value("string", render_terminal_frame(sc, int(_num_arg(a[0], "cols", interp, n)) if a else 64, int(_num_arg(a[1], "rows", interp, n)) if len(a) >= 2 else 28)))
        if member == "saveFrame": return stdlib._fn_val("Scene.saveFrame", lambda a, n: (save_frame_png(sc, first_value(a[0]).data, int(_num_arg(a[1], "w", interp, n)) if len(a) >= 2 else None, int(_num_arg(a[2], "h", interp, n)) if len(a) >= 3 else None), VOID)[1])
        if member == "stop": return stdlib._fn_val("Scene.stop", lambda a, n: (setattr(sc, "running", False), VOID)[1])
        if member == "run":
            def _run(a, n):
                cb = first_value(a[0]) if a else NULL
                sc.running = True
                run_scene_loop(sc, (lambda dt_v: interp.call_value(cb, [Value("float", dt_v)], n)) if cb.kind not in ("null", "void") else None)
                return VOID
            return stdlib._fn_val("Scene.run", _run)
        return None
    return None


def assign_space3d_member(interp, container: Value, member: str, op: str, rhs: Value, stmt, target) -> bool:
    kind = container.kind
    if kind not in WRITABLE_SPACE3D_KINDS:
        return False
    if op != "=":
        cur = resolve_space3d_member(interp.stdlib, container, member, target)
        if cur is None:
            raise OlitinError(f"{kind} has no writable property '.{member}'", target.line, target.column, interp.filename)
        if op == "??=":
            if cur.kind not in ("null", "void"): return True
            new_val = rhs
        else:
            new_val = interp._apply_compound(op, cur, rhs, stmt)
    else:
        new_val = rhs

    if kind == "touch":
        ts: TouchState = container.data
        if member == "enabled": ts.enabled = is_truthy(new_val)
        elif member == "simulateWithMouse": ts.simulate_with_mouse = is_truthy(new_val)
        elif member == "longPressTime" and new_val.kind in ("int", "float"): ts.long_press_time = max(0.05, float(new_val.data))
        elif member == "doubleTapTime" and new_val.kind in ("int", "float"): ts.double_tap_time = max(0.05, float(new_val.data))
        elif member == "onTouchDown": ts.on_touch_down = new_val
        elif member == "onTouchMove": ts.on_touch_move = new_val
        elif member == "onTouchUp": ts.on_touch_up = new_val
        elif member == "onTap": ts.on_tap = new_val
        elif member == "onDoubleTap": ts.on_double_tap = new_val
        elif member == "onLongPress": ts.on_long_press = new_val
        elif member == "onDrag": ts.on_drag = new_val
        elif member == "onPinch": ts.on_pinch = new_val
        elif member == "onTwoFingerDrag": ts.on_two_finger_drag = new_val
        else: raise OlitinError(f"cannot assign '.{member}' on Touch", target.line, target.column, interp.filename)
        return True

    if kind == "mouse":
        ms: MouseState = container.data
        if member == "behavior" and new_val.kind == "string":
            try: ms.behavior = new_val.data
            except ValueError as err: raise OlitinError(str(err), target.line, target.column, interp.filename)
        elif member == "visible": ms.visible = is_truthy(new_val)
        elif member == "position" and new_val.kind == "vec2": ms.set_position(new_val.data)
        elif member == "cursor" and new_val.kind == "string": ms.set_cursor(new_val.data)
        else: raise OlitinError(f"cannot assign '.{member}' on Mouse", target.line, target.column, interp.filename)
        return True

    if kind == "texture" and isinstance(container.data, AnimatedTexture):
        tx: AnimatedTexture = container.data
        if member == "frame" and new_val.kind in ("int", "float"): tx.frame = int(new_val.data)
        elif member == "fps" and new_val.kind in ("int", "float"): tx.fps = max(0.01, float(new_val.data))
        elif member == "loop": tx.loop = is_truthy(new_val)
        else: raise OlitinError(f"cannot assign '.{member}' on AnimatedTexture", target.line, target.column, interp.filename)
        return True

    if kind == "ui_element":
        el: UIElement = container.data
        if member == "name" and new_val.kind == "string": el.name = new_val.data
        elif member == "position" and new_val.kind == "vec2": el.position = new_val.data
        elif member == "size" and new_val.kind == "vec2": el.size = new_val.data
        elif member == "anchor" and new_val.kind == "string": el.anchor = new_val.data
        elif member == "color" and new_val.kind == "color": el.color = new_val.data
        elif member == "transparency" and new_val.kind in ("int", "float"): el.transparency = max(0.0, min(1.0, float(new_val.data)))
        elif member == "visible": el.visible = is_truthy(new_val)
        elif member in ("render", "focus"): el.render = is_truthy(new_val)
        elif member == "zIndex" and new_val.kind in ("int", "float"): el.z_index = int(new_val.data)
        elif member == "rotation" and new_val.kind in ("int", "float"): el.rotation = float(new_val.data)
        elif member == "text" and new_val.kind == "string": el.text = new_val.data
        elif member == "fontSize" and new_val.kind in ("int", "float"): el.font_size = max(8, int(new_val.data))
        elif member == "textColor" and new_val.kind == "color": el.text_color = new_val.data
        elif member == "align" and new_val.kind == "string": el.align = new_val.data
        elif member == "bold": el.bold = is_truthy(new_val)
        elif member == "hoverColor" and new_val.kind == "color": el.hover_color = new_val.data
        elif member == "pressedColor" and new_val.kind == "color": el.pressed_color = new_val.data
        elif member == "onClick": el.on_click = new_val
        elif member == "onHover": el.on_hover = new_val
        elif member == "onLeave": el.on_leave = new_val
        elif member == "image": el.image = _load_tex_or_path(new_val, interp, target)
        elif member == "value" and new_val.kind in ("int", "float"): el.value = float(new_val.data)
        elif member == "maxValue" and new_val.kind in ("int", "float"): el.max_value = max(1e-6, float(new_val.data))
        elif member == "fillColor" and new_val.kind == "color": el.fill_color = new_val.data
        elif member == "bgColor" and new_val.kind == "color": el.bg_color = new_val.data
        elif member == "showText": el.show_text = is_truthy(new_val)
        elif member == "placeholder" and new_val.kind == "string": el.placeholder = new_val.data
        elif member == "onSubmit": el.on_submit = new_val
        elif member == "onChange": el.on_change = new_val
        elif member == "scrollY" and new_val.kind in ("int", "float"): el.scroll_y = max(0.0, float(new_val.data))
        elif member == "studsOffset" and new_val.kind == "vec3": el.studs_offset = new_val.data
        elif member == "adornee" and new_val.kind in ("object3d", "vec3", "null"): el.adornee = None if new_val.kind == "null" else new_val.data
        else: raise OlitinError(f"cannot assign '.{member}' on UIElement", target.line, target.column, interp.filename)
        return True

    if kind == "ui_modifier":
        mod = container.data
        if isinstance(mod, UICorner) and member == "radius" and new_val.kind in ("int", "float"): mod.radius = float(new_val.data)
        elif isinstance(mod, UIStroke):
            if member == "color" and new_val.kind == "color": mod.color = new_val.data
            elif member == "thickness" and new_val.kind in ("int", "float"): mod.thickness = float(new_val.data)
            elif member == "transparency" and new_val.kind in ("int", "float"): mod.transparency = float(new_val.data)
            else: raise OlitinError(f"cannot assign '.{member}' on UIStroke", target.line, target.column, interp.filename)
        elif isinstance(mod, UIShadow):
            if member == "color" and new_val.kind == "color": mod.color = new_val.data
            elif member == "offset" and new_val.kind == "vec2": mod.offset = new_val.data
            elif member == "transparency" and new_val.kind in ("int", "float"): mod.transparency = float(new_val.data)
            elif member == "blur" and new_val.kind in ("int", "float"): mod.blur = float(new_val.data)
            else: raise OlitinError(f"cannot assign '.{member}' on UIShadow", target.line, target.column, interp.filename)
        elif isinstance(mod, UIGradient):
            if member == "colorA" and new_val.kind == "color": mod.color_a = new_val.data
            elif member == "colorB" and new_val.kind == "color": mod.color_b = new_val.data
            elif member == "rotation" and new_val.kind in ("int", "float"): mod.rotation = float(new_val.data)
            else: raise OlitinError(f"cannot assign '.{member}' on UIGradient", target.line, target.column, interp.filename)
        elif isinstance(mod, UIScale) and member == "scale" and new_val.kind in ("int", "float"): mod.scale = float(new_val.data)
        elif isinstance(mod, UIAspectRatioConstraint) and member == "ratio" and new_val.kind in ("int", "float"): mod.ratio = float(new_val.data)
        elif isinstance(mod, UIPadding) and member in ("top", "bottom", "left", "right") and new_val.kind in ("int", "float"): setattr(mod, member, float(new_val.data))
        elif isinstance(mod, UIListLayout):
            if member == "direction" and new_val.kind == "string": mod.direction = new_val.data
            elif member == "padding" and new_val.kind in ("int", "float"): mod.padding = float(new_val.data)
            elif member == "horizontalAlign" and new_val.kind == "string": mod.horizontal_align = new_val.data
            elif member == "verticalAlign" and new_val.kind == "string": mod.vertical_align = new_val.data
            else: raise OlitinError(f"cannot assign '.{member}' on UIListLayout", target.line, target.column, interp.filename)
        elif isinstance(mod, UIGridLayout):
            if member == "cellSize" and new_val.kind == "vec2": mod.cell_size = new_val.data
            elif member == "cellPadding" and new_val.kind == "vec2": mod.cell_padding = new_val.data
            elif member == "columns" and new_val.kind in ("int", "float"): mod.columns = int(new_val.data)
            else: raise OlitinError(f"cannot assign '.{member}' on UIGridLayout", target.line, target.column, interp.filename)
        else:
            raise OlitinError(f"cannot assign '.{member}' on UI modifier", target.line, target.column, interp.filename)
        return True

    if kind in ("emitter2d", "emitter3d"):
        em = container.data
        if member == "enabled": em.enabled = is_truthy(new_val)
        elif member in ("render", "focus"): em.render = is_truthy(new_val)
        elif member == "rate" and new_val.kind in ("int", "float"): em.rate = max(0.0, float(new_val.data))
        elif member == "lifetime" and new_val.kind in ("int", "float"): em.lifetime = max(0.02, float(new_val.data))
        elif member == "speed" and new_val.kind in ("int", "float"): em.speed = float(new_val.data)
        elif member == "spread" and new_val.kind in ("int", "float"): em.spread = max(0.0, float(new_val.data))
        elif member == "sizeStart" and new_val.kind in ("int", "float"): em.size_start = float(new_val.data)
        elif member == "sizeEnd" and new_val.kind in ("int", "float"): em.size_end = float(new_val.data)
        elif member == "colorStart" and new_val.kind == "color": em.color_start = new_val.data
        elif member == "colorEnd" and new_val.kind == "color": em.color_end = new_val.data
        elif member == "gravityScale" and new_val.kind in ("int", "float"): em.gravity_scale = float(new_val.data)
        elif member in ("lockedToObject", "lockedToPart"): em.locked_to_object = is_truthy(new_val)
        elif member == "cullDistance" and new_val.kind in ("int", "float"): em.cull_distance = max(1.0, float(new_val.data))
        elif member == "position" and new_val.kind in ("vec3", "vec2"): em.position = new_val.data
        elif member == "direction" and new_val.kind in ("vec3", "vec2"): em.direction = new_val.data
        elif member == "texture": em.texture = _load_tex_or_path(new_val, interp, target)
        else: raise OlitinError(f"cannot assign '.{member}' on ParticleEmitter", target.line, target.column, interp.filename)
        return True

    if kind == "object3d":
        obj: Object3D = container.data
        if member == "name" and new_val.kind == "string": obj.name = new_val.data
        elif member == "position" and new_val.kind == "vec3": obj.position = new_val.data
        elif member == "rotation" and new_val.kind == "vec3": obj.rotation = new_val.data
        elif member == "scale":
            if new_val.kind == "vec3": obj.scale = new_val.data
            elif new_val.kind in ("int", "float"): obj.scale = Vec3(float(new_val.data), float(new_val.data), float(new_val.data))
            else: raise OlitinError("scale expects a Vec3 or number", target.line, target.column, interp.filename)
        elif member == "color" and new_val.kind == "color": obj.color = new_val.data
        elif member == "material" and new_val.kind == "string":
            try: obj.material = new_val.data
            except ValueError as err: raise OlitinError(str(err), target.line, target.column, interp.filename)
        elif member == "texture": obj.texture = _load_tex_or_path(new_val, interp, target)
        elif member == "textureScale" and new_val.kind == "vec2": obj.texture_scale = new_val.data
        elif member == "textureOffset" and new_val.kind == "vec2": obj.texture_offset = new_val.data
        elif member == "reflectance" and new_val.kind in ("int", "float"):
            obj.reflectance = 0.0 if obj.material == "Straight" else max(0.0, min(1.0, float(new_val.data)))
        elif member == "transparency" and new_val.kind in ("int", "float"): obj.transparency = max(0.0, min(1.0, float(new_val.data)))
        elif member == "lightRange" and new_val.kind in ("int", "float"): obj.light_range = max(0.5, float(new_val.data))
        elif member == "lightIntensity" and new_val.kind in ("int", "float"): obj.light_intensity = max(0.0, float(new_val.data))
        elif member == "anchored": obj.anchored = is_truthy(new_val)
        elif member == "mass" and new_val.kind in ("int", "float"): obj.mass = max(1e-4, float(new_val.data))
        elif member == "massless": obj.massless = is_truthy(new_val)
        elif member in ("materialAffectsMass", "materialEffectsMass"): obj.material_affects_mass = is_truthy(new_val)
        elif member == "gravityScale" and new_val.kind in ("int", "float"): obj.gravity_scale = float(new_val.data)
        elif member == "canCollide": obj.can_collide = is_truthy(new_val)
        elif member == "restitution" and new_val.kind in ("int", "float"): obj.restitution = max(0.0, min(1.0, float(new_val.data)))
        elif member == "friction" and new_val.kind in ("int", "float"): obj.friction = max(0.0, min(1.0, float(new_val.data)))
        elif member == "velocity" and new_val.kind == "vec3": obj.velocity = new_val.data
        elif member == "angularVelocity" and new_val.kind == "vec3": obj.angular_velocity = new_val.data
        elif member == "visible": obj.visible = is_truthy(new_val)
        elif member in ("render", "focus"): obj.render = is_truthy(new_val)
        elif member == "unfocusOnHide": obj.unfocus_on_hide = is_truthy(new_val)
        elif member == "doubleSided": obj.double_sided = is_truthy(new_val)
        else: raise OlitinError(f"cannot assign '.{member}' on Object3D with {new_val.kind}", target.line, target.column, interp.filename)
        return True

    if kind == "camera3d":
        cam: Camera3D = container.data
        if member == "position" and new_val.kind == "vec3": cam.position = new_val.data
        elif member == "rotation" and new_val.kind == "vec3": cam.rotation = new_val.data
        elif member == "fov" and new_val.kind in ("int", "float"): cam.fov = max(10.0, min(160.0, float(new_val.data)))
        elif member == "near" and new_val.kind in ("int", "float"): cam.near = max(0.01, float(new_val.data))
        elif member == "far" and new_val.kind in ("int", "float"): cam.far = max(cam.near + 1.0, float(new_val.data))
        else: raise OlitinError(f"cannot assign '.{member}' on Camera", target.line, target.column, interp.filename)
        return True

    if kind == "scene3d":
        sc: Scene3D = container.data
        if member == "gravityEnabled": sc.gravity_enabled = is_truthy(new_val)
        elif member == "gravity":
            if new_val.kind == "vec3": sc.gravity = new_val.data
            elif new_val.kind in ("int", "float"): sc.gravity = Vec3(0.0, float(new_val.data), 0.0)
            else: raise OlitinError("scene.gravity expects Vec3 or number", target.line, target.column, interp.filename)
        elif member == "floorY": sc.floor_y = None if new_val.kind == "null" else float(new_val.data)
        elif member in ("materialAffectsMass", "materialEffectsMass"): sc.material_affects_mass = is_truthy(new_val)
        elif member == "skybox": sc.skybox = _build_skybox_from_val(new_val, interp, target)
        elif member == "bgColor" and new_val.kind == "color": sc.bg_color = new_val.data
        elif member == "ambientLight" and new_val.kind in ("int", "float"): sc.ambient_light = max(0.0, min(1.0, float(new_val.data)))
        elif member == "sunDirection" and new_val.kind == "vec3": sc.sun_direction = new_val.data.normalize()
        elif member == "wireframe": sc.wireframe = is_truthy(new_val)
        elif member == "backfaceCulling": sc.backface_culling = is_truthy(new_val)
        elif member == "title" and new_val.kind == "string": sc.title = new_val.data
        elif member == "icon": _apply_scene_icon_val(sc, new_val, interp, target)
        elif member == "fullscreen":
            sc.fullscreen = is_truthy(new_val)
            if sc.fullscreen:
                sc.maximized = False
                sc._pending_maximized = None
        elif member == "resizable": sc.resizable = is_truthy(new_val)
        elif member == "maximized":
            sc.maximized = is_truthy(new_val)
            if sc.maximized:
                sc.fullscreen = False
            sc._pending_maximized = sc.maximized
        elif member == "width" and new_val.kind in ("int", "float"):
            nw = max(320, int(new_val.data))
            sc.width = nw
            sc._windowed_size = (nw, sc.height)
            sc._pending_resize = (nw, sc.height)
        elif member == "height" and new_val.kind in ("int", "float"):
            nh = max(200, int(new_val.data))
            sc.height = nh
            sc._windowed_size = (sc.width, nh)
            sc._pending_resize = (sc.width, nh)
        elif member == "closeKeybind":
            sc.close_keybind = None if new_val.kind == "null" else str(new_val.data)
        elif member == "fogEnabled": sc.fog_enabled = is_truthy(new_val)
        elif member == "fogColor" and new_val.kind == "color": sc.fog_color = new_val.data
        elif member == "fogStart" and new_val.kind in ("int", "float"): sc.fog_start = float(new_val.data)
        elif member == "fogEnd" and new_val.kind in ("int", "float"): sc.fog_end = float(new_val.data)
        elif member == "onMouseDown": sc.on_mouse_down = new_val
        elif member == "onMouseUp": sc.on_mouse_up = new_val
        elif member == "onMouseMove": sc.on_mouse_move = new_val
        elif member == "onMouseWheel": sc.on_mouse_wheel = new_val
        elif member == "onKeyDown": sc.on_key_down = new_val
        elif member == "onKeyUp": sc.on_key_up = new_val
        else: raise OlitinError(f"cannot assign '.{member}' on Scene", target.line, target.column, interp.filename)
        return True

    if kind == "sound":
        snd: SoundHandle = container.data
        if member == "volume" and new_val.kind in ("int", "float"):
            snd.volume = max(0.0, min(1.0, float(new_val.data))); snd.update_spatial()
        elif member == "loop": snd.loop = is_truthy(new_val)
        elif member == "position":
            snd.position = None if new_val.kind == "null" else new_val.data; snd.update_spatial()
        else: raise OlitinError(f"cannot assign '.{member}' on Sound", target.line, target.column, interp.filename)
        return True

    if kind == "weld":
        w: Weld = container.data
        if member == "enabled": w.enabled = is_truthy(new_val)
        elif member == "offset" and new_val.kind == "vec3": w.offset = new_val.data
        elif member == "rotOffset" and new_val.kind == "vec3": w.rot_offset = new_val.data
        else: raise OlitinError(f"cannot assign '.{member}' on Weld", target.line, target.column, interp.filename)
        return True

    if kind == "link":
        if member == "enabled": container.data.enabled = is_truthy(new_val); return True
        raise OlitinError(f"cannot assign '.{member}' on Link", target.line, target.column, interp.filename)

    if kind == "bone":
        b: Bone = container.data
        if member == "position" and new_val.kind == "vec3": b.position = new_val.data
        elif member == "rotation" and new_val.kind == "vec3": b.rotation = new_val.data
        elif member == "scale" and new_val.kind == "vec3": b.scale = new_val.data
        else: raise OlitinError(f"cannot assign '.{member}' on Bone", target.line, target.column, interp.filename)
        return True
    return False
