"""ParticleEmitter2D (3D billboards & 2D UI) and ParticleEmitter3D (real 3D meshes in 3D world OR on 2D UI axes) with pooling & distance culling."""

from dataclasses import dataclass
import math
import random

from olitin.libs.space3d.gui import UIElement, project_world_to_screen
from olitin.libs.space3d.math3d import Vec2, Vec3, euler_to_matrix, mat_mul_vec3
from olitin.libs.space3d.models import Mesh, make_cube
from olitin.libs.space3d.textures import AnimatedTexture, Texture
from olitin.values import Color


@dataclass
class _Particle2D:
    age: float = 0.0
    lifetime: float = 1.0
    # In 3D mode pos/vel are Vec3 (local to parent if locked_to_object else world); in UI mode Vec2
    pos3: Vec3 = Vec3(0.0, 0.0, 0.0)
    vel3: Vec3 = Vec3(0.0, 0.0, 0.0)
    pos2: Vec2 = Vec2(0.0, 0.0)
    vel2: Vec2 = Vec2(0.0, 0.0)
    rotation: float = 0.0
    rot_speed: float = 0.0
    alive: bool = False


@dataclass
class _Particle3D:
    age: float = 0.0
    lifetime: float = 1.0
    pos3: Vec3 = Vec3(0.0, 0.0, 0.0)
    vel3: Vec3 = Vec3(0.0, 0.0, 0.0)
    pos2: Vec2 = Vec2(0.0, 0.0)
    vel2: Vec2 = Vec2(0.0, 0.0)
    rotation: Vec3 = Vec3(0.0, 0.0, 0.0)
    rot_speed: Vec3 = Vec3(0.0, 0.0, 0.0)
    mesh_index: int = 0
    alive: bool = False


def _random_spread_vec3(base_dir: Vec3, spread_deg: float, rng: random.Random) -> Vec3:
    d = base_dir.normalize()
    if d.length <= 1e-6:
        d = Vec3(0.0, 1.0, 0.0)
    if spread_deg <= 1e-4:
        return d
    rad = math.radians(spread_deg)
    rx = rng.uniform(-rad, rad)
    ry = rng.uniform(-rad, rad)
    rz = rng.uniform(-rad, rad)
    out = Vec3(d.x + math.sin(rx), d.y + math.sin(ry) * 0.5, d.z + math.sin(rz)).normalize()
    return out if out.length > 1e-6 else d


def _random_spread_vec2(base_dir: Vec2, spread_deg: float, rng: random.Random) -> Vec2:
    d = base_dir.normalize()
    if d.length <= 1e-6:
        d = Vec2(0.0, -1.0)
    ang = math.atan2(d.y, d.x) + math.radians(rng.uniform(-spread_deg, spread_deg))
    return Vec2(math.cos(ang), math.sin(ang))


