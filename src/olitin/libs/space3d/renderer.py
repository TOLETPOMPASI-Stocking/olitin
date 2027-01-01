"""Multi-backend 3D + 2D GUI + Particle Renderer for space3d v0.5.6."""

import ctypes
import math
import os
from pathlib import Path
import sys
import time

from olitin.libs.space3d.gui import (
    UICorner, UIGradient, UIShadow, UIStroke,
    _get_cached_text, render_gui_to_pygame_surface, render_gui_to_tkinter,
)
from olitin.libs.space3d.input import matches_keybind, normalize_key_name
from olitin.libs.space3d.math3d import Vec2, Vec3, basis_vectors, euler_to_matrix, mat_mul_vec3, mat_transpose_mul_vec3
from olitin.libs.space3d.particles import ParticleEmitter2D, ParticleEmitter3D, draw_single_2d_particle_pygame, render_ui_particles_pygame
from olitin.libs.space3d.physics import Object3D, step_scene_physics
from olitin.libs.space3d.textures import AnimatedTexture, Skybox


def _default_olitin_icon_paths() -> tuple[Path | None, Path | None]:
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

    if getattr(scene, "icon_texture", None) is not None:
        tex = scene.icon_texture
        return pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA").convert_alpha()

    ico_default, png_default = _default_olitin_icon_paths()
    candidates: list[Path] = []
    if getattr(scene, "icon_path", None):
        candidates.append(Path(scene.icon_path))
    else:
        if png_default is not None: candidates.append(png_default)
        if ico_default is not None: candidates.append(ico_default)

    for cand in candidates:
        if not cand.is_file(): continue
        try:
            from PIL import Image
            img = Image.open(cand).convert("RGBA")
            if img.width > 128 or img.height > 128: img = img.resize((64, 64))
            return pygame.image.frombuffer(img.tobytes(), img.size, "RGBA")
        except Exception:
            pass
        try:
            tex = Texture.load(cand)
            return pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA")
        except Exception:
            pass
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
        if h_small: user32.SendMessageW(hwnd, 0x0080, 0, h_small)
        if h_big: user32.SendMessageW(hwnd, 0x0080, 1, h_big)
    except Exception:
        pass


def _apply_pygame_icon_before_window(scene) -> None:
    try:
        import pygame
        surf = _load_pygame_icon_surface(scene)
        if surf is not None: pygame.display.set_icon(surf)
    except Exception:
        pass


def _ensure_pygame_window_visible() -> None:
    """Force-show and focus the newly created Pygame/SDL2 window (guards against parent STARTF_USESHOWWINDOW=SW_HIDE on Windows)."""
    try:
        import pygame
        try:
            from pygame._sdl2.video import Window as _SdlWindow
            w = _SdlWindow.from_display_module()
            w.show()
            w.focus()
        except Exception:
            pass
        if os.name == "nt":
            hwnd = pygame.display.get_wm_info().get("window")
            if hwnd:
                ctypes.windll.user32.ShowWindow(int(hwnd), 5)  # SW_SHOW
                ctypes.windll.user32.SetForegroundWindow(int(hwnd))
    except Exception:
        pass


def _apply_pygame_icon_after_window(scene) -> None:
    try:
        import pygame
        surf = _load_pygame_icon_surface(scene)
        if surf is not None: pygame.display.set_icon(surf)
        ico_target: Path | None = None
        if getattr(scene, "icon_texture", None) is None:
            if getattr(scene, "icon_path", None):
                p = Path(scene.icon_path)
                if p.suffix.lower() == ".ico" and p.is_file(): ico_target = p
            else:
                ico_target, _ = _default_olitin_icon_paths()
        if ico_target is not None:
            hwnd = pygame.display.get_wm_info().get("window")
            if hwnd: _apply_win32_ico(int(hwnd), ico_target)
    except Exception:
        pass
    scene._icon_dirty = False


def _apply_tkinter_icon(root, scene) -> None:
    ico_default, png_default = _default_olitin_icon_paths()
    if getattr(scene, "icon_texture", None) is not None:
        try:
            from PIL import Image, ImageTk
            tex = scene.icon_texture
            photo = ImageTk.PhotoImage(Image.frombytes("RGBA", (tex.width, tex.height), tex.pixels))
            root._olitin_icon_ref = photo; root.iconphoto(True, photo); scene._icon_dirty = False; return
        except Exception:
            pass
    custom = Path(scene.icon_path) if getattr(scene, "icon_path", None) else None
    ico_p = custom if (custom and custom.suffix.lower() == ".ico" and custom.is_file()) else (None if custom else ico_default)
    if os.name == "nt" and ico_p is not None and ico_p.is_file():
        try: root.iconbitmap(str(ico_p)); scene._icon_dirty = False; return
        except Exception: pass
    img_p = custom if (custom and custom.is_file()) else png_default
    if img_p is not None and img_p.is_file():
        try:
            from PIL import Image, ImageTk
            photo = ImageTk.PhotoImage(Image.open(img_p).convert("RGBA"))
            root._olitin_icon_ref = photo; root.iconphoto(True, photo)
        except Exception:
            pass
    scene._icon_dirty = False


def _sync_pygame_mouse_and_cursor(scene) -> None:
    import pygame
    m = scene.mouse
    if m._visibility_dirty:
        try: pygame.mouse.set_visible(m.visible)
        except Exception: pass
        m._visibility_dirty = False
    if m._cursor_dirty:
        try:
            cmap = {
                "arrow": pygame.SYSTEM_CURSOR_ARROW,
                "hand": pygame.SYSTEM_CURSOR_HAND,
                "crosshair": pygame.SYSTEM_CURSOR_CROSSHAIR,
                "ibeam": pygame.SYSTEM_CURSOR_IBEAM,
                "wait": pygame.SYSTEM_CURSOR_WAIT,
                "sizeall": pygame.SYSTEM_CURSOR_SIZEALL,
            }
            if m.cursor.lower() in cmap:
                pygame.mouse.set_cursor(cmap[m.cursor.lower()])
        except Exception:
            pass
        m._cursor_dirty = False
    if m._pending_warp is not None:
        try: pygame.mouse.set_pos((int(m._pending_warp.x), int(m._pending_warp.y)))
        except Exception: pass
        m._pending_warp = None


