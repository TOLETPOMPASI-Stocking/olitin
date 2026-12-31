"""Olitin built-in `space3d` library: 3D scenes, models (.obj/.fbx/.gltf/.glb/.stl/.ply), textures, materials, physics, welds/links, skybox, bones, and spatial sound."""

from pathlib import Path

from olitin.errors import OlitinError
from olitin.libs.space3d.audio import SoundHandle
from olitin.libs.space3d.math3d import Vec2, Vec3
from olitin.libs.space3d.models import (
    Bone, Mesh, load_fbx, load_gltf, load_mesh, load_obj, load_ply, load_stl,
    make_box, make_cube, make_cylinder, make_plane, make_pyramid, make_sphere,
)
from olitin.libs.space3d.physics import VALID_MATERIALS, Camera3D, MutualLink, Object3D, Weld, step_scene_physics
from olitin.libs.space3d.renderer import detect_best_backend, render_terminal_frame, run_scene_loop, save_frame_png
from olitin.libs.space3d.textures import Skybox, Texture
from olitin.values import BuiltinFunc, Color, FALSE, NULL, NativeType, TRUE, Table, VOID, Value, first_value, is_truthy, make_int

OBJECT3D_TYPE = NativeType(name="Object3D", value_kind="object3d")
CAMERA3D_TYPE = NativeType(name="Camera", value_kind="camera3d")
WELD_TYPE = NativeType(name="Weld", value_kind="weld")
LINK_TYPE = NativeType(name="Link", value_kind="link")
BONE_TYPE = NativeType(name="Bone", value_kind="bone")


class Scene3D:
    def __init__(self, interp, *, width: int = 800, height: int = 600, title: str = "Olitin space3d", backend: str = "auto", target_fps: int = 60, max_frames: int = 0):
        self.interp = interp
        self.width, self.height = max(64, int(width)), max(64, int(height))
        self.title, self.backend = str(title), str(backend)
        self.active_backend = detect_best_backend(self.backend)
        self.target_fps, self.max_frames = max(1, int(target_fps)), max(0, int(max_frames))
        self.camera = Camera3D()
        self.objects: list[Object3D] = []
        self.welds: list[Weld] = []
        self.links: list[MutualLink] = []
        self.sounds: list[SoundHandle] = []
        self.bg_color = Color.from_rgb(18, 22, 34)
        self.skybox: Skybox | None = Skybox()
        self.sun_direction = Vec3(0.45, 0.85, -0.35).normalize()
        self.ambient_light = 0.25
        self.wireframe = False
        self.gravity_enabled = True
        self.gravity = Vec3(0.0, -9.81, 0.0)
        self.floor_y: float | None = None
        self.icon_path: str | None = None
        self.icon_texture: Texture | None = None
        self._icon_dirty: bool = False
        self.running = False
        self._keys_down: set[str] = set()

    def add_object(self, obj: Object3D) -> Object3D:
        obj.scene = self
        self.objects.append(obj)
        return obj

    def remove_object(self, obj: Object3D) -> None:
        if obj in self.objects:
            self.objects.remove(obj)
        self.welds = [w for w in self.welds if w.part0 is not obj and w.part1 is not obj]
        for lnk in list(obj._links):
            lnk.destroy()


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
        sc.icon_path = None
        sc.icon_texture = None
        sc._icon_dirty = True
        return
    if v.kind == "texture":
        sc.icon_path = None
        sc.icon_texture = v.data
        sc._icon_dirty = True
        return
    if v.kind == "string":
        p = _resolve_asset(interp, v.data)
        if not p.is_file():
            raise OlitinError(f"icon file not found: '{p}'", node.line, node.column, interp.filename)
        sc.icon_path = str(p)
        sc.icon_texture = None
        sc._icon_dirty = True
        return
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
        if (v := _tbl_get(tbl, "gravityScale")).kind in ("int", "float"): kwargs["gravity_scale"] = float(v.data)
        if (v := _tbl_get(tbl, "canCollide")).kind != "null": kwargs["can_collide"] = is_truthy(v)
        if (v := _tbl_get(tbl, "restitution")).kind in ("int", "float"): kwargs["restitution"] = float(v.data)
        if (v := _tbl_get(tbl, "friction")).kind in ("int", "float"): kwargs["friction"] = float(v.data)
        if (v := _tbl_get(tbl, "visible")).kind != "null": kwargs["visible"] = is_truthy(v)
    try:
        return Object3D(mesh, **kwargs)
    except ValueError as err:
        raise OlitinError(str(err), node.line, node.column, interp.filename)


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
    if scene is not None:
        scene.sounds.append(snd)
    if auto_play:
        try: snd.play()
        except FileNotFoundError as err: raise OlitinError(str(err), node.line, node.column, interp.filename)
    return Value("sound", snd)