class ParticleEmitter2D:
    """2D Particle Emitter: works on a 3D Object3D (Roblox-style camera-facing billboards), 2D UIElement (Vec2), or standalone Scene position."""

    def __init__(
        self,
        *,
        scene=None,
        parent=None,
        position: Vec3 | Vec2 | None = None,
        texture: Texture | None = None,
        rate: float = 15.0,
        lifetime: float = 1.2,
        speed: float = 2.5,
        spread: float = 25.0,
        direction: Vec3 | Vec2 | None = None,
        rotation_speed: float = 60.0,
        size_start: float = 18.0,
        size_end: float = 4.0,
        color_start: Color | None = None,
        color_end: Color | None = None,
        transparency_start: float = 0.0,
        transparency_end: float = 1.0,
        gravity_scale: float = 0.0,
        locked_to_object: bool = False,
        max_particles: int = 200,
        cull_distance: float = 80.0,
        enabled: bool = True,
        render: bool = True,
        shape: str = "circle",  # "circle" | "square" (when no texture)
    ):
        self.scene = scene
        self.parent = parent
        self.position = position
        self.texture = texture
        self.rate = max(0.0, float(rate))
        self.lifetime = max(0.02, float(lifetime))
        self.speed = float(speed)
        self.spread = max(0.0, float(spread))
        self.direction = direction
        self.rotation_speed = float(rotation_speed)
        self.size_start = max(1.0, float(size_start))
        self.size_end = max(0.0, float(size_end))
        self.color_start = color_start or Color.from_rgb(255, 200, 60)
        self.color_end = color_end or Color.from_rgb(239, 68, 68)
        self.transparency_start = max(0.0, min(1.0, float(transparency_start)))
        self.transparency_end = max(0.0, min(1.0, float(transparency_end)))
        self.gravity_scale = float(gravity_scale)
        self.locked_to_object = bool(locked_to_object)
        self.max_particles = max(1, int(max_particles))
        self.cull_distance = max(1.0, float(cull_distance))
        self.enabled = bool(enabled)
        self.render = bool(render)
        self.shape = shape

        self._pool: list[_Particle2D] = [_Particle2D() for _ in range(self.max_particles)]
        self._emit_accum = 0.0
        self._rng = random.Random()

    @property
    def focus(self) -> bool:
        return self.render

    @focus.setter
    def focus(self, val: bool) -> None:
        self.render = bool(val)

    @property
    def is_ui_mode(self) -> bool:
        return isinstance(self.parent, UIElement) or isinstance(self.position, Vec2)

    @property
    def particle_count(self) -> int:
        return sum(1 for p in self._pool if p.alive)

    def attach_parent(self, parent) -> None:
        self.parent = parent

    def clear(self) -> None:
        for p in self._pool:
            p.alive = False

    def _origin_3d(self) -> Vec3:
        if self.parent is not None and hasattr(self.parent, "position") and isinstance(self.parent.position, Vec3):
            return self.parent.position + (self.position if isinstance(self.position, Vec3) else Vec3(0.0, 0.0, 0.0))
        return self.position if isinstance(self.position, Vec3) else Vec3(0.0, 0.0, 0.0)

    def _origin_2d(self) -> Vec2:
        if isinstance(self.parent, UIElement):
            x, y, w, h = self.parent.abs_rect
            off = self.position if isinstance(self.position, Vec2) else Vec2(0.0, 0.0)
            return Vec2(x + w * 0.5 + off.x, y + h * 0.5 + off.y)
        return self.position if isinstance(self.position, Vec2) else Vec2(100.0, 100.0)

    def _spawn_one(self) -> None:
        slot = next((p for p in self._pool if not p.alive), None)
        if slot is None:
            return
        slot.alive = True
        slot.age = 0.0
        slot.lifetime = self.lifetime * self._rng.uniform(0.85, 1.15)
        slot.rotation = self._rng.uniform(0.0, 360.0)
        slot.rot_speed = self.rotation_speed * self._rng.uniform(0.7, 1.3)
        spd = self.speed * self._rng.uniform(0.8, 1.2)
        if self.is_ui_mode:
            bdir = self.direction if isinstance(self.direction, Vec2) else Vec2(0.0, -1.0)
            slot.pos2 = Vec2(0.0, 0.0) if self.locked_to_object else self._origin_2d()
            slot.vel2 = _random_spread_vec2(bdir, self.spread, self._rng) * (spd * 30.0 if spd < 25.0 else spd)
        else:
            bdir3 = self.direction if isinstance(self.direction, Vec3) else Vec3(0.0, 1.0, 0.0)
            slot.pos3 = Vec3(0.0, 0.0, 0.0) if self.locked_to_object else self._origin_3d()
            slot.vel3 = _random_spread_vec3(bdir3, self.spread, self._rng) * spd

    def emit(self, count: int = 1) -> None:
        for _ in range(max(0, int(count))):
            self._spawn_one()

    def update(self, dt: float) -> None:
        if isinstance(self.texture, AnimatedTexture):
            self.texture.update(dt)
        if not self.render:
            return

        # Distance culling in 3D mode
        if not self.is_ui_mode and self.scene is not None:
            if self._origin_3d().distance(self.scene.camera.position) > self.cull_distance:
                return

        if self.enabled and self.rate > 0.0:
            self._emit_accum += self.rate * dt
            n_spawn = int(self._emit_accum)
            if n_spawn > 0:
                self._emit_accum -= n_spawn
                self.emit(min(n_spawn, 16))

        grav3 = (self.scene.gravity * self.gravity_scale) if (self.scene is not None and self.scene.gravity_enabled) else Vec3(0.0, 0.0, 0.0)
        grav2 = Vec2(0.0, -grav3.y * 25.0) if self.gravity_scale != 0.0 else Vec2(0.0, 0.0)

        for p in self._pool:
            if not p.alive:
                continue
            p.age += dt
            if p.age >= p.lifetime:
                p.alive = False
                continue
            p.rotation += p.rot_speed * dt
            if self.is_ui_mode:
                p.vel2 = p.vel2 + grav2 * dt
                p.pos2 = p.pos2 + p.vel2 * dt
            else:
                p.vel3 = p.vel3 + grav3 * dt
                p.pos3 = p.pos3 + p.vel3 * dt

    def iter_world_3d_items(self):
        """Yield (world_pos, size_raw, color, alpha, rotation_deg) for 3D-world billboard particles (hardware depth-tested in OpenGL)."""
        if not self.render or self.is_ui_mode:
            return
        org3 = self._origin_3d()
        for p in self._pool:
            if not p.alive:
                continue
            t = max(0.0, min(1.0, p.age / max(1e-6, p.lifetime)))
            col = self.color_start.lerp(self.color_end, t)
            trans = self.transparency_start + (self.transparency_end - self.transparency_start) * t
            alpha = max(0.0, min(1.0, 1.0 - trans))
            if alpha <= 0.01:
                continue
            sz = self.size_start + (self.size_end - self.size_start) * t
            if sz <= 0.01:
                continue
            wp = (org3 + p.pos3) if self.locked_to_object else p.pos3
            yield (wp, sz, col, alpha, p.rotation)

    def iter_render_items(self):
        """Yield (screen_x, screen_y, size_px, color, alpha, rotation_deg, depth) for all live particles."""
        if not self.render:
            return
        ui_mode = self.is_ui_mode
        org2 = self._origin_2d() if ui_mode else None
        org3 = self._origin_3d() if not ui_mode else None

        for p in self._pool:
            if not p.alive:
                continue
            t = max(0.0, min(1.0, p.age / max(1e-6, p.lifetime)))
            col = self.color_start.lerp(self.color_end, t)
            trans = self.transparency_start + (self.transparency_end - self.transparency_start) * t
            alpha = max(0.0, min(1.0, 1.0 - trans))
            if alpha <= 0.01:
                continue
            sz = self.size_start + (self.size_end - self.size_start) * t
            if ui_mode:
                pos = (org2 + p.pos2) if self.locked_to_object else p.pos2
                yield (pos.x, pos.y, sz, col, alpha, p.rotation, 0.0)
            else:
                if self.scene is None:
                    continue
                wp = (org3 + p.pos3) if self.locked_to_object else p.pos3
                proj = project_world_to_screen(self.scene, wp)
                if proj is None:
                    continue
                sx, sy, depth = proj
                # Scale billboard smoothly with perspective distance
                scaled_sz = max(2.0, sz * (6.0 / max(0.5, depth)))
                yield (sx, sy, scaled_sz, col, alpha, p.rotation, depth)