def _handle_pygame_events(scene) -> None:
    import pygame

    scene._begin_frame_input()
    m = scene.mouse

    win_resized_ev = getattr(pygame, "WINDOWRESIZED", -1)
    locked_motion_pos = None
    win_sizechg_ev = getattr(pygame, "WINDOWSIZECHANGED", -1)

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            scene.running = False
        elif ev.type == pygame.VIDEORESIZE:
            scene.width = max(64, int(ev.w))
            scene.height = max(64, int(ev.h))
        elif ev.type in (win_resized_ev, win_sizechg_ev):
            nw = getattr(ev, "x", getattr(ev, "w", 0))
            nh = getattr(ev, "y", getattr(ev, "h", 0))
            if nw >= 64 and nh >= 64:
                scene.width = int(nw)
                scene.height = int(nh)
        elif ev.type == pygame.KEYDOWN:
            key = normalize_key_name(pygame.key.name(ev.key))
            scene._record_key_down(key)
            if matches_keybind(scene.close_keybind, key, scene._keys_down):
                scene.running = False
                continue
            if ev.key == pygame.K_BACKSPACE:
                scene.gui.process_text_input(special="BACKSPACE")
            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                scene.gui.process_text_input(special="ENTER")
            elif ev.unicode:
                scene.gui.process_text_input(char=ev.unicode)
        elif ev.type == pygame.KEYUP:
            key = normalize_key_name(pygame.key.name(ev.key))
            scene._record_key_up(key)
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if hasattr(ev, "pos") and m.behavior == "Default":
                m.position = Vec2(float(ev.pos[0]), float(ev.pos[1]))
            if ev.button in (1, 2, 3):
                b = m.record_down(ev.button)
                scene._fire_mouse_down(b, m.position)
                if b == "left" and scene.touch.simulate_with_mouse:
                    scene.touch.record_down(0, m.position.x, m.position.y)
        elif ev.type == pygame.MOUSEBUTTONUP:
            if hasattr(ev, "pos") and m.behavior == "Default":
                m.position = Vec2(float(ev.pos[0]), float(ev.pos[1]))
            if ev.button in (1, 2, 3):
                b = m.record_up(ev.button)
                scene._fire_mouse_up(b, m.position)
                if b == "left" and scene.touch.simulate_with_mouse:
                    scene.touch.record_up(0, m.position.x, m.position.y)
        elif ev.type == pygame.MOUSEWHEEL:
            m.wheel += float(ev.y)
            scene._fire_mouse_wheel(float(ev.y))
        elif ev.type == getattr(pygame, "FINGERDOWN", -1):
            scene.touch.record_down(ev.finger_id, float(ev.x) * scene.width, float(ev.y) * scene.height)
        elif ev.type == getattr(pygame, "FINGERMOTION", -1):
            scene.touch.record_move(
                ev.finger_id,
                float(ev.x) * scene.width,
                float(ev.y) * scene.height,
                float(ev.dx) * scene.width,
                float(ev.dy) * scene.height,
            )
        elif ev.type == getattr(pygame, "FINGERUP", -1):
            scene.touch.record_up(ev.finger_id, float(ev.x) * scene.width, float(ev.y) * scene.height)
        elif ev.type == pygame.MOUSEMOTION:
            if m.behavior in ("LockCenter", "LockCurrent"):
                locked_motion_pos = (int(ev.pos[0]), int(ev.pos[1]))
            else:
                m.record_motion(ev.pos[0], ev.pos[1], ev.rel[0], ev.rel[1])
                scene._fire_mouse_move(m.position, Vec2(float(ev.rel[0]), float(ev.rel[1])))
                if scene.touch.simulate_with_mouse and m.is_down("left"):
                    scene.touch.record_move(0, m.position.x, m.position.y, float(ev.rel[0]), float(ev.rel[1]))

    if m.behavior in ("LockCenter", "LockCurrent"):
        if m.behavior == "LockCenter":
            ax, ay = scene.width // 2, scene.height // 2
            m._lock_anchor = Vec2(float(ax), float(ay))
        else:
            la = m._lock_anchor or m.position
            ax, ay = int(round(la.x)), int(round(la.y))
        anchor = Vec2(float(ax), float(ay))
        m.position = anchor

        if m._discard_next_motion:
            m._discard_next_motion = False
            if pygame.mouse.get_focused():
                try:
                    pygame.mouse.set_pos((ax, ay))
                except Exception:
                    pass
        elif locked_motion_pos is not None and pygame.mouse.get_focused():
            lx, ly = locked_motion_pos
            dx = float(lx - ax)
            dy = float(ly - ay)
            if dx != 0.0 or dy != 0.0:
                m.delta = m.delta + Vec2(dx, dy)
                scene._fire_mouse_move(anchor, Vec2(dx, dy))
                try:
                    pygame.mouse.set_pos((ax, ay))
                except Exception:
                    pass
    elif m.behavior == "Default":
        try:
            mx_now, my_now = pygame.mouse.get_pos()
            m.position = Vec2(float(mx_now), float(my_now))
        except Exception:
            pass

    # Process GUI clicks/hovers/scrolling
    scene.gui.process_pointer(
        m.position.x,
        m.position.y,
        m.was_pressed("left"),
        m.was_released("left"),
        m.wheel,
    )
    _sync_pygame_mouse_and_cursor(scene)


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


def _iter_renderable_objects(scene):
    for obj in scene.objects:
        if obj.visible and obj.render and obj.transparency < 0.99:
            yield obj
    for em in scene.emitters:
        if isinstance(em, ParticleEmitter3D) and em.render and not em.is_ui_mode:
            yield from em.make_temp_world_objects()


def _collect_shiny_lights(objects) -> list[tuple[Vec3, tuple[float, float, float], float, float]]:
    return [
        (o.position, (o.color.r, o.color.g, o.color.b), o.light_range, o.light_intensity)
        for o in objects
        if o.visible and o.render and o.material == "Shiny" and o.transparency < 0.99
    ]


def _shade_triangle(scene, obj: Object3D, world_center: Vec3, normal: Vec3, view_dir: Vec3, sun_dir: Vec3, ambient: float, base_rgb: tuple[float, float, float], shiny_lights, dist_to_cam: float) -> tuple[int, int, int]:
    mat = obj.material
    r, g, b = base_rgb
    if mat in ("Neon", "Shiny"):
        boost = 1.18 if mat == "Shiny" else 1.10
        lit_r, lit_g, lit_b = min(1.0, r * boost), min(1.0, g * boost), min(1.0, b * boost)
    else:
        ndotl = max(0.0, normal.dot(sun_dir))
        if mat == "Smooth":
            diff = ambient + (1.0 - ambient) * (ndotl * 0.65 + 0.35)
        elif mat == "Metal":
            diff = ambient * 0.7 + (1.0 - ambient * 0.7) * (ndotl * 0.85 + 0.15)
        else:
            diff = ambient + (1.0 - ambient) * ndotl
        lit_r, lit_g, lit_b = r * diff, g * diff, b * diff

        refl = obj.effective_reflectance
        if refl > 0.0:
            half_v = (sun_dir + view_dir).normalize()
            sh = 64.0 if mat == "Metal" else (48.0 if mat == "Glass" else (28.0 if mat == "Smooth" else 16.0))
            spec = (max(0.0, normal.dot(half_v)) ** sh) * refl * (1.25 if mat == "Metal" else 0.9)
            if mat == "Metal":
                # Metallic tinted specular reflection
                lit_r += spec * (0.45 + 0.55 * r)
                lit_g += spec * (0.45 + 0.55 * g)
                lit_b += spec * (0.45 + 0.55 * b)
            else:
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
                sp = (max(0.0, normal.dot(hv)) ** 24.0) * refl * atten * (0.9 if mat == "Metal" else 0.6)
                lit_r += lr * sp; lit_g += lg * sp; lit_b += lb * sp

    # Linear Distance Fog
    if scene.fog_enabled:
        span = max(0.01, scene.fog_end - scene.fog_start)
        fog_f = max(0.0, min(1.0, (dist_to_cam - scene.fog_start) / span))
        if fog_f > 0.0:
            fc = scene.fog_color
            lit_r = lit_r * (1.0 - fog_f) + fc.r * fog_f
            lit_g = lit_g * (1.0 - fog_f) + fc.g * fog_f
            lit_b = lit_b * (1.0 - fog_f) + fc.b * fog_f

    return (max(0, min(255, int(lit_r * 255))), max(0, min(255, int(lit_g * 255))), max(0, min(255, int(lit_b * 255))))


