"""Multi-backend 3D Renderer for space3d: OpenGL (moderngl+pygame), Pygame 3D, Tkinter 3D, Terminal ANSI 3D, and Headless."""

import math
import ctypes
import os
from pathlib import Path


def _default_olitin_icon_paths() -> tuple[Path | None, Path | None]:
    """Locate Olitin's bundled default icons: (assets/olitin.ico, assets/olitin_icon_128.png)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        assets = parent / "assets"
        if assets.is_dir():
            ico = assets / "olitin.ico"
            png = assets / "olitin_icon_128.png"
            if not png.is_file():
                png = assets / "olitin_icon.png"
            return (ico if ico.is_file() else None, png if png.is_file() else None)
    return None, None


def _load_pygame_icon_surface(scene):
    import pygame
    from olitin.libs.space3d.textures import Texture

    # 1. Explicit Texture object
    if getattr(scene, "icon_texture", None) is not None:
        tex = scene.icon_texture
        return pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA").convert_alpha()

    # 2. Custom file path or default Olitin icon
    ico_default, png_default = _default_olitin_icon_paths()
    candidates: list[Path] = []
    if getattr(scene, "icon_path", None):
        candidates.append(Path(scene.icon_path))
    else:
        if png_default is not None:
            candidates.append(png_default)
        if ico_default is not None:
            candidates.append(ico_default)

    for cand in candidates:
        if not cand.is_file():
            continue
        # Prefer Pillow (handles .ico, .png, .jpg, .bmp, .webp cleanly)
        try:
            from PIL import Image

            img = Image.open(cand).convert("RGBA")
            if img.width > 128 or img.height > 128:
                img = img.resize((64, 64))
            return pygame.image.frombuffer(img.tobytes(), img.size, "RGBA")
        except Exception:
            pass
        # Pure-Python PNG/BMP fallback via Texture
        try:
            tex = Texture.load(cand)
            return pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA")
        except Exception:
            pass
        # Direct pygame loader fallback
        try:
            return pygame.image.load(str(cand))
        except Exception:
            pass
    return None


def _apply_win32_ico(hwnd: int, ico_path: Path) -> None:
    if os.name != "nt" or not hwnd or not ico_path.is_file():
        return
    try:
        user32 = ctypes.windll.user32
        h_small = user32.LoadImageW(None, str(ico_path), 1, 16, 16, 0x0010)
        h_big = user32.LoadImageW(None, str(ico_path), 1, 32, 32, 0x0010 | 0x0040)
        if h_small:
            user32.SendMessageW(hwnd, 0x0080, 0, h_small)
        if h_big:
            user32.SendMessageW(hwnd, 0x0080, 1, h_big)
    except Exception:
        pass


def _apply_pygame_icon_before_window(scene) -> None:
    try:
        import pygame

        surf = _load_pygame_icon_surface(scene)
        if surf is not None:
            pygame.display.set_icon(surf)
    except Exception:
        pass


def _apply_pygame_icon_after_window(scene) -> None:
    try:
        import pygame

        surf = _load_pygame_icon_surface(scene)
        if surf is not None:
            pygame.display.set_icon(surf)
        # Apply crisp native .ico via Win32 WM_SETICON when available
        ico_target: Path | None = None
        if getattr(scene, "icon_texture", None) is None:
            if getattr(scene, "icon_path", None):
                p = Path(scene.icon_path)
                if p.suffix.lower() == ".ico" and p.is_file():
                    ico_target = p
            else:
                ico_target, _ = _default_olitin_icon_paths()
        if ico_target is not None:
            hwnd = pygame.display.get_wm_info().get("window")
            if hwnd:
                _apply_win32_ico(int(hwnd), ico_target)
    except Exception:
        pass
    scene._icon_dirty = False


def _apply_tkinter_icon(root, scene) -> None:
    ico_default, png_default = _default_olitin_icon_paths()
    if getattr(scene, "icon_texture", None) is not None:
        try:
            from PIL import Image, ImageTk

            tex = scene.icon_texture
            img = Image.frombytes("RGBA", (tex.width, tex.height), tex.pixels)
            photo = ImageTk.PhotoImage(img)
            root._olitin_icon_ref = photo
            root.iconphoto(True, photo)
            scene._icon_dirty = False
            return
        except Exception:
            pass

    custom = Path(scene.icon_path) if getattr(scene, "icon_path", None) else None
    ico_p = custom if (custom and custom.suffix.lower() == ".ico" and custom.is_file()) else (None if custom else ico_default)
    if os.name == "nt" and ico_p is not None and ico_p.is_file():
        try:
            root.iconbitmap(str(ico_p))
            scene._icon_dirty = False
            return
        except Exception:
            pass

    img_p = custom if (custom and custom.is_file()) else png_default
    if img_p is not None and img_p.is_file():
        try:
            from PIL import Image, ImageTk

            photo = ImageTk.PhotoImage(Image.open(img_p).convert("RGBA"))
            root._olitin_icon_ref = photo
            root.iconphoto(True, photo)
        except Exception:
            try:
                import tkinter as tk

                photo = tk.PhotoImage(file=str(img_p))
                root._olitin_icon_ref = photo
                root.iconphoto(True, photo)
            except Exception:
                pass
    scene._icon_dirty = False

import sys
import time

from olitin.libs.space3d.math3d import Vec3, basis_vectors, euler_to_matrix, mat_mul_vec3, mat_transpose_mul_vec3
from olitin.libs.space3d.physics import Object3D, step_scene_physics
from olitin.libs.space3d.textures import Skybox


def detect_best_backend(requested: str = "auto") -> str:
    req = requested.lower()
    if req != "auto":
        return req
    try:
        import pygame  # noqa: F401
        try:
            import moderngl  # noqa: F401
            return "opengl"
        except Exception:
            return "pygame"
    except Exception:
        pass
    try:
        import tkinter  # noqa: F401
        return "tkinter"
    except Exception:
        pass
    return "terminal"


def _collect_shiny_lights(objects: list[Object3D]) -> list[tuple[Vec3, tuple[float, float, float], float, float]]:
    return [
        (o.position, (o.color.r, o.color.g, o.color.b), o.light_range, o.light_intensity)
        for o in objects
        if o.visible and o.material == "Shiny" and o.transparency < 0.99
    ]


def _shade_triangle(obj: Object3D, world_center: Vec3, normal: Vec3, view_dir: Vec3, sun_dir: Vec3, ambient: float, base_rgb: tuple[float, float, float], shiny_lights) -> tuple[int, int, int]:
    mat = obj.material
    r, g, b = base_rgb
    if mat in ("Neon", "Shiny"):
        boost = 1.18 if mat == "Shiny" else 1.10
        return (min(255, int(r * boost * 255)), min(255, int(g * boost * 255)), min(255, int(b * boost * 255)))

    ndotl = max(0.0, normal.dot(sun_dir))
    diff = (ambient + (1.0 - ambient) * (ndotl * 0.65 + 0.35)) if mat == "Smooth" else (ambient + (1.0 - ambient) * ndotl)
    lit_r, lit_g, lit_b = r * diff, g * diff, b * diff

    refl = obj.effective_reflectance
    if refl > 0.0:
        half_v = (sun_dir + view_dir).normalize()
        sh = 48.0 if mat == "Glass" else (28.0 if mat == "Smooth" else 16.0)
        spec = (max(0.0, normal.dot(half_v)) ** sh) * refl * 0.9
        lit_r += spec; lit_g += spec; lit_b += spec

    if mat == "Glass":
        fr = ((1.0 - max(0.0, normal.dot(view_dir))) ** 3) * (0.35 + refl * 0.5)
        lit_r += fr * 0.85; lit_g += fr * 0.92; lit_b += fr

    for lpos, (lr, lg, lb), lrange, lint in shiny_lights:
        delta = lpos - world_center
        dist = delta.length
        if dist >= lrange or dist <= 1e-6:
            continue
        atten = ((1.0 - dist / lrange) ** 2) * lint
        ldir = delta / dist
        ldiff = max(0.0, normal.dot(ldir))
        lit_r += r * lr * ldiff * atten
        lit_g += g * lg * ldiff * atten
        lit_b += b * lb * ldiff * atten
        if refl > 0.0:
            hv = (ldir + view_dir).normalize()
            sp = (max(0.0, normal.dot(hv)) ** 20.0) * refl * atten * 0.6
            lit_r += lr * sp; lit_g += lg * sp; lit_b += lb * sp

    return (max(0, min(255, int(lit_r * 255))), max(0, min(255, int(lit_g * 255))), max(0, min(255, int(lit_b * 255))))


def project_scene_triangles(scene, width: int, height: int) -> list[dict]:
    cam = scene.camera
    cam_pos, cam_m = cam.position, euler_to_matrix(cam.rotation)
    aspect = width / max(1.0, float(height))
    f = 1.0 / math.tan(math.radians(cam.fov) * 0.5)
    near = cam.near
    sun_dir = scene.sun_direction.normalize()
    ambient = scene.ambient_light
    shiny_lights = _collect_shiny_lights(scene.objects)
    projected: list[dict] = []

    for obj in scene.objects:
        if not obj.visible or obj.transparency >= 0.99:
            continue
        mesh = obj.mesh
        local_verts = obj.current_local_vertices()
        if not local_verts or not mesh.faces:
            continue
        obj_m = euler_to_matrix(obj.rotation)
        sx, sy, sz = obj.scale.x, obj.scale.y, obj.scale.z
        opos = obj.position
        world_verts, cam_verts = [], []
        for v in local_verts:
            wv = opos + mat_mul_vec3(obj_m, Vec3(v.x * sx, v.y * sy, v.z * sz))
            world_verts.append(wv)
            cam_verts.append(mat_transpose_mul_vec3(cam_m, wv - cam_pos))

        use_smooth = obj.material in ("Smooth", "Glass") and len(mesh.vertex_normals) == len(local_verts)
        world_vnorms = [mat_mul_vec3(obj_m, vn).normalize() for vn in mesh.vertex_normals] if use_smooth else None
        tex = obj.texture
        has_fuv = tex is not None and len(mesh.face_uvs) == len(mesh.faces) and len(mesh.uvs) > 0
        tsc, toff = obj.texture_scale, obj.texture_offset
        alpha = max(0.0, min(1.0, 1.0 - obj.transparency))

        for fi, (i0, i1, i2) in enumerate(mesh.faces):
            c0, c1, c2 = cam_verts[i0], cam_verts[i1], cam_verts[i2]
            if c0.z <= near or c1.z <= near or c2.z <= near:
                continue
            w0, w1, w2 = world_verts[i0], world_verts[i1], world_verts[i2]
            face_n = (w1 - w0).cross(w2 - w0).normalize()
            center = Vec3((w0.x + w1.x + w2.x) / 3.0, (w0.y + w1.y + w2.y) / 3.0, (w0.z + w1.z + w2.z) / 3.0)
            view_dir = (cam_pos - center).normalize()
            if alpha > 0.99 and face_n.dot(view_dir) < -0.05 and mesh.name != "Plane":
                continue
            n = (world_vnorms[i0] + world_vnorms[i1] + world_vnorms[i2]).normalize() if world_vnorms is not None else face_n
            if n.length < 1e-5: n = face_n
            if n.dot(view_dir) < 0: n = -n

            pts = [(((cv.x * f / (cv.z * aspect)) * 0.5 + 0.5) * width, (0.5 - (cv.y * f / cv.z) * 0.5) * height) for cv in (c0, c1, c2)]
            if tex is not None:
                if has_fuv:
                    u0, u1, u2 = mesh.face_uvs[fi]
                    ua, ub, uc = mesh.uvs[u0], mesh.uvs[u1], mesh.uvs[u2]
                    tr, tg, tb, ta = tex.sample(((ua.x + ub.x + uc.x) / 3.0) * tsc.x + toff.x, ((ua.y + ub.y + uc.y) / 3.0) * tsc.y + toff.y)
                    base_rgb = ((tr / 255.0) * obj.color.r, (tg / 255.0) * obj.color.g, (tb / 255.0) * obj.color.b)
                    tri_alpha = alpha * (ta / 255.0)
                else:
                    tr, tg, tb = tex.average_color()
                    base_rgb = ((tr / 255.0) * obj.color.r, (tg / 255.0) * obj.color.g, (tb / 255.0) * obj.color.b)
                    tri_alpha = alpha
            else:
                base_rgb, tri_alpha = (obj.color.r, obj.color.g, obj.color.b), alpha

            rgb = _shade_triangle(obj, center, n, view_dir, sun_dir, ambient, base_rgb, shiny_lights)
            projected.append({"z": (c0.z + c1.z + c2.z) / 3.0, "pts": pts, "rgb": rgb, "alpha": tri_alpha, "wireframe": scene.wireframe, "material": obj.material})

    projected.sort(key=lambda t: t["z"], reverse=True)
    return projected


def render_software_rgba(scene, width: int, height: int) -> bytearray:
    buf = bytearray(width * height * 4)
    cam = scene.camera
    right, up, look = basis_vectors(cam.rotation)
    aspect = width / max(1.0, float(height))
    tan_half = math.tan(math.radians(cam.fov) * 0.5)
    sky: Skybox | None = scene.skybox

    for y in range(height):
        ndc_y = (1.0 - 2.0 * ((y + 0.5) / height)) * tan_half
        row_off = y * width * 4
        for x in range(width):
            ndc_x = (2.0 * ((x + 0.5) / width) - 1.0) * aspect * tan_half
            if sky is not None:
                rx = look.x + right.x * ndc_x + up.x * ndc_y
                ry = look.y + right.y * ndc_x + up.y * ndc_y
                rz = look.z + right.z * ndc_x + up.z * ndc_y
                rl = math.sqrt(rx * rx + ry * ry + rz * rz) or 1.0
                sr, sg, sb = sky.sample_direction(rx / rl, ry / rl, rz / rl)
            else:
                sr, sg, sb = (scene.bg_color.r255, scene.bg_color.g255, scene.bg_color.b255)
            p = row_off + x * 4
            buf[p : p + 4] = bytes((sr, sg, sb, 255))

    for tri in project_scene_triangles(scene, width, height):
        (x0, y0), (x1, y1), (x2, y2) = tri["pts"]
        min_x, max_x = max(0, int(math.floor(min(x0, x1, x2)))), min(width - 1, int(math.ceil(max(x0, x1, x2))))
        min_y, max_y = max(0, int(math.floor(min(y0, y1, y2)))), min(height - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            continue
        area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if abs(area) < 1e-4:
            continue
        inv_area = 1.0 / area
        tr, tg, tb = tri["rgb"]
        a = tri["alpha"]
        inv_a = 1.0 - a
        for py in range(min_y, max_y + 1):
            cy = py + 0.5
            row_off = py * width * 4
            for px in range(min_x, max_x + 1):
                cx = px + 0.5
                w0 = ((x1 - cx) * (y2 - cy) - (y1 - cy) * (x2 - cx)) * inv_area
                w1 = ((x2 - cx) * (y0 - cy) - (y2 - cy) * (x0 - cx)) * inv_area
                if w0 >= 0.0 and w1 >= 0.0 and (1.0 - w0 - w1) >= 0.0:
                    p = row_off + px * 4
                    if a >= 0.99:
                        buf[p] = tr; buf[p + 1] = tg; buf[p + 2] = tb
                    else:
                        buf[p] = int(tr * a + buf[p] * inv_a)
                        buf[p + 1] = int(tg * a + buf[p + 1] * inv_a)
                        buf[p + 2] = int(tb * a + buf[p + 2] * inv_a)
    return buf


def render_terminal_frame(scene, cols: int = 80, rows: int = 36) -> str:
    w, h = max(16, int(cols)), max(12, int(rows) * 2)
    buf = render_software_rgba(scene, w, h)
    lines = []
    for y in range(0, h - 1, 2):
        rt, rb = y * w * 4, (y + 1) * w * 4
        parts = [f"\033[38;2;{buf[rt+x*4]};{buf[rt+x*4+1]};{buf[rt+x*4+2]}m\033[48;2;{buf[rb+x*4]};{buf[rb+x*4+1]};{buf[rb+x*4+2]}m▀" for x in range(w)]
        parts.append("\033[0m")
        lines.append("".join(parts))
    return "\n".join(lines)


def save_frame_png(scene, path: str, width: int | None = None, height: int | None = None) -> None:
    w, h = width or scene.width, height or scene.height
    buf = render_software_rgba(scene, w, h)
    try:
        from PIL import Image
        Image.frombytes("RGBA", (w, h), bytes(buf)).save(path)
    except ImportError:
        import struct, zlib
        def chunk(ctype: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        raw_rows = bytearray()
        for y in range(h):
            raw_rows.append(0)
            raw_rows.extend(buf[y * w * 4 : (y + 1) * w * 4])
        ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
        with open(path, "wb") as fp:
            fp.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw_rows))) + chunk(b"IEND", b""))


def run_scene_loop(scene, on_update_fn=None) -> None:
    backend = detect_best_backend(scene.backend)
    scene.active_backend = backend
    if backend == "headless":
        dt = 1.0 / max(1.0, float(scene.target_fps))
        for _ in range(max(1, int(scene.max_frames or 1))):
            if not scene.running: break
            step_scene_physics(scene, dt)
            if on_update_fn is not None: on_update_fn(dt)
        return
    if backend == "opengl":
        try: _run_opengl(scene, on_update_fn); return
        except Exception: backend = scene.active_backend = "pygame"
    if backend == "pygame":
        try: _run_pygame(scene, on_update_fn); return
        except Exception: backend = scene.active_backend = "tkinter"
    if backend == "tkinter":
        try: _run_tkinter(scene, on_update_fn); return
        except Exception: backend = scene.active_backend = "terminal"
    _run_terminal(scene, on_update_fn)


def _run_pygame(scene, on_update_fn) -> None:
    import pygame
    pygame.init()
    _apply_pygame_icon_before_window(scene)
    screen = pygame.display.set_mode((scene.width, scene.height))
    pygame.display.set_caption(f"{scene.title} [space3d: pygame]")
    _apply_pygame_icon_after_window(scene)
    clock = pygame.time.Clock()
    scene.running = True
    frame = 0
    sky_surf = None
    if scene.skybox is not None and scene.skybox.image is not None:
        img = scene.skybox.image
        sky_surf = pygame.transform.smoothscale(pygame.image.frombuffer(img.pixels, (img.width, img.height), "RGBA"), (scene.width, scene.height))
    while scene.running:
        dt = min(0.05, clock.tick(int(scene.target_fps)) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: scene.running = False
            elif ev.type == pygame.KEYDOWN:
                scene._keys_down.add(pygame.key.name(ev.key).upper())
                if ev.key == pygame.K_ESCAPE: scene.running = False
            elif ev.type == pygame.KEYUP:
                scene._keys_down.discard(pygame.key.name(ev.key).upper())
        step_scene_physics(scene, dt)
        if on_update_fn is not None: on_update_fn(dt)
        if getattr(scene, "_icon_dirty", False): _apply_pygame_icon_after_window(scene)
        if sky_surf is not None:
            screen.blit(sky_surf, (0, 0))
        elif scene.skybox is not None:
            steps = 24
            bh = max(1, (scene.height + steps - 1) // steps)
            for i in range(steps):
                c = scene.skybox.top_color.lerp(scene.skybox.bottom_color, i / max(1, steps - 1))
                pygame.draw.rect(screen, (c.r255, c.g255, c.b255), (0, i * bh, scene.width, bh))
        else:
            screen.fill((scene.bg_color.r255, scene.bg_color.g255, scene.bg_color.b255))
        for tri in project_scene_triangles(scene, scene.width, scene.height):
            pts, (r, g, b), a = tri["pts"], tri["rgb"], tri["alpha"]
            if tri["wireframe"]: pygame.draw.polygon(screen, (r, g, b), pts, 1)
            elif a >= 0.99: pygame.draw.polygon(screen, (r, g, b), pts)
            else:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                mx, my = int(min(xs)), int(min(ys))
                surf = pygame.Surface((max(1, int(max(xs)) - mx + 1), max(1, int(max(ys)) - my + 1)), pygame.SRCALPHA)
                pygame.draw.polygon(surf, (r, g, b, int(a * 255)), [(p[0] - mx, p[1] - my) for p in pts])
                screen.blit(surf, (mx, my))
        pygame.display.flip()
        frame += 1
        if scene.max_frames and frame >= scene.max_frames: break
    pygame.quit()


def _run_opengl(scene, on_update_fn) -> None:
    import numpy as np, pygame, moderngl
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    _apply_pygame_icon_before_window(scene)
    pygame.display.set_mode((scene.width, scene.height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption(f"{scene.title} [space3d: OpenGL]")
    _apply_pygame_icon_after_window(scene)
    ctx = moderngl.create_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
    ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
    prog = ctx.program(
        vertex_shader="""#version 330
            in vec3 in_pos; in vec3 in_norm; in vec2 in_uv;
            uniform mat4 u_mvp; uniform mat4 u_model;
            out vec3 v_world_pos; out vec3 v_norm; out vec2 v_uv;
            void main() {
                vec4 wp = u_model * vec4(in_pos, 1.0);
                v_world_pos = wp.xyz; v_norm = normalize(mat3(u_model) * in_norm); v_uv = in_uv;
                gl_Position = u_mvp * vec4(in_pos, 1.0);
            }""",
        fragment_shader="""#version 330
            in vec3 v_world_pos; in vec3 v_norm; in vec2 v_uv;
            uniform vec3 u_color; uniform float u_alpha; uniform float u_reflectance; uniform int u_mat_mode;
            uniform vec3 u_cam_pos; uniform vec3 u_sun_dir; uniform float u_ambient;
            uniform int u_has_tex; uniform vec2 u_uv_scale; uniform vec2 u_uv_offset; uniform sampler2D u_tex;
            uniform int u_light_count; uniform vec3 u_light_pos[8]; uniform vec3 u_light_col[8]; uniform vec2 u_light_ri[8];
            out vec4 f_color;
            void main() {
                vec4 base = vec4(u_color, u_alpha);
                if (u_has_tex == 1) { vec4 ts = texture(u_tex, v_uv * u_uv_scale + u_uv_offset); base = vec4(base.rgb * ts.rgb, base.a * ts.a); }
                if (u_mat_mode == 2 || u_mat_mode == 3) { f_color = vec4(min(vec3(1.0), base.rgb * ((u_mat_mode == 3) ? 1.18 : 1.10)), base.a); return; }
                vec3 N = normalize(v_norm); vec3 V = normalize(u_cam_pos - v_world_pos);
                if (dot(N, V) < 0.0) N = -N;
                vec3 L = normalize(u_sun_dir); float ndotl = max(0.0, dot(N, L));
                float diff = (u_mat_mode == 1) ? (u_ambient + (1.0 - u_ambient) * (ndotl * 0.65 + 0.35)) : (u_ambient + (1.0 - u_ambient) * ndotl);
                vec3 lit = base.rgb * diff;
                float refl = (u_mat_mode == 4) ? 0.0 : u_reflectance;
                if (refl > 0.0) { vec3 H = normalize(L + V); float sh = (u_mat_mode == 5) ? 48.0 : ((u_mat_mode == 1) ? 28.0 : 16.0); lit += vec3(pow(max(0.0, dot(N, H)), sh) * refl * 0.9); }
                if (u_mat_mode == 5) { float fr = pow(1.0 - max(0.0, dot(N, V)), 3.0) * (0.35 + refl * 0.5); lit += vec3(0.85, 0.92, 1.0) * fr; }
                for (int i = 0; i < u_light_count; i++) {
                    vec3 d = u_light_pos[i] - v_world_pos; float dist = length(d); float rng = u_light_ri[i].x;
                    if (dist < rng && dist > 0.0001) {
                        float att = pow(1.0 - dist / rng, 2.0) * u_light_ri[i].y; vec3 ld = d / dist;
                        lit += base.rgb * u_light_col[i] * max(0.0, dot(N, ld)) * att;
                        if (refl > 0.0) { vec3 hv = normalize(ld + V); lit += u_light_col[i] * pow(max(0.0, dot(N, hv)), 20.0) * refl * att * 0.6; }
                    }
                }
                f_color = vec4(min(vec3(1.0), lit), base.a);
            }""",
    )
    sky_prog = ctx.program(
        vertex_shader="#version 330\nin vec2 in_pos; out vec2 v_uv; void main(){ v_uv=in_pos*0.5+0.5; gl_Position=vec4(in_pos,0.9999,1.0); }",
        fragment_shader="#version 330\nin vec2 v_uv; uniform int u_has_img; uniform sampler2D u_sky_tex; uniform vec3 u_top; uniform vec3 u_bot; out vec4 f_color; void main(){ f_color=(u_has_img==1)?texture(u_sky_tex,vec2(v_uv.x,1.0-v_uv.y)):vec4(mix(u_bot,u_top,v_uv.y),1.0); }",
    )
    sky_vao = ctx.simple_vertex_array(sky_prog, ctx.buffer(np.array([-1,-1,1,-1,-1,1,-1,1,1,-1,1,1], dtype="f4").tobytes()), "in_pos")
    tex_cache = {}
    def get_gl_tex(tex):
        if id(tex) not in tex_cache:
            gt = ctx.texture((tex.width, tex.height), 4, tex.pixels); gt.build_mipmaps(); tex_cache[id(tex)] = gt
        return tex_cache[id(tex)]
    mat_index = {"None": 0, "Smooth": 1, "Neon": 2, "Shiny": 3, "Straight": 4, "Glass": 5}
    clock = pygame.time.Clock()
    scene.running = True
    frame = 0
    while scene.running:
        dt = min(0.05, clock.tick(int(scene.target_fps)) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: scene.running = False
            elif ev.type == pygame.KEYDOWN:
                scene._keys_down.add(pygame.key.name(ev.key).upper())
                if ev.key == pygame.K_ESCAPE: scene.running = False
            elif ev.type == pygame.KEYUP: scene._keys_down.discard(pygame.key.name(ev.key).upper())
        step_scene_physics(scene, dt)
        if on_update_fn is not None: on_update_fn(dt)
        if getattr(scene, "_icon_dirty", False): _apply_pygame_icon_after_window(scene)
        ctx.clear(scene.bg_color.r, scene.bg_color.g, scene.bg_color.b, 1.0)
        if scene.skybox is not None:
            ctx.depth_mask = False; ctx.disable(moderngl.DEPTH_TEST)
            if scene.skybox.image is not None:
                get_gl_tex(scene.skybox.image).use(0); sky_prog["u_has_img"].value = 1; sky_prog["u_sky_tex"].value = 0
            else:
                sky_prog["u_has_img"].value = 0
                sky_prog["u_top"].value = (scene.skybox.top_color.r, scene.skybox.top_color.g, scene.skybox.top_color.b)
                sky_prog["u_bot"].value = (scene.skybox.bottom_color.r, scene.skybox.bottom_color.g, scene.skybox.bottom_color.b)
            sky_vao.render(); ctx.enable(moderngl.DEPTH_TEST); ctx.depth_mask = True
        cam = scene.camera; cm = euler_to_matrix(cam.rotation)
        view = np.eye(4, dtype="f4")
        for r in range(3):
            for c in range(3): view[r, c] = cm[c][r]
        cp = cam.position
        for r in range(3): view[r, 3] = -(view[r, 0]*cp.x + view[r, 1]*cp.y + view[r, 2]*cp.z)
        aspect = scene.width / max(1.0, float(scene.height))
        f = 1.0 / math.tan(math.radians(cam.fov) * 0.5)
        n, fa = cam.near, cam.far
        proj = np.zeros((4, 4), dtype="f4")
        proj[0,0], proj[1,1], proj[2,2], proj[2,3], proj[3,2] = f/aspect, f, (fa+n)/(fa-n), -(2.0*fa*n)/(fa-n), 1.0
        vp = proj @ view
        sl = _collect_shiny_lights(scene.objects)[:8]
        lpos_arr, lcol_arr, lri_arr = [(0.0,0.0,0.0)]*8, [(0.0,0.0,0.0)]*8, [(1.0,0.0)]*8
        for idx, (lp, lc, lr, li) in enumerate(sl): lpos_arr[idx], lcol_arr[idx], lri_arr[idx] = (lp.x,lp.y,lp.z), lc, (lr,li)
        prog["u_cam_pos"].value = (cp.x, cp.y, cp.z)
        sd = scene.sun_direction.normalize()
        prog["u_sun_dir"].value = (sd.x, sd.y, sd.z)
        prog["u_ambient"].value = float(scene.ambient_light)
        prog["u_light_count"].value = len(sl); prog["u_light_pos"].value = lpos_arr; prog["u_light_col"].value = lcol_arr; prog["u_light_ri"].value = lri_arr
        draw_list = sorted([o for o in scene.objects if o.visible and o.transparency < 0.99], key=lambda o: (o.transparency > 0.01, -o.position.distance(cp)))
        for obj in draw_list:
            mesh, verts = obj.mesh, obj.current_local_vertices()
            if not verts or not mesh.faces: continue
            rm = euler_to_matrix(obj.rotation); model = np.eye(4, dtype="f4"); sc = obj.scale
            for r in range(3):
                model[r,0], model[r,1], model[r,2] = rm[r][0]*sc.x, rm[r][1]*sc.y, rm[r][2]*sc.z
            model[0,3], model[1,3], model[2,3] = obj.position.x, obj.position.y, obj.position.z
            prog["u_mvp"].write((vp @ model).T.tobytes()); prog["u_model"].write(model.T.tobytes())
            prog["u_color"].value = (obj.color.r, obj.color.g, obj.color.b)
            prog["u_alpha"].value = max(0.0, min(1.0, 1.0 - obj.transparency))
            prog["u_reflectance"].value = obj.effective_reflectance
            prog["u_mat_mode"].value = mat_index.get(obj.material, 0)
            prog["u_uv_scale"].value = (obj.texture_scale.x, obj.texture_scale.y)
            prog["u_uv_offset"].value = (obj.texture_offset.x, obj.texture_offset.y)
            if obj.texture is not None: get_gl_tex(obj.texture).use(0); prog["u_has_tex"].value = 1; prog["u_tex"].value = 0
            else: prog["u_has_tex"].value = 0
            vdata = []
            use_vn = obj.material in ("Smooth", "Glass") and len(mesh.vertex_normals) == len(verts)
            has_fuv = len(mesh.face_uvs) == len(mesh.faces) and len(mesh.uvs) > 0
            for fi, (i0, i1, i2) in enumerate(mesh.faces):
                fn = (verts[i1] - verts[i0]).cross(verts[i2] - verts[i0]).normalize()
                uids = mesh.face_uvs[fi] if has_fuv else (0, 0, 0)
                for k, vi in enumerate((i0, i1, i2)):
                    vv, nn = verts[vi], (mesh.vertex_normals[vi] if use_vn else fn)
                    uv = mesh.uvs[uids[k]] if has_fuv else None
                    vdata.extend((vv.x, vv.y, vv.z, nn.x, nn.y, nn.z, uv.x if uv else 0.0, uv.y if uv else 0.0))
            vbo = ctx.buffer(np.array(vdata, dtype="f4").tobytes())
            vao = ctx.simple_vertex_array(prog, vbo, "in_pos", "in_norm", "in_uv")
            ctx.wireframe = bool(scene.wireframe); vao.render(); vao.release(); vbo.release()
        pygame.display.flip()
        frame += 1
        if scene.max_frames and frame >= scene.max_frames: break
    pygame.quit()


def _run_tkinter(scene, on_update_fn) -> None:
    import tkinter as tk
    root = tk.Tk()
    root.title(f"{scene.title} [space3d: tkinter]")
    _apply_tkinter_icon(root, scene)
    canvas = tk.Canvas(root, width=scene.width, height=scene.height, bg=scene.bg_color.to_hex(), highlightthickness=0)
    canvas.pack()
    sky_photo = None
    if scene.skybox is not None and scene.skybox.image is not None:
        try:
            from PIL import Image, ImageTk
            sky_photo = ImageTk.PhotoImage(Image.frombytes("RGBA", (scene.skybox.image.width, scene.skybox.image.height), scene.skybox.image.pixels).resize((scene.width, scene.height)))
        except Exception:
            sky_photo = None
    root.bind("<KeyPress>", lambda ev: (scene._keys_down.add(ev.keysym.upper()), (setattr(scene, "running", False), root.destroy()) if ev.keysym == "Escape" else None))
    root.bind("<KeyRelease>", lambda ev: scene._keys_down.discard(ev.keysym.upper()))
    root.protocol("WM_DELETE_WINDOW", lambda: (setattr(scene, "running", False), root.destroy()))
    scene.running = True
    last_t = time.monotonic()
    frame_ms = max(8, int(1000 / max(1.0, float(scene.target_fps))))
    st = {"frames": 0}
    def tick():
        nonlocal last_t
        if not scene.running: return
        now = time.monotonic(); dt = min(0.05, max(0.001, now - last_t)); last_t = now
        step_scene_physics(scene, dt)
        if on_update_fn is not None: on_update_fn(dt)
        if getattr(scene, "_icon_dirty", False): _apply_tkinter_icon(root, scene)
        canvas.delete("all")
        if sky_photo is not None: canvas.create_image(0, 0, anchor="nw", image=sky_photo)
        elif scene.skybox is not None:
            bh = max(1, (scene.height + 15) // 16)
            for i in range(16):
                c = scene.skybox.top_color.lerp(scene.skybox.bottom_color, i / 15.0)
                canvas.create_rectangle(0, i * bh, scene.width, (i + 1) * bh, fill=c.to_hex(), outline="")
        for tri in project_scene_triangles(scene, scene.width, scene.height):
            pts = tri["pts"]; flat = [pts[0][0], pts[0][1], pts[1][0], pts[1][1], pts[2][0], pts[2][1]]
            r, g, b = tri["rgb"]; hx = f"#{r:02X}{g:02X}{b:02X}"; a = tri["alpha"]
            if tri["wireframe"]: canvas.create_polygon(flat, fill="", outline=hx)
            elif a < 0.85: canvas.create_polygon(flat, fill=hx, outline=hx if tri["material"] == "Glass" else "", stipple="gray25" if a < 0.38 else ("gray50" if a < 0.65 else "gray75"))
            else: canvas.create_polygon(flat, fill=hx, outline="")
        st["frames"] += 1
        if scene.max_frames and st["frames"] >= scene.max_frames: scene.running = False; root.destroy(); return
        root.after(frame_ms, tick)
    root.after(1, tick)
    root.mainloop()


def _run_terminal(scene, on_update_fn) -> None:
    cols, rows = min(80, max(32, scene.width // 10)), min(32, max(16, scene.height // 20))
    scene.running = True
    dt = 1.0 / max(1.0, min(30.0, float(scene.target_fps)))
    out = scene.interp.stdout if scene.interp is not None else sys.stdout
    out.write("\033[2m[space3d] Terminal 3D preview (for GPU OpenGL + audio, run: olitin pip install pygame moderngl pillow)\033[0m\n")
    for _ in range(scene.max_frames or 60):
        if not scene.running: break
        step_scene_physics(scene, dt)
        if on_update_fn is not None: on_update_fn(dt)
        out.write("\033[H" + render_terminal_frame(scene, cols=cols, rows=rows) + "\n")
        out.flush()
        time.sleep(dt)