class ParticleEmitter3D:
    """3D Mesh Particle Emitter: spawns real 3D meshes in 3D world OR on 2D UI axes (rendered as spinning 3D meshes on UI!)."""

    def __init__(
        self,
        *,
        scene=None,
        parent=None,
        position: Vec3 | Vec2 | None = None,
        meshes: list[Mesh] | None = None,
        material: str = "Smooth",
        texture: Texture | None = None,
        rate: float = 8.0,
        lifetime: float = 1.5,
        speed: float = 3.0,
        spread: float = 30.0,
        direction: Vec3 | Vec2 | None = None,
        rotation_speed: Vec3 | None = None,
        size_start: float = 0.35,
        size_end: float = 0.05,
        color_start: Color | None = None,
        color_end: Color | None = None,
        transparency_start: float = 0.0,
        transparency_end: float = 0.9,
        gravity_scale: float = 0.5,
        locked_to_object: bool = False,
        max_particles: int = 60,
        cull_distance: float = 60.0,
        enabled: bool = True,
        render: bool = True,
    ):
        self.scene = scene
        self.parent = parent
        self.position = position
        self.meshes: list[Mesh] = list(meshes) if meshes else [make_cube(1.0)]
        self.material = material
        self.texture = texture
        self.rate = max(0.0, float(rate))
        self.lifetime = max(0.02, float(lifetime))
        self.speed = float(speed)
        self.spread = max(0.0, float(spread))
        self.direction = direction
        self.rotation_speed = rotation_speed or Vec3(90.0, 140.0, 45.0)
        self.size_start = max(0.01, float(size_start))
        self.size_end = max(0.0, float(size_end))
        self.color_start = color_start or Color.from_rgb(6, 182, 212)
        self.color_end = color_end or Color.from_rgb(168, 85, 247)
        self.transparency_start = max(0.0, min(1.0, float(transparency_start)))
        self.transparency_end = max(0.0, min(1.0, float(transparency_end)))
        self.gravity_scale = float(gravity_scale)
        self.locked_to_object = bool(locked_to_object)
        self.max_particles = max(1, int(max_particles))
        self.cull_distance = max(1.0, float(cull_distance))
        self.enabled = bool(enabled)
        self.render = bool(render)

        self._pool: list[_Particle3D] = [_Particle3D() for _ in range(self.max_particles)]
        self._emit_accum = 0.0
        self._rng = random.Random()

    @property
    def focus(self) -> bool:
        return self.render

    @focus.setter
    def focus(self, val: bool) -> None:
        self.render = bool(val)

    @property
    def is_ui_mode(self) -> bool:
        return isinstance(self.parent, UIElement) or isinstance(self.position, Vec2)

    @property
    def particle_count(self) -> int:
        return sum(1 for p in self._pool if p.alive)

    def attach_parent(self, parent) -> None:
        self.parent = parent

    def clear(self) -> None:
        for p in self._pool:
            p.alive = False

    def _origin_3d(self) -> Vec3:
        if self.parent is not None and hasattr(self.parent, "position") and isinstance(self.parent.position, Vec3):
            return self.parent.position + (self.position if isinstance(self.position, Vec3) else Vec3(0.0, 0.0, 0.0))
        return self.position if isinstance(self.position, Vec3) else Vec3(0.0, 0.0, 0.0)

    def _origin_2d(self) -> Vec2:
        if isinstance(self.parent, UIElement):
            x, y, w, h = self.parent.abs_rect
            off = self.position if isinstance(self.position, Vec2) else Vec2(0.0, 0.0)
            return Vec2(x + w * 0.5 + off.x, y + h * 0.5 + off.y)
        return self.position if isinstance(self.position, Vec2) else Vec2(100.0, 100.0)

    def _spawn_one(self) -> None:
        slot = next((p for p in self._pool if not p.alive), None)
        if slot is None:
            return
        slot.alive = True
        slot.age = 0.0
        slot.lifetime = self.lifetime * self._rng.uniform(0.85, 1.15)
        slot.mesh_index = self._rng.randrange(len(self.meshes))
        slot.rotation = Vec3(self._rng.uniform(0, 360), self._rng.uniform(0, 360), self._rng.uniform(0, 360))
        slot.rot_speed = self.rotation_speed * self._rng.uniform(0.75, 1.25)
        spd = self.speed * self._rng.uniform(0.8, 1.2)
        if self.is_ui_mode:
            bdir2 = self.direction if isinstance(self.direction, Vec2) else Vec2(0.0, -1.0)
            slot.pos2 = Vec2(0.0, 0.0) if self.locked_to_object else self._origin_2d()
            slot.vel2 = _random_spread_vec2(bdir2, self.spread, self._rng) * (spd * 25.0 if spd < 25.0 else spd)
        else:
            bdir3 = self.direction if isinstance(self.direction, Vec3) else Vec3(0.0, 1.0, 0.0)
            slot.pos3 = Vec3(0.0, 0.0, 0.0) if self.locked_to_object else self._origin_3d()
            slot.vel3 = _random_spread_vec3(bdir3, self.spread, self._rng) * spd

    def emit(self, count: int = 1) -> None:
        for _ in range(max(0, int(count))):
            self._spawn_one()

    def update(self, dt: float) -> None:
        if isinstance(self.texture, AnimatedTexture):
            self.texture.update(dt)
        if not self.render:
            return

        if not self.is_ui_mode and self.scene is not None:
            if self._origin_3d().distance(self.scene.camera.position) > self.cull_distance:
                return

        if self.enabled and self.rate > 0.0:
            self._emit_accum += self.rate * dt
            n_spawn = int(self._emit_accum)
            if n_spawn > 0:
                self._emit_accum -= n_spawn
                self.emit(min(n_spawn, 8))

        grav3 = (self.scene.gravity * self.gravity_scale) if (self.scene is not None and self.scene.gravity_enabled) else Vec3(0.0, 0.0, 0.0)
        grav2 = Vec2(0.0, -grav3.y * 20.0) if self.gravity_scale != 0.0 else Vec2(0.0, 0.0)

        for p in self._pool:
            if not p.alive:
                continue
            p.age += dt
            if p.age >= p.lifetime:
                p.alive = False
                continue
            p.rotation = p.rotation + p.rot_speed * dt
            if self.is_ui_mode:
                p.vel2 = p.vel2 + grav2 * dt
                p.pos2 = p.pos2 + p.vel2 * dt
            else:
                p.vel3 = p.vel3 + grav3 * dt
                p.pos3 = p.pos3 + p.vel3 * dt

    def make_temp_world_objects(self):
        """Yield lightweight Object3D instances for live 3D-world mesh particles."""
        if not self.render or self.is_ui_mode:
            return
        from olitin.libs.space3d.physics import Object3D

        org3 = self._origin_3d()
        for p in self._pool:
            if not p.alive:
                continue
            t = max(0.0, min(1.0, p.age / max(1e-6, p.lifetime)))
            sz = self.size_start + (self.size_end - self.size_start) * t
            if sz <= 1e-4:
                continue
            col = self.color_start.lerp(self.color_end, t)
            trans = self.transparency_start + (self.transparency_end - self.transparency_start) * t
            if trans >= 0.99:
                continue
            wp = (org3 + p.pos3) if self.locked_to_object else p.pos3
            mesh = self.meshes[p.mesh_index % len(self.meshes)]
            yield Object3D(
                mesh,
                position=wp,
                rotation=p.rotation,
                scale=Vec3(sz, sz, sz),
                color=col,
                material=self.material,
                texture=self.texture,
                transparency=trans,
                anchored=True,
                can_collide=False,
                scene=self.scene,
            )

    def render_ui_3d_particles_pygame(self, target_surf) -> None:
        """Render 3D-mesh particles that live on 2D UI axes with real 3D rotation & perspective shading!"""
        if not self.render or not self.is_ui_mode:
            return
        import pygame

        org2 = self._origin_2d()
        sun = Vec3(0.4, 0.8, -0.5).normalize()
        view = Vec3(0.0, 0.0, -1.0)

        for p in self._pool:
            if not p.alive:
                continue
            t = max(0.0, min(1.0, p.age / max(1e-6, p.lifetime)))
            sz = self.size_start + (self.size_end - self.size_start) * t
            px_scale = sz * 28.0 if sz < 6.0 else sz
            if px_scale <= 1.0:
                continue
            col = self.color_start.lerp(self.color_end, t)
            trans = self.transparency_start + (self.transparency_end - self.transparency_start) * t
            alpha = max(0.0, min(1.0, 1.0 - trans))
            if alpha <= 0.01:
                continue

            pos2 = (org2 + p.pos2) if self.locked_to_object else p.pos2
            mesh = self.meshes[p.mesh_index % len(self.meshes)]
            rm = euler_to_matrix(p.rotation)
            rot_v = [mat_mul_vec3(rm, v) for v in mesh.vertices]

            tris = []
            for i0, i1, i2 in mesh.faces:
                v0, v1, v2 = rot_v[i0], rot_v[i1], rot_v[i2]
                n = (v1 - v0).cross(v2 - v0).normalize()
                if n.z > 0.05:
                    continue
                if n.dot(view) < 0:
                    n = -n
                diff = 1.0 if self.material in ("Neon", "Shiny") else (0.3 + 0.7 * max(0.0, n.dot(sun)))
                pts = []
                for v in (v0, v1, v2):
                    persp = 3.5 / max(1.0, 3.5 + v.z)
                    pts.append((pos2.x + v.x * px_scale * persp, pos2.y - v.y * px_scale * persp))
                avg_z = (v0.z + v1.z + v2.z) / 3.0
                r = min(255, int(col.r * diff * 255))
                g = min(255, int(col.g * diff * 255))
                b = min(255, int(col.b * diff * 255))
                tris.append((avg_z, pts, (r, g, b)))

            tris.sort(key=lambda it: it[0], reverse=True)
            for _, pts, (r, g, b) in tris:
                if alpha >= 0.99:
                    pygame.draw.polygon(target_surf, (r, g, b), pts)
                else:
                    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                    mx, my = int(min(xs)), int(min(ys))
                    s = pygame.Surface((max(1, int(max(xs)) - mx + 1), max(1, int(max(ys)) - my + 1)), pygame.SRCALPHA)
                    pygame.draw.polygon(s, (r, g, b, int(alpha * 255)), [(q[0] - mx, q[1] - my) for q in pts])
                    target_surf.blit(s, (mx, my))