def project_scene_triangles(scene, width: int, height: int) -> list[dict]:
    cam = scene.camera
    cam_pos, cam_m = cam.position, euler_to_matrix(cam.rotation)
    aspect = width / max(1.0, float(height))
    f = 1.0 / math.tan(math.radians(cam.fov) * 0.5)
    near = cam.near
    sun_dir = scene.sun_direction.normalize()
    ambient = scene.ambient_light
    all_objs = list(_iter_renderable_objects(scene))
    shiny_lights = _collect_shiny_lights(all_objs)
    projected: list[dict] = []

    for obj in all_objs:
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

        use_smooth = obj.material in ("Smooth", "Glass", "Metal") and len(mesh.vertex_normals) == len(local_verts)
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
            to_cam = cam_pos - center
            dist_cam = to_cam.length
            view_dir = to_cam.normalize()
            if scene.backface_culling and not obj.double_sided and alpha > 0.99 and face_n.dot(view_dir) < -0.05:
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

            rgb = _shade_triangle(scene, obj, center, n, view_dir, sun_dir, ambient, base_rgb, shiny_lights, dist_cam)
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
        if min_x > max_x or min_y > max_y: continue
        area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if abs(area) < 1e-4: continue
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
        scene.fps = float(scene.target_fps)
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


def _pygame_display_flags(scene, opengl: bool = False) -> int:
    import pygame
    flags = (pygame.OPENGL | pygame.DOUBLEBUF) if opengl else 0
    if scene.fullscreen:
        flags |= pygame.FULLSCREEN
    elif scene.resizable:
        flags |= pygame.RESIZABLE
    return flags



def _get_real_window_size(pygame, sdl_win) -> tuple[int, int] | None:
    """Return the live OS window size in pixels (unlike `get_surface().get_size()`, never stale after SDL2 resize)."""
    if sdl_win is not None:
        try:
            cw, ch = sdl_win.size
            if cw >= 64 and ch >= 64:
                return int(cw), int(ch)
        except Exception:
            pass
    try:
        cw, ch = pygame.display.get_window_size()
        if cw >= 64 and ch >= 64:
            return int(cw), int(ch)
    except Exception:
        pass
    try:
        surf = pygame.display.get_surface()
        if surf is not None:
            sw, sh = surf.get_size()
            if sw >= 64 and sh >= 64:
                return int(sw), int(sh)
    except Exception:
        pass
    return None


def _apply_live_window_state(scene, last_fs: bool, is_opengl: bool) -> bool:
    """Apply live `fullscreen`, `maximized`, and `setResolution(w, h)` cleanly without breaking OpenGL or UI mouse hitboxes."""
    import pygame

    sdl_win = None
    try:
        from pygame._sdl2.video import Window as _SdlWindow
        sdl_win = _SdlWindow.from_display_module()
    except Exception:
        sdl_win = None

    changed_window = False

    # 1. Fullscreen toggle (borderless desktop fullscreen preserves OpenGL VBOs/textures!)
    if scene.fullscreen != last_fs:
        changed_window = True
        if is_opengl and sdl_win is not None:
            try:
                if scene.fullscreen:
                    cur_sz = _get_real_window_size(pygame, sdl_win)
                    if cur_sz is not None:
                        scene._windowed_size = cur_sz
                    sdl_win.set_fullscreen(True)
                else:
                    sdl_win.set_windowed()
                    w, h = scene._windowed_size
                    sdl_win.size = (int(w), int(h))
                last_fs = scene.fullscreen
            except Exception:
                pygame.display.set_mode((scene.width, scene.height), _pygame_display_flags(scene, is_opengl))
                last_fs = scene.fullscreen
        else:
            pygame.display.set_mode((scene.width, scene.height), _pygame_display_flags(scene, is_opengl))
            last_fs = scene.fullscreen

    # 2. Maximize / Restore (Ekranı Kapla)
    if getattr(scene, "_pending_maximized", None) is not None:
        want_max = bool(scene._pending_maximized)
        scene._pending_maximized = None
        changed_window = True
        done = False
        if sdl_win is not None:
            try:
                if want_max:
                    sdl_win.set_windowed()
                    sdl_win.maximize()
                else:
                    sdl_win.restore()
                done = True
            except Exception:
                pass
        if not done and os.name == "nt":
            try:
                hwnd = pygame.display.get_wm_info().get("window")
                if hwnd:
                    ctypes.windll.user32.ShowWindow(int(hwnd), 3 if want_max else 9)
            except Exception:
                pass

    # 3. Resolution change (`scene.setResolution(w, h)`)
    if getattr(scene, "_pending_resize", None) is not None:
        nw, nh = scene._pending_resize
        scene._pending_resize = None
        changed_window = True
        if is_opengl and sdl_win is not None:
            try:
                if not scene.fullscreen:
                    sdl_win.restore()
                    sdl_win.set_windowed()
                    sdl_win.size = (int(nw), int(nh))
            except Exception:
                pygame.display.set_mode((int(nw), int(nh)), _pygame_display_flags(scene, is_opengl))
        else:
            pygame.display.set_mode((int(nw), int(nh)), _pygame_display_flags(scene, is_opengl))

    # Sync `scene.width, scene.height` with the TRUE live SDL2 window size (NEVER stale `get_surface().get_size()`!)
    real_sz = _get_real_window_size(pygame, sdl_win)
    if real_sz is not None:
        rw, rh = real_sz
        if rw != scene.width or rh != scene.height:
            scene.width, scene.height = rw, rh
            changed_window = True
            if not is_opengl:
                try:
                    surf = pygame.display.get_surface()
                    if surf is None or surf.get_size() != (rw, rh):
                        pygame.display.set_mode((rw, rh), _pygame_display_flags(scene, False))
                except Exception:
                    pass

    if changed_window:
        scene.gui.update_layout()
        if scene.mouse.behavior == "LockCenter":
            ax, ay = scene.width // 2, scene.height // 2
            scene.mouse._lock_anchor = Vec2(float(ax), float(ay))
            scene.mouse._pending_warp = scene.mouse._lock_anchor
            scene.mouse._discard_next_motion = True

    return last_fs