def build_space3d_module(interp) -> Value:
    tbl = Table()
    def _fn(name: str, py_fn): return Value("builtin", BuiltinFunc(f"space3d.{name}", py_fn))

    mat_tbl = Table()
    for m in VALID_MATERIALS: mat_tbl.set(Value("string", m), Value("string", m))
    mat_tbl.frozen = True
    tbl.set(Value("string", "Material"), Value("table", mat_tbl))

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

    tex_tbl = Table()
    tex_tbl.set(Value("string", "load"), _fn("Texture.load", lambda a, n: Value("texture", _load_tex_or_path(a[0], interp, n))))
    tex_tbl.set(Value("string", "solid"), _fn("Texture.solid", lambda a, n: Value("texture", Texture.solid(first_value(a[0]).data))))
    tex_tbl.set(Value("string", "checker"), _fn("Texture.checker", lambda a, n: Value("texture", Texture.checker(
        first_value(a[0]).data if len(a) >= 1 and first_value(a[0]).kind == "color" else Color.from_rgb(240, 240, 240),
        first_value(a[1]).data if len(a) >= 2 and first_value(a[1]).kind == "color" else Color.from_rgb(45, 55, 72),
        int(_num_arg(a[2], "size", interp, n)) if len(a) >= 3 else 64,
        int(_num_arg(a[3], "cells", interp, n)) if len(a) >= 4 else 8,
    ))))
    tbl.set(Value("string", "Texture"), Value("table", tex_tbl))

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

    def _scene_ctor(args, node):
        w, h, title, backend, fps, max_f = 800, 600, "Olitin space3d", "auto", 60, 0
        icon_val = None
        if len(args) == 1 and first_value(args[0]).kind == "table":
            t = first_value(args[0]).data
            if (v := _tbl_get(t, "width")).kind in ("int", "float"): w = int(v.data)
            if (v := _tbl_get(t, "height")).kind in ("int", "float"): h = int(v.data)
            if (v := _tbl_get(t, "title")).kind == "string": title = v.data
            if (v := _tbl_get(t, "backend")).kind == "string": backend = v.data
            if (v := _tbl_get(t, "fps")).kind in ("int", "float"): fps = int(v.data)
            if (v := _tbl_get(t, "maxFrames")).kind in ("int", "float"): max_f = int(v.data)
            if (v := _tbl_get(t, "icon")).kind != "null": icon_val = v
        else:
            if len(args) >= 1: w = int(_num_arg(args[0], "Scene width", interp, node))
            if len(args) >= 2: h = int(_num_arg(args[1], "Scene height", interp, node))
            if len(args) >= 3 and first_value(args[2]).kind == "string": title = first_value(args[2]).data
            if len(args) >= 4:
                a3 = first_value(args[3])
                if a3.kind == "string": backend = a3.data
                elif a3.kind == "table":
                    if (v := _tbl_get(a3.data, "backend")).kind == "string": backend = v.data
                    if (v := _tbl_get(a3.data, "fps")).kind in ("int", "float"): fps = int(v.data)
                    if (v := _tbl_get(a3.data, "maxFrames")).kind in ("int", "float"): max_f = int(v.data)
                    if (v := _tbl_get(a3.data, "icon")).kind != "null": icon_val = v
        sc = Scene3D(interp, width=w, height=h, title=title, backend=backend, target_fps=fps, max_frames=max_f)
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
        return None

    if kind == "skybox":
        sb: Skybox = target.data
        if member == "topColor": return Value("color", sb.top_color)
        if member == "bottomColor": return Value("color", sb.bottom_color)
        if member == "image": return NULL if sb.image is None else Value("texture", sb.image)
        if member == "hasFaces": return TRUE if sb.faces else FALSE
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
            def _cl(a, n):
                t = first_value(a[0])
                cam.look_at(t.data.position if t.kind == "object3d" else t.data)
                return VOID
            return stdlib._fn_val("Camera.lookAt", _cl)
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
        if member == "gravityScale": return Value("float", obj.gravity_scale)
        if member == "canCollide": return TRUE if obj.can_collide else FALSE
        if member == "restitution": return Value("float", obj.restitution)
        if member == "friction": return Value("float", obj.friction)
        if member == "velocity": return Value("vec3", obj.velocity)
        if member == "angularVelocity": return Value("vec3", obj.angular_velocity)
        if member == "visible": return TRUE if obj.visible else FALSE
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
        if member == "lookAt":
            return stdlib._fn_val("Object3D.lookAt", lambda a, n: (obj.look_at(first_value(a[0]).data.position if first_value(a[0]).kind == "object3d" else first_value(a[0]).data), VOID)[1])
        if member == "applyForce":
            return stdlib._fn_val("Object3D.applyForce", lambda a, n: (obj.apply_force(first_value(a[0]).data), VOID)[1])
        if member == "applyImpulse":
            return stdlib._fn_val("Object3D.applyImpulse", lambda a, n: (obj.apply_impulse(first_value(a[0]).data), VOID)[1])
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
        if member == "width": return make_int(sc.width)
        if member == "height": return make_int(sc.height)
        if member == "title": return Value("string", sc.title)
        if member == "icon":
            if sc.icon_texture is not None: return Value("texture", sc.icon_texture)
            return Value("string", sc.icon_path) if sc.icon_path else Value("string", "default")
        if member == "backend": return Value("string", sc.active_backend)
        if member == "gravityEnabled": return TRUE if sc.gravity_enabled else FALSE
        if member == "gravity": return Value("vec3", sc.gravity)
        if member == "floorY": return NULL if sc.floor_y is None else Value("float", sc.floor_y)
        if member == "skybox": return NULL if sc.skybox is None else Value("skybox", sc.skybox)
        if member == "bgColor": return Value("color", sc.bg_color)
        if member == "ambientLight": return Value("float", sc.ambient_light)
        if member == "sunDirection": return Value("vec3", sc.sun_direction)
        if member == "wireframe": return TRUE if sc.wireframe else FALSE
        if member == "objectCount": return make_int(len(sc.objects))
        if member == "add":
            def _s_add(a, n):
                first = first_value(a[0])
                if first.kind == "object3d":
                    sc.add_object(first.data); return first
                if first.kind != "mesh": raise stdlib._err("scene.add() 1st argument must be a Mesh or Object3D", n)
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
        if member == "setSkybox": return stdlib._fn_val("Scene.setSkybox", lambda a, n: (setattr(sc, "skybox", _build_skybox_from_val(a[0], interp, n)), VOID)[1])
        if member == "setIcon": return stdlib._fn_val("Scene.setIcon", lambda a, n: (_apply_scene_icon_val(sc, a[0] if a else NULL, interp, n), VOID)[1])
        if member == "playSound": return stdlib._fn_val("Scene.playSound", lambda a, n: _create_sound(a, sc, interp, n, auto_play=True))
        if member == "createSound": return stdlib._fn_val("Scene.createSound", lambda a, n: _create_sound(a, sc, interp, n, auto_play=False))
        if member == "isKeyDown": return stdlib._fn_val("Scene.isKeyDown", lambda a, n: TRUE if first_value(a[0]).data.upper() in sc._keys_down else FALSE)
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
    if kind not in ("object3d", "camera3d", "scene3d", "sound", "weld", "link", "bone"):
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
        elif member == "gravityScale" and new_val.kind in ("int", "float"): obj.gravity_scale = float(new_val.data)
        elif member == "canCollide": obj.can_collide = is_truthy(new_val)
        elif member == "restitution" and new_val.kind in ("int", "float"): obj.restitution = max(0.0, min(1.0, float(new_val.data)))
        elif member == "friction" and new_val.kind in ("int", "float"): obj.friction = max(0.0, min(1.0, float(new_val.data)))
        elif member == "velocity" and new_val.kind == "vec3": obj.velocity = new_val.data
        elif member == "angularVelocity" and new_val.kind == "vec3": obj.angular_velocity = new_val.data
        elif member == "visible": obj.visible = is_truthy(new_val)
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
        elif member == "skybox": sc.skybox = _build_skybox_from_val(new_val, interp, target)
        elif member == "bgColor" and new_val.kind == "color": sc.bg_color = new_val.data
        elif member == "ambientLight" and new_val.kind in ("int", "float"): sc.ambient_light = max(0.0, min(1.0, float(new_val.data)))
        elif member == "sunDirection" and new_val.kind == "vec3": sc.sun_direction = new_val.data.normalize()
        elif member == "wireframe": sc.wireframe = is_truthy(new_val)
        elif member == "title" and new_val.kind == "string": sc.title = new_val.data
        elif member == "icon": _apply_scene_icon_val(sc, new_val, interp, target)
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