_PARTICLE_BASE_TEX_CACHE: dict[tuple[int, int], object] = {}
_PARTICLE_SCALED_CACHE: dict[tuple[int, int, int, int], object] = {}


def draw_single_2d_particle_pygame(target_surf, em, sx: float, sy: float, sz: float, col, alpha: float, rot_deg: float) -> None:
    import pygame

    sw, sh = target_surf.get_size()
    half = sz * 0.75 + 4.0
    if sx + half < 0.0 or sx - half > sw or sy + half < 0.0 or sy - half > sh:
        return
    isz = max(4, min(220, int(round(sz))))
    a255 = int(alpha * 255)
    if a255 <= 2:
        return
    if em.texture is not None:
        tex = em.texture
        ver = getattr(tex, "_gl_version", 0)
        bkey = (id(tex), ver)
        base_s = _PARTICLE_BASE_TEX_CACHE.get(bkey)
        if base_s is None:
            if len(_PARTICLE_BASE_TEX_CACHE) > 32:
                _PARTICLE_BASE_TEX_CACHE.clear()
            base_s = pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA").copy()
            _PARTICLE_BASE_TEX_CACHE[bkey] = base_s

        qsz = max(8, ((isz + 4) // 8) * 8)
        qrot = (int(round(rot_deg / 15.0)) * 15) % 360
        skey = (id(tex), ver, qsz, qrot)
        s = _PARTICLE_SCALED_CACHE.get(skey)
        if s is None:
            if len(_PARTICLE_SCALED_CACHE) > 512:
                _PARTICLE_SCALED_CACHE.clear()
            s = pygame.transform.scale(base_s, (qsz, qsz))
            if qrot != 0:
                s = pygame.transform.rotate(s, -qrot)
            _PARTICLE_SCALED_CACHE[skey] = s

        s.set_alpha(a255)
        target_surf.blit(s, (int(sx - s.get_width() * 0.5), int(sy - s.get_height() * 0.5)))
    else:
        s = pygame.Surface((isz, isz), pygame.SRCALPHA)
        if em.shape == "square":
            pygame.draw.rect(s, (col.r255, col.g255, col.b255, a255), (0, 0, isz, isz))
            if abs(rot_deg) > 0.5:
                s = pygame.transform.rotate(s, -rot_deg)
        else:
            pygame.draw.circle(s, (col.r255, col.g255, col.b255, a255), (isz // 2, isz // 2), max(1, isz // 2))
        target_surf.blit(s, (int(sx - s.get_width() * 0.5), int(sy - s.get_height() * 0.5)))


def _draw_2d_particle_batch(scene, target_surf, ui_mode_filter: bool) -> None:
    items = []
    for em in scene.emitters:
        if isinstance(em, ParticleEmitter2D) and em.render and (em.is_ui_mode == ui_mode_filter):
            for it in em.iter_render_items():
                items.append((em, it))
    items.sort(key=lambda pair: pair[1][6], reverse=True)

    for em, (sx, sy, sz, col, alpha, rot_deg, _depth) in items:
        draw_single_2d_particle_pygame(target_surf, em, sx, sy, sz, col, alpha, rot_deg)


def render_world_2d_particles_pygame(scene, target_surf) -> None:
    """Draw 3D-world ParticleEmitter2D billboards (smoke, mist, clouds) BEFORE 2D GUI so they stay BEHIND HUD & menus."""
    _draw_2d_particle_batch(scene, target_surf, ui_mode_filter=False)


def render_ui_particles_pygame(scene, target_surf) -> None:
    """Draw UI-attached ParticleEmitter2D and UI-mode ParticleEmitter3D particles ON TOP OF GUI elements."""
    _draw_2d_particle_batch(scene, target_surf, ui_mode_filter=True)
    for em in scene.emitters:
        if isinstance(em, ParticleEmitter3D) and em.render and em.is_ui_mode:
            em.render_ui_3d_particles_pygame(target_surf)


def render_2d_particles_pygame(scene, target_surf) -> None:
    """Draw all active ParticleEmitter2D particles AND UI-mode ParticleEmitter3D particles."""
    render_world_2d_particles_pygame(scene, target_surf)
    render_ui_particles_pygame(scene, target_surf)