def _run_pygame(scene, on_update_fn) -> None:
    import pygame
    pygame.init()
    _apply_pygame_icon_before_window(scene)
    screen = pygame.display.set_mode((scene.width, scene.height), _pygame_display_flags(scene, False))
    pygame.display.set_caption(f"{scene.title} [space3d: pygame]")
    _apply_pygame_icon_after_window(scene)
    _ensure_pygame_window_visible()
    clock = pygame.time.Clock()
    scene.running = True
    frame = 0
    last_title = scene.title
    last_fs = scene.fullscreen

    sky_surf = None
    if scene.skybox is not None and scene.skybox.image is not None:
        img = scene.skybox.image
        sky_surf = pygame.transform.smoothscale(pygame.image.frombuffer(img.pixels, (img.width, img.height), "RGBA"), (scene.width, scene.height))

    while scene.running:
        dt = min(0.05, clock.tick(int(scene.target_fps)) / 1000.0)
        scene.fps = float(clock.get_fps()) or (1.0 / max(1e-4, dt))
        _handle_pygame_events(scene)
        if not scene.running:
            break

        if scene.title != last_title:
            pygame.display.set_caption(f"{scene.title} [space3d: pygame]")
            last_title = scene.title
        last_fs = _apply_live_window_state(scene, last_fs, False)
        screen = pygame.display.get_surface() or screen

        step_scene_physics(scene, dt)
        if on_update_fn is not None:
            on_update_fn(dt)
        _sync_pygame_mouse_and_cursor(scene)
        if getattr(scene, "_icon_dirty", False):
            _apply_pygame_icon_after_window(scene)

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

        # Interleave 3D triangles and world-space 2D particles by depth `z` (painter's algorithm)
        draw_items: list[tuple[float, int, object]] = [
            (tri["z"], 0, tri) for tri in project_scene_triangles(scene, scene.width, scene.height)
        ]
        for em in scene.emitters:
            if isinstance(em, ParticleEmitter2D) and em.render and not em.is_ui_mode:
                for it in em.iter_render_items():
                    draw_items.append((it[6], 1, (em, it)))
        draw_items.sort(key=lambda item: item[0], reverse=True)

        for _z, kind, payload in draw_items:
            if kind == 0:
                tri = payload
                pts, (r, g, b), a = tri["pts"], tri["rgb"], tri["alpha"]
                if tri["wireframe"]: pygame.draw.polygon(screen, (r, g, b), pts, 1)
                elif a >= 0.99: pygame.draw.polygon(screen, (r, g, b), pts)
                else:
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    mx, my = int(min(xs)), int(min(ys))
                    surf = pygame.Surface((max(1, int(max(xs)) - mx + 1), max(1, int(max(ys)) - my + 1)), pygame.SRCALPHA)
                    pygame.draw.polygon(surf, (r, g, b, int(a * 255)), [(p[0] - mx, p[1] - my) for p in pts])
                    screen.blit(surf, (mx, my))
            else:
                em, (sx, sy, sz, col, alpha, rot_deg, _d) = payload
                draw_single_2d_particle_pygame(screen, em, sx, sy, sz, col, alpha, rot_deg)

        # 2D GUI + UI-attached Particles on top!
        render_gui_to_pygame_surface(scene, screen, world_particles_fn=None, ui_particles_fn=lambda s: render_ui_particles_pygame(scene, s))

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
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
    _apply_pygame_icon_before_window(scene)
    pygame.display.set_mode((scene.width, scene.height), _pygame_display_flags(scene, True))
    pygame.display.set_caption(f"{scene.title} [space3d: OpenGL]")
    _apply_pygame_icon_after_window(scene)
    _ensure_pygame_window_visible()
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
            uniform int u_fog_on; uniform vec3 u_fog_col; uniform vec2 u_fog_se;
            out vec4 f_color;
            void main() {
                vec4 base = vec4(u_color, u_alpha);
                if (u_has_tex == 1) { vec4 ts = texture(u_tex, v_uv * u_uv_scale + u_uv_offset); base = vec4(base.rgb * ts.rgb, base.a * ts.a); }
                vec3 lit;
                if (u_mat_mode == 2 || u_mat_mode == 3) {
                    lit = min(vec3(1.0), base.rgb * ((u_mat_mode == 3) ? 1.18 : 1.10));
                } else {
                    vec3 N = normalize(v_norm); vec3 V = normalize(u_cam_pos - v_world_pos);
                    if (dot(N, V) < 0.0) N = -N;
                    vec3 L = normalize(u_sun_dir); float ndotl = max(0.0, dot(N, L));
                    float diff = (u_mat_mode == 1) ? (u_ambient + (1.0 - u_ambient) * (ndotl * 0.65 + 0.35))
                               : ((u_mat_mode == 6) ? (u_ambient * 0.7 + (1.0 - u_ambient * 0.7) * (ndotl * 0.85 + 0.15))
                                                    : (u_ambient + (1.0 - u_ambient) * ndotl));
                    lit = base.rgb * diff;
                    float refl = (u_mat_mode == 4) ? 0.0 : u_reflectance;
                    if (refl > 0.0) {
                        vec3 H = normalize(L + V);
                        float sh = (u_mat_mode == 6) ? 64.0 : ((u_mat_mode == 5) ? 48.0 : ((u_mat_mode == 1) ? 28.0 : 16.0));
                        float sp = pow(max(0.0, dot(N, H)), sh) * refl * ((u_mat_mode == 6) ? 1.25 : 0.9);
                        lit += (u_mat_mode == 6) ? (sp * (vec3(0.45) + 0.55 * base.rgb)) : vec3(sp);
                    }
                    if (u_mat_mode == 5) {
                        float fr = pow(1.0 - max(0.0, dot(N, V)), 3.0) * (0.35 + refl * 0.5);
                        lit += vec3(0.85, 0.92, 1.0) * fr;
                    }
                    for (int i = 0; i < u_light_count; i++) {
                        vec3 d = u_light_pos[i] - v_world_pos; float dist = length(d); float rng = u_light_ri[i].x;
                        if (dist < rng && dist > 0.0001) {
                            float att = pow(1.0 - dist / rng, 2.0) * u_light_ri[i].y; vec3 ld = d / dist;
                            lit += base.rgb * u_light_col[i] * max(0.0, dot(N, ld)) * att;
                            if (refl > 0.0) {
                                vec3 hv = normalize(ld + V);
                                lit += u_light_col[i] * pow(max(0.0, dot(N, hv)), 24.0) * refl * att * ((u_mat_mode == 6) ? 0.9 : 0.6);
                            }
                        }
                    }
                }
                if (u_fog_on == 1) {
                    float dcam = length(u_cam_pos - v_world_pos);
                    float ff = clamp((dcam - u_fog_se.x) / max(0.01, u_fog_se.y - u_fog_se.x), 0.0, 1.0);
                    lit = mix(lit, u_fog_col, ff);
                }
                f_color = vec4(min(vec3(1.0), lit), base.a);
            }""",
    )
    sky_prog = ctx.program(
        vertex_shader="#version 330\nin vec2 in_pos; out vec2 v_uv; void main(){ v_uv=in_pos*0.5+0.5; gl_Position=vec4(in_pos,0.9999,1.0); }",
        fragment_shader="#version 330\nin vec2 v_uv; uniform int u_has_img; uniform sampler2D u_sky_tex; uniform vec3 u_top; uniform vec3 u_bot; out vec4 f_color; void main(){ f_color=(u_has_img==1)?texture(u_sky_tex,vec2(v_uv.x,1.0-v_uv.y)):vec4(mix(u_bot,u_top,v_uv.y),1.0); }",
    )
    ui_prog = ctx.program(
        vertex_shader="#version 330\nin vec2 in_pos; out vec2 v_uv; void main(){ v_uv=vec2(in_pos.x*0.5+0.5, 1.0-(in_pos.y*0.5+0.5)); gl_Position=vec4(in_pos,0.0,1.0); }",
        fragment_shader="#version 330\nin vec2 v_uv; uniform sampler2D u_ui_tex; out vec4 f_color; void main(){ f_color=texture(u_ui_tex, v_uv); }",
    )
    billboard_prog = ctx.program(
        vertex_shader="""#version 330
            in vec2 in_corner;
            uniform mat4 u_vp;
            uniform vec3 u_center;
            uniform vec3 u_cam_right;
            uniform vec3 u_cam_up;
            uniform float u_size;
            uniform float u_rot;
            out vec2 v_uv;
            out vec3 v_world_pos;
            void main() {
                float c = cos(u_rot);
                float s = sin(u_rot);
                vec2 rc = vec2(in_corner.x * c - in_corner.y * s,
                               in_corner.x * s + in_corner.y * c);
                vec3 wp = u_center + (u_cam_right * rc.x + u_cam_up * rc.y) * u_size;
                v_world_pos = wp;
                v_uv = vec2(in_corner.x + 0.5, 0.5 - in_corner.y);
                gl_Position = u_vp * vec4(wp, 1.0);
            }""",
        fragment_shader="""#version 330
            in vec2 v_uv;
            in vec3 v_world_pos;
            uniform vec3 u_color;
            uniform float u_alpha;
            uniform int u_has_tex;
            uniform int u_shape;
            uniform sampler2D u_tex;
            uniform int u_fog_on;
            uniform vec3 u_fog_col;
            uniform vec2 u_fog_se;
            uniform vec3 u_cam_pos;
            out vec4 f_color;
            void main() {
                vec4 col;
                if (u_has_tex == 1) {
                    vec4 ts = texture(u_tex, v_uv);
                    col = vec4(u_color * ts.rgb, u_alpha * ts.a);
                } else if (u_shape == 0) {
                    float d = length(v_uv - vec2(0.5)) * 2.0;
                    if (d > 1.0) discard;
                    float edge = smoothstep(1.0, 0.80, d);
                    col = vec4(u_color, u_alpha * edge);
                } else {
                    col = vec4(u_color, u_alpha);
                }
                if (col.a < 0.01) discard;
                if (u_fog_on == 1) {
                    float dcam = length(u_cam_pos - v_world_pos);
                    float ff = clamp((dcam - u_fog_se.x) / max(0.01, u_fog_se.y - u_fog_se.x), 0.0, 1.0);
                    col.rgb = mix(col.rgb, u_fog_col, ff);
                }
                f_color = col;
            }""",
    )
    gui_prog = ctx.program(
        vertex_shader="""#version 330
            in vec2 in_pos;
            uniform vec2 u_screen;
            uniform vec4 u_rect;
            out vec2 v_uv;
            void main() {
                vec2 px = u_rect.xy + in_pos * u_rect.zw;
                vec2 ndc = vec2((px.x / u_screen.x) * 2.0 - 1.0,
                                1.0 - (px.y / u_screen.y) * 2.0);
                v_uv = in_pos;
                gl_Position = vec4(ndc, 0.0, 1.0);
            }""",
        fragment_shader="""#version 330
            in vec2 v_uv;
            uniform vec2 u_size;
            uniform float u_radius;
            uniform float u_stroke;
            uniform float u_blur;
            uniform int u_mode; // 0=solid, 1=gradient, 2=stroke, 3=shadow, 4=texture
            uniform vec4 u_color_a;
            uniform vec4 u_color_b;
            uniform float u_grad_rot;
            uniform sampler2D u_tex;
            out vec4 f_color;

            float sd_round_box(vec2 p, vec2 b, float r) {
                vec2 q = abs(p) - b + vec2(r);
                return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
            }

            void main() {
                vec2 p = (v_uv - vec2(0.5)) * u_size;
                if (u_mode == 3) {
                    vec2 inner_half = max(vec2(1.0), (u_size - vec2(u_blur * 2.0)) * 0.5);
                    float r = min(u_radius, min(inner_half.x, inner_half.y));
                    float d = sd_round_box(p, inner_half, r);
                    float a = 1.0 - smoothstep(-1.0, max(1.0, u_blur), d);
                    if (a < 0.004) discard;
                    f_color = vec4(u_color_a.rgb, u_color_a.a * a);
                    return;
                }

                vec2 half_sz = max(vec2(0.5), u_size * 0.5);
                float r = min(u_radius, min(half_sz.x, half_sz.y));
                float d = sd_round_box(p, half_sz, r);

                if (u_mode == 2) {
                    float outer_a = 1.0 - smoothstep(-0.5, 0.5, d);
                    float inner_a = smoothstep(-u_stroke - 0.5, -u_stroke + 0.5, d);
                    float a = outer_a * inner_a;
                    if (a < 0.004) discard;
                    f_color = vec4(u_color_a.rgb, u_color_a.a * a);
                    return;
                }

                float mask = (r > 0.25) ? (1.0 - smoothstep(-0.5, 0.5, d)) : 1.0;
                if (mask < 0.004) discard;

                if (u_mode == 4) {
                    vec4 ts = texture(u_tex, v_uv);
                    f_color = vec4(ts.rgb * u_color_a.rgb, ts.a * u_color_a.a * mask);
                    return;
                }

                vec4 col = u_color_a;
                if (u_mode == 1) {
                    vec2 dir = vec2(cos(u_grad_rot), sin(u_grad_rot));
                    float t = clamp(dot(v_uv - vec2(0.5), dir) + 0.5, 0.0, 1.0);
                    col = mix(u_color_a, u_color_b, t);
                }
                f_color = vec4(col.rgb, col.a * mask);
            }""",
    )
    quad_vbo = ctx.buffer(np.array([-1,-1,1,-1,-1,1,-1,1,1,-1,1,1], dtype="f4").tobytes())
    gui_vbo = ctx.buffer(np.array([0,0, 1,0, 0,1, 0,1, 1,0, 1,1], dtype="f4").tobytes())
    bb_vbo = ctx.buffer(np.array([-0.5,-0.5, 0.5,-0.5, -0.5,0.5, -0.5,0.5, 0.5,-0.5, 0.5,0.5], dtype="f4").tobytes())
    sky_vao = ctx.simple_vertex_array(sky_prog, quad_vbo, "in_pos")
    ui_vao = ctx.simple_vertex_array(ui_prog, quad_vbo, "in_pos")
    gui_vao = ctx.simple_vertex_array(gui_prog, gui_vbo, "in_pos")
    bb_vao = ctx.simple_vertex_array(billboard_prog, bb_vbo, "in_corner")

    tex_cache: dict[int, tuple[object, int]] = {}
    def get_gl_tex(tex):
        ver = getattr(tex, "_gl_version", 0)
        entry = tex_cache.get(id(tex))
        if entry is None:
            gt = ctx.texture((tex.width, tex.height), 4, tex.pixels)
            gt.build_mipmaps()
            try:
                gt.anisotropy = 4.0
            except Exception:
                pass
            tex_cache[id(tex)] = (gt, ver)
            return gt
        gt, old_ver = entry
        if ver != old_ver:
            gt.write(tex.pixels)
            gt.build_mipmaps()
            tex_cache[id(tex)] = (gt, ver)
        return gt

    mesh_vao_cache: dict[tuple[int, bool], tuple[object, object]] = {}

    def get_static_vao(mesh, use_vn: bool):
        key = (id(mesh), use_vn)
        cached = mesh_vao_cache.get(key)
        if cached is not None:
            return cached[1]
        verts = mesh.vertices
        has_fuv = len(mesh.face_uvs) == len(mesh.faces) and len(mesh.uvs) > 0
        vdata = []
        for fi, (i0, i1, i2) in enumerate(mesh.faces):
            fn = (verts[i1] - verts[i0]).cross(verts[i2] - verts[i0]).normalize()
            uids = mesh.face_uvs[fi] if has_fuv else (0, 0, 0)
            for k, vi in enumerate((i0, i1, i2)):
                vv, nn = verts[vi], (mesh.vertex_normals[vi] if use_vn else fn)
                uv = mesh.uvs[uids[k]] if has_fuv else None
                vdata.extend((vv.x, vv.y, vv.z, nn.x, nn.y, nn.z, uv.x if uv else 0.0, uv.y if uv else 0.0))
        vbo = ctx.buffer(np.array(vdata, dtype="f4").tobytes())
        vao = ctx.simple_vertex_array(prog, vbo, "in_pos", "in_norm", "in_uv")
        mesh_vao_cache[key] = (vbo, vao)
        return vao

    # Lazy full-screen overlay: ONLY allocated if UI-space particles exist (zero 14MB/frame CPU->GPU stall at 2K/4K!)
    overlay_surf = None
    overlay_tex = None
    overlay_size = (scene.width, scene.height)

    # Small GPU texture cache for rendered GUI text strings (typically ~15 KB uploaded ONCE on text change!)
    text_gl_cache: dict[tuple[str, int, bool, int, int, int], tuple[object, int, int]] = {}

    def get_text_gl_tex(text: str, sz: int, bold: bool, rgb: tuple[int, int, int]):
        key = (text, sz, bold, rgb[0], rgb[1], rgb[2])
        entry = text_gl_cache.get(key)
        if entry is not None:
            return entry
        if len(text_gl_cache) >= 256:
            # Evict oldest quarter cleanly from VRAM
            for k_ev in list(text_gl_cache.keys())[:64]:
                old_t = text_gl_cache.pop(k_ev)[0]
                try:
                    old_t.release()
                except Exception:
                    pass
        ts = _get_cached_text(text, sz, bold, rgb)
        tw, th = ts.get_size()
        raw = pygame.image.tobytes(ts, "RGBA")
        gt = ctx.texture((tw, th), 4, raw)
        gt.filter = (moderngl.LINEAR, moderngl.LINEAR)
        entry = (gt, tw, th)
        text_gl_cache[key] = entry
        return entry

    def draw_gui_gpu():
        elems = scene.gui.all_visible_elements()
        if not elems:
            return
        from olitin.values import Color
        sw, sh = float(scene.width), float(scene.height)
        gui_prog["u_screen"].value = (sw, sh)

        for el in elems:
            if el.kind == "BillboardGui":
                continue
            x, y, w, h = el.abs_rect
            if w <= 0.5 or h <= 0.5:
                continue

            corner = el.get_modifier(UICorner)
            rad = float(min(w * 0.5, h * 0.5, corner.radius)) if corner else 0.0
            shadow = el.get_modifier(UIShadow)
            stroke = el.get_modifier(UIStroke)
            grad = el.get_modifier(UIGradient)
            alpha = max(0.0, min(1.0, 1.0 - el.transparency))

            # 1. UIShadow (soft GPU SDF drop shadow)
            if shadow is not None and alpha > 0.01:
                sa = max(0.0, min(1.0, (1.0 - shadow.transparency) * alpha))
                if sa > 0.01:
                    bl = max(1.0, float(shadow.blur))
                    sx, sy = x + shadow.offset.x - bl, y + shadow.offset.y - bl
                    sw_s, sh_s = w + bl * 2.0, h + bl * 2.0
                    gui_prog["u_mode"].value = 3
                    gui_prog["u_rect"].value = (sx, sy, sw_s, sh_s)
                    gui_prog["u_size"].value = (sw_s, sh_s)
                    gui_prog["u_radius"].value = rad
                    gui_prog["u_blur"].value = bl
                    gui_prog["u_color_a"].value = (shadow.color.r, shadow.color.g, shadow.color.b, sa)
                    gui_vao.render()

            # 2. Background fill (solid / hover / pressed / UIGradient)
            bg_c = el.color
            if el.kind in ("TextButton", "ImageButton"):
                if el._pressed and el.pressed_color is not None:
                    bg_c = el.pressed_color
                elif el._hovered and el.hover_color is not None:
                    bg_c = el.hover_color
                elif el._hovered:
                    bg_c = Color.from_rgb(min(255, bg_c.r255 + 22), min(255, bg_c.g255 + 22), min(255, bg_c.b255 + 22))
            elif el.kind == "ProgressBar":
                bg_c = el.bg_color

            if alpha > 0.004:
                gui_prog["u_rect"].value = (x, y, w, h)
                gui_prog["u_size"].value = (w, h)
                gui_prog["u_radius"].value = rad
                if grad is not None:
                    gui_prog["u_mode"].value = 1
                    gui_prog["u_color_a"].value = (grad.color_a.r, grad.color_a.g, grad.color_a.b, alpha)
                    gui_prog["u_color_b"].value = (grad.color_b.r, grad.color_b.g, grad.color_b.b, alpha)
                    gui_prog["u_grad_rot"].value = math.radians(grad.rotation)
                else:
                    gui_prog["u_mode"].value = 0
                    gui_prog["u_color_a"].value = (bg_c.r, bg_c.g, bg_c.b, alpha)
                gui_vao.render()

            # 3. ProgressBar fill
            if el.kind == "ProgressBar":
                ratio = max(0.0, min(1.0, el.value / el.max_value))
                fw = w * ratio
                if fw >= 1.0:
                    gui_prog["u_mode"].value = 0
                    gui_prog["u_rect"].value = (x, y, fw, h)
                    gui_prog["u_size"].value = (fw, h)
                    gui_prog["u_radius"].value = min(rad, fw * 0.5)
                    gui_prog["u_color_a"].value = (el.fill_color.r, el.fill_color.g, el.fill_color.b, max(0.02, alpha))
                    gui_vao.render()

            # 4. ImageLabel / ImageButton texture (including AnimatedTexture!)
            if el.kind in ("ImageLabel", "ImageButton") and el.image is not None and alpha > 0.004:
                get_gl_tex(el.image).use(0)
                gui_prog["u_mode"].value = 4
                gui_prog["u_tex"].value = 0
                gui_prog["u_rect"].value = (x, y, w, h)
                gui_prog["u_size"].value = (w, h)
                gui_prog["u_radius"].value = rad
                gui_prog["u_color_a"].value = (1.0, 1.0, 1.0, alpha)
                gui_vao.render()

            # 5. Text (TextLabel, TextButton, TextBox, ProgressBar with showText)
            display_txt = el.text
            txt_col = el.text_color
            if el.kind == "TextBox":
                if el.text:
                    display_txt = el.text + ("|" if el.focused else "")
                else:
                    display_txt = "|" if el.focused else el.placeholder
                    if not el.focused:
                        txt_col = Color.from_rgb(148, 163, 184)
            elif el.kind == "ProgressBar" and el.show_text:
                display_txt = f"{int(round(el.value))}/{int(round(el.max_value))}"

            if display_txt:
                gt, tw, th = get_text_gl_tex(display_txt, el.font_size, el.bold, (txt_col.r255, txt_col.g255, txt_col.b255))
                ty = y + (h - th) * 0.5
                al = el.align.lower()
                if al == "left":
                    tx = x + 10.0
                elif al == "right":
                    tx = x + w - tw - 10.0
                else:
                    tx = x + (w - tw) * 0.5
                gt.use(0)
                gui_prog["u_mode"].value = 4
                gui_prog["u_tex"].value = 0
                gui_prog["u_rect"].value = (tx, ty, float(tw), float(th))
                gui_prog["u_size"].value = (float(tw), float(th))
                gui_prog["u_radius"].value = 0.0
                gui_prog["u_color_a"].value = (1.0, 1.0, 1.0, 1.0)
                gui_vao.render()

            # 6. UIStroke (anti-aliased GPU rounded border)
            if stroke is not None and stroke.thickness > 0.0:
                sta = max(0.0, min(1.0, 1.0 - stroke.transparency))
                if sta > 0.004:
                    gui_prog["u_mode"].value = 2
                    gui_prog["u_rect"].value = (x, y, w, h)
                    gui_prog["u_size"].value = (w, h)
                    gui_prog["u_radius"].value = rad
                    gui_prog["u_stroke"].value = float(stroke.thickness)
                    gui_prog["u_color_a"].value = (stroke.color.r, stroke.color.g, stroke.color.b, sta)
                    gui_vao.render()
            elif el.kind == "TextBox" and el.focused:
                gui_prog["u_mode"].value = 2
                gui_prog["u_rect"].value = (x, y, w, h)
                gui_prog["u_size"].value = (w, h)
                gui_prog["u_radius"].value = rad
                gui_prog["u_stroke"].value = 2.0
                gui_prog["u_color_a"].value = (6.0 / 255.0, 182.0 / 255.0, 212.0 / 255.0, 1.0)
                gui_vao.render()

    mat_index = {"None": 0, "Smooth": 1, "Neon": 2, "Shiny": 3, "Straight": 4, "Glass": 5, "Metal": 6}
    clock = pygame.time.Clock()
    scene.running = True
    frame = 0
    last_title = scene.title
    last_fs = scene.fullscreen

    while scene.running:
        dt = min(0.05, clock.tick(int(scene.target_fps)) / 1000.0)
        scene.fps = float(clock.get_fps()) or (1.0 / max(1e-4, dt))
        _handle_pygame_events(scene)
        if not scene.running:
            break

        if scene.title != last_title:
            pygame.display.set_caption(f"{scene.title} [space3d: OpenGL]")
            last_title = scene.title

        last_fs = _apply_live_window_state(scene, last_fs, True)

        if (scene.width, scene.height) != overlay_size:
            ctx.screen.viewport = (0, 0, scene.width, scene.height)
            ctx.viewport = (0, 0, scene.width, scene.height)
            if overlay_tex is not None:
                overlay_tex.release()
                overlay_tex = None
            overlay_surf = None
            overlay_size = (scene.width, scene.height)
            scene.gui.update_layout()

        step_scene_physics(scene, dt)
        if on_update_fn is not None:
            on_update_fn(dt)
        _sync_pygame_mouse_and_cursor(scene)
        if getattr(scene, "_icon_dirty", False):
            _apply_pygame_icon_after_window(scene)

        ctx.clear(scene.bg_color.r, scene.bg_color.g, scene.bg_color.b, 1.0)

        # 1. Skybox
        if scene.skybox is not None:
            ctx.disable(moderngl.CULL_FACE); ctx.depth_mask = False; ctx.disable(moderngl.DEPTH_TEST)
            if scene.skybox.image is not None:
                get_gl_tex(scene.skybox.image).use(0); sky_prog["u_has_img"].value = 1; sky_prog["u_sky_tex"].value = 0
            else:
                sky_prog["u_has_img"].value = 0
                sky_prog["u_top"].value = (scene.skybox.top_color.r, scene.skybox.top_color.g, scene.skybox.top_color.b)
                sky_prog["u_bot"].value = (scene.skybox.bottom_color.r, scene.skybox.bottom_color.g, scene.skybox.bottom_color.b)
            sky_vao.render(); ctx.enable(moderngl.DEPTH_TEST); ctx.depth_mask = True

        # 2. 3D World Objects + 3D World Particles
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

        all_objs = list(_iter_renderable_objects(scene))
        sl = _collect_shiny_lights(all_objs)[:8]
        lpos_arr, lcol_arr, lri_arr = [(0.0,0.0,0.0)]*8, [(0.0,0.0,0.0)]*8, [(1.0,0.0)]*8
        for idx, (lp, lc, lr, li) in enumerate(sl): lpos_arr[idx], lcol_arr[idx], lri_arr[idx] = (lp.x,lp.y,lp.z), lc, (lr,li)
        prog["u_cam_pos"].value = (cp.x, cp.y, cp.z)
        sd = scene.sun_direction.normalize()
        prog["u_sun_dir"].value = (sd.x, sd.y, sd.z)
        prog["u_ambient"].value = float(scene.ambient_light)
        prog["u_light_count"].value = len(sl); prog["u_light_pos"].value = lpos_arr; prog["u_light_col"].value = lcol_arr; prog["u_light_ri"].value = lri_arr
        prog["u_fog_on"].value = 1 if scene.fog_enabled else 0
        prog["u_fog_col"].value = (scene.fog_color.r, scene.fog_color.g, scene.fog_color.b)
        prog["u_fog_se"].value = (float(scene.fog_start), float(scene.fog_end))

        def _draw_gl_obj(obj):
            mesh = obj.mesh
            if not mesh.vertices or not mesh.faces:
                return
            if scene.backface_culling and not obj.double_sided and obj.transparency <= 0.01:
                ctx.enable(moderngl.CULL_FACE)
                ctx.front_face = "cw"
                ctx.cull_face = "back"
            else:
                ctx.disable(moderngl.CULL_FACE)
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

            if obj._deformed_verts is None:
                use_vn = obj.material in ("Smooth", "Glass", "Metal") and len(mesh.vertex_normals) == len(mesh.vertices)
                get_static_vao(mesh, use_vn).render()
            else:
                verts = obj._deformed_verts
                vdata = []
                use_vn = obj.material in ("Smooth", "Glass", "Metal") and len(mesh.vertex_normals) == len(verts)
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
                vao.render(); vao.release(); vbo.release()

        opaque_objs = [o for o in all_objs if o.transparency <= 0.01]
        trans_items: list[tuple[float, int, object]] = [
            (o.position.distance(cp), 0, o) for o in all_objs if o.transparency > 0.01
        ]
        has_world_bb = False
        for em in scene.emitters:
            if isinstance(em, ParticleEmitter2D) and em.render and not em.is_ui_mode:
                for wp, sz, col, alpha, rot_deg in em.iter_world_3d_items():
                    dist_p = wp.distance(cp)
                    if dist_p <= cam.far:
                        trans_items.append((dist_p, 1, (em, wp, sz, col, alpha, rot_deg)))
                        has_world_bb = True

        # 2a. Opaque 3D pass (writes hardware depth buffer)
        ctx.wireframe = bool(scene.wireframe)
        ctx.depth_mask = True
        for obj in opaque_objs:
            _draw_gl_obj(obj)

        # 2b. Transparent 3D objects + depth-tested 3D billboard particles sorted back-to-front
        if trans_items:
            trans_items.sort(key=lambda item: item[0], reverse=True)
            ctx.depth_mask = False
            if has_world_bb:
                cam_r = (cm[0][0], cm[1][0], cm[2][0])
                cam_u = (cm[0][1], cm[1][1], cm[2][1])
                billboard_prog["u_vp"].write(vp.T.tobytes())
                billboard_prog["u_cam_right"].value = cam_r
                billboard_prog["u_cam_up"].value = cam_u
                billboard_prog["u_fog_on"].value = 1 if scene.fog_enabled else 0
                billboard_prog["u_fog_col"].value = (scene.fog_color.r, scene.fog_color.g, scene.fog_color.b)
                billboard_prog["u_fog_se"].value = (float(scene.fog_start), float(scene.fog_end))
                billboard_prog["u_cam_pos"].value = (cp.x, cp.y, cp.z)

            for _dist, kind, payload in trans_items:
                if kind == 0:
                    ctx.wireframe = bool(scene.wireframe)
                    _draw_gl_obj(payload)
                else:
                    ctx.disable(moderngl.CULL_FACE)
                    ctx.wireframe = False
                    em, wp, sz, col, alpha, rot_deg = payload
                    billboard_prog["u_center"].value = (wp.x, wp.y, wp.z)
                    billboard_prog["u_size"].value = max(0.05, float(sz) * 0.022)
                    billboard_prog["u_rot"].value = math.radians(-rot_deg)
                    billboard_prog["u_color"].value = (col.r, col.g, col.b)
                    billboard_prog["u_alpha"].value = float(alpha)
                    if em.texture is not None:
                        get_gl_tex(em.texture).use(0)
                        billboard_prog["u_has_tex"].value = 1
                        billboard_prog["u_tex"].value = 0
                    else:
                        billboard_prog["u_has_tex"].value = 0
                        billboard_prog["u_shape"].value = 1 if em.shape == "square" else 0
                    bb_vao.render()
            ctx.depth_mask = True

        # 3. 100% GPU-Native 2D GUI Pass (zero full-screen CPU->GPU upload -> locked 60+ FPS at 2K & 4K!)
        has_ui_emitters = any(em.render and em.is_ui_mode and em.particle_count > 0 for em in scene.emitters)
        if scene.gui.roots or has_ui_emitters:
            ctx.disable(moderngl.CULL_FACE)
            ctx.wireframe = False
            ctx.depth_mask = False
            ctx.disable(moderngl.DEPTH_TEST)
            if scene.gui.roots:
                draw_gui_gpu()
            if has_ui_emitters:
                if overlay_surf is None or overlay_tex is None:
                    overlay_surf = pygame.Surface((scene.width, scene.height), pygame.SRCALPHA)
                    overlay_tex = ctx.texture((scene.width, scene.height), 4)
                    overlay_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
                overlay_surf.fill((0, 0, 0, 0))
                render_ui_particles_pygame(scene, overlay_surf)
                overlay_tex.write(pygame.image.tobytes(overlay_surf, "RGBA"))
                overlay_tex.use(0)
                ui_prog["u_ui_tex"].value = 0
                ui_vao.render()
            ctx.enable(moderngl.DEPTH_TEST)
            ctx.depth_mask = True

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

    def on_kd(ev):
        k = normalize_key_name(ev.keysym)
        scene._record_key_down(k)
        if matches_keybind(scene.close_keybind, k, scene._keys_down):
            scene.running = False; root.destroy(); return
        if k == "BACKSPACE": scene.gui.process_text_input(special="BACKSPACE")
        elif k == "ENTER": scene.gui.process_text_input(special="ENTER")
        elif ev.char: scene.gui.process_text_input(char=ev.char)

    def on_ku(ev):
        scene._record_key_up(normalize_key_name(ev.keysym))

    def on_m_move(ev):
        scene.mouse.record_motion(ev.x, ev.y)
        scene._fire_mouse_move(scene.mouse.position, scene.mouse.delta)

    def on_m_down(ev):
        b = scene.mouse.record_down(ev.num)
        scene._fire_mouse_down(b, scene.mouse.position)

    def on_m_up(ev):
        b = scene.mouse.record_up(ev.num)
        scene._fire_mouse_up(b, scene.mouse.position)

    root.bind("<KeyPress>", on_kd)
    root.bind("<KeyRelease>", on_ku)
    canvas.bind("<Motion>", on_m_move)
    canvas.bind("<ButtonPress>", on_m_down)
    canvas.bind("<ButtonRelease>", on_m_up)
    root.protocol("WM_DELETE_WINDOW", lambda: (setattr(scene, "running", False), root.destroy()))
    scene.running = True
    last_t = time.monotonic()
    frame_ms = max(8, int(1000 / max(1.0, float(scene.target_fps))))
    st = {"frames": 0}

    def tick():
        nonlocal last_t
        if not scene.running: return
        now = time.monotonic(); dt = min(0.05, max(0.001, now - last_t)); last_t = now
        scene.fps = 1.0 / max(1e-4, dt)
        scene.gui.process_pointer(scene.mouse.position.x, scene.mouse.position.y, scene.mouse.was_pressed("left"), scene.mouse.was_released("left"), scene.mouse.wheel)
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
        render_gui_to_tkinter(scene, canvas)
        scene._begin_frame_input()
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
    out.write("\033[2m[space3d] Terminal 3D preview (for GPU OpenGL + GUI + audio: olitin pip install pygame-ce moderngl pillow numpy)\033[0m\n")
    for _ in range(scene.max_frames or 60):
        if not scene.running: break
        step_scene_physics(scene, dt)
        if on_update_fn is not None: on_update_fn(dt)
        out.write("\033[H" + render_terminal_frame(scene, cols=cols, rows=rows) + "\n")
        out.flush()
        time.sleep(dt)
