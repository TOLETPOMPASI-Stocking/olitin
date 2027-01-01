"""3D Scene objects, Roblox-style Materials (incl. Metal + materialAffectsMass), Physics, Frustum Culling, Collisions, Welds & Mutual Links."""

import math

from olitin.libs.space3d.math3d import (
    Vec2, Vec3, basis_vectors, euler_to_matrix, inverse_rotate_vec3,
    look_at_rotation, mat_mul_mat, mat_mul_vec3, mat_transpose_mul_vec3, matrix_to_euler,
)
from olitin.libs.space3d.models import Mesh, Skeleton
from olitin.libs.space3d.textures import AnimatedTexture, Texture
from olitin.values import Color

VALID_MATERIALS = ("None", "Smooth", "Neon", "Shiny", "Straight", "Glass", "Metal")

MATERIAL_DENSITIES = {
    "None": 1.0,
    "Smooth": 1.0,
    "Straight": 0.9,
    "Neon": 0.6,
    "Shiny": 0.7,
    "Glass": 1.6,
    "Metal": 3.5,
}


class Camera3D:
    def __init__(self, position: Vec3 | None = None, rotation: Vec3 | None = None, fov: float = 65.0, near: float = 0.1, far: float = 500.0, scene=None):
        self.position = position or Vec3(0.0, 2.0, -6.0)
        self.rotation = rotation or Vec3(0.0, 0.0, 0.0)
        self.fov = float(fov)
        self.near = max(0.01, float(near))
        self.far = max(self.near + 1.0, float(far))
        self.scene = scene

    @property
    def right_vector(self) -> Vec3: return basis_vectors(self.rotation)[0]
    @property
    def up_vector(self) -> Vec3: return basis_vectors(self.rotation)[1]
    @property
    def look_vector(self) -> Vec3: return basis_vectors(self.rotation)[2]

    def look_at(self, target: Vec3) -> None:
        self.rotation = look_at_rotation(self.position, target)

    def is_visible(self, obj: "Object3D", max_distance: float | None = None) -> bool:
        """Check whether an Object3D's bounding sphere intersects the camera view frustum."""
        if not obj.visible:
            return False
        limit = self.far if max_distance is None else min(self.far, float(max_distance))
        bmin, bmax = obj.world_aabb()
        radius = (bmax - bmin).length * 0.5
        cam_m = euler_to_matrix(self.rotation)
        cv = mat_transpose_mul_vec3(cam_m, obj.position - self.position)
        if cv.z + radius < self.near or cv.z - radius > limit:
            return False
        aspect = (self.scene.width / max(1.0, float(self.scene.height))) if self.scene is not None else (4.0 / 3.0)
        tan_v = math.tan(math.radians(self.fov) * 0.5)
        tan_h = tan_v * aspect
        z_eff = max(self.near, cv.z)
        if abs(cv.y) - radius > z_eff * tan_v:
            return False
        if abs(cv.x) - radius > z_eff * tan_h:
            return False
        return True

    def get_visible_objects(self, max_distance: float | None = None) -> list["Object3D"]:
        if self.scene is None:
            return []
        return [o for o in self.scene.objects if self.is_visible(o, max_distance=max_distance)]


class Weld:
    """Roblox-style rigid Part0 -> Part1 attachment (Part0 is master, Part1 follows rigidly)."""

    def __init__(self, part0: "Object3D", part1: "Object3D", *, offset: Vec3 | None = None, rot_offset: Vec3 | None = None, scene=None):
        self.part0, self.part1, self.scene, self.enabled = part0, part1, scene, True
        self.offset = offset if offset is not None else inverse_rotate_vec3(part1.position - part0.position, part0.rotation)
        if rot_offset is not None:
            self.rot_offset = rot_offset
        else:
            m0, m1 = euler_to_matrix(part0.rotation), euler_to_matrix(part1.rotation)
            m0_t = tuple(tuple(m0[c][r] for c in range(3)) for r in range(3))
            self.rot_offset = matrix_to_euler(mat_mul_mat(m0_t, m1))

    def apply(self) -> None:
        if not self.enabled:
            return
        m0 = euler_to_matrix(self.part0.rotation)
        world_rot = matrix_to_euler(mat_mul_mat(m0, euler_to_matrix(self.rot_offset)))
        world_pos = self.part0.position + mat_mul_vec3(m0, self.offset)
        self.part1._set_transform_raw(world_pos, world_rot)
        self.part1.velocity = self.part0.velocity
        self.part1.angular_velocity = self.part0.angular_velocity

    def destroy(self) -> None:
        self.enabled = False
        if self.scene is not None and self in self.scene.welds:
            self.scene.welds.remove(self)


class MutualLink:
    """Peer-to-peer rigid link where BOTH parts are equal primary parts."""

    def __init__(self, part_a: "Object3D", part_b: "Object3D", *, scene=None):
        self.part_a, self.part_b, self.scene, self.enabled = part_a, part_b, scene, True
        self.offset_ab = inverse_rotate_vec3(part_b.position - part_a.position, part_a.rotation)
        self.offset_ba = inverse_rotate_vec3(part_a.position - part_b.position, part_b.rotation)
        ma, mb = euler_to_matrix(part_a.rotation), euler_to_matrix(part_b.rotation)
        ma_t = tuple(tuple(ma[c][r] for c in range(3)) for r in range(3))
        mb_t = tuple(tuple(mb[c][r] for c in range(3)) for r in range(3))
        self.rot_ab = matrix_to_euler(mat_mul_mat(ma_t, mb))
        self.rot_ba = matrix_to_euler(mat_mul_mat(mb_t, ma))
        part_a._links.append(self)
        part_b._links.append(self)

    def other(self, part: "Object3D") -> "Object3D":
        return self.part_b if part is self.part_a else self.part_a

    def propagate_from(self, driver: "Object3D", visited: set[int]) -> None:
        if not self.enabled:
            return
        peer = self.other(driver)
        if id(peer) in visited:
            return
        visited.add(id(peer))
        off_pos, off_rot = (self.offset_ab, self.rot_ab) if driver is self.part_a else (self.offset_ba, self.rot_ba)
        md = euler_to_matrix(driver.rotation)
        peer._set_transform_raw(driver.position + mat_mul_vec3(md, off_pos), matrix_to_euler(mat_mul_mat(md, euler_to_matrix(off_rot))))
        peer.velocity = driver.velocity
        peer.angular_velocity = driver.angular_velocity
        for nxt in peer._links:
            nxt.propagate_from(peer, visited)

    def destroy(self) -> None:
        self.enabled = False
        if self in self.part_a._links: self.part_a._links.remove(self)
        if self in self.part_b._links: self.part_b._links.remove(self)
        if self.scene is not None and self in self.scene.links:
            self.scene.links.remove(self)


class Object3D:
    def __init__(
        self,
        mesh: Mesh,
        *,
        name: str = "",
        position: Vec3 | None = None,
        rotation: Vec3 | None = None,
        scale: Vec3 | None = None,
        color: Color | None = None,
        material: str = "None",
        texture: Texture | None = None,
        texture_scale: Vec2 | None = None,
        texture_offset: Vec2 | None = None,
        reflectance: float | None = None,
        transparency: float | None = None,
        light_range: float = 12.0,
        light_intensity: float = 1.2,
        anchored: bool = True,
        mass: float = 1.0,
        massless: bool = False,
        material_affects_mass: bool | None = None,
        gravity_scale: float = 1.0,
        can_collide: bool = True,
        restitution: float = 0.25,
        friction: float = 0.35,
        visible: bool = True,
        render: bool = True,
        unfocus_on_hide: bool = False,
        double_sided: bool | None = None,
        scene=None,
    ):
        self.mesh = mesh
        self.name = name or mesh.name
        self._position = position or Vec3(0.0, 0.0, 0.0)
        self._rotation = rotation or Vec3(0.0, 0.0, 0.0)
        self.scale = scale or Vec3(1.0, 1.0, 1.0)
        self.color = color or mesh.default_color or Color.from_rgb(200, 210, 225)
        self._material = "None"
        self.reflectance = 0.15
        self.transparency = 0.0
        self.set_material(material, explicit_reflectance=reflectance, explicit_transparency=transparency)
        self.texture: Texture | None = texture if texture is not None else mesh.default_texture
        self.texture_scale = texture_scale or Vec2(1.0, 1.0)
        self.texture_offset = texture_offset or Vec2(0.0, 0.0)
        self.light_range = max(0.5, float(light_range))
        self.light_intensity = max(0.0, float(light_intensity))
        self.anchored = bool(anchored)
        self.mass = max(1e-4, float(mass))
        self.massless = bool(massless)
        self.material_affects_mass: bool | None = None if material_affects_mass is None else bool(material_affects_mass)
        self.gravity_scale = float(gravity_scale)
        self.can_collide = bool(can_collide)
        self.restitution = max(0.0, min(1.0, float(restitution)))
        self.friction = max(0.0, min(1.0, float(friction)))
        self.velocity = Vec3(0.0, 0.0, 0.0)
        self.angular_velocity = Vec3(0.0, 0.0, 0.0)
        self._force_accum = Vec3(0.0, 0.0, 0.0)
        self.visible = bool(visible)
        self.render = bool(render)
        self.unfocus_on_hide = bool(unfocus_on_hide)
        if double_sided is None:
            self.double_sided = (mesh.name.lower() == "plane") or (self._material == "Glass")
        else:
            self.double_sided = bool(double_sided)
        self.scene = scene
        self._links: list[MutualLink] = []
        self.emitters: list[object] = []
        self.skeleton: Skeleton | None = mesh.skeleton.clone() if mesh.skeleton is not None else None
        self._active_clip: str | None = None
        self._anim_time = 0.0
        self._anim_loop = True
        self._anim_speed = 1.0
        self._anim_playing = False
        self._deformed_verts: list[Vec3] | None = None

    @property
    def focus(self) -> bool:
        return self.render

    @focus.setter
    def focus(self, val: bool) -> None:
        self.render = bool(val)

    @property
    def material(self) -> str: return self._material
    @material.setter
    def material(self, mat: str) -> None: self.set_material(mat)

    def set_material(self, mat: str, *, explicit_reflectance: float | None = None, explicit_transparency: float | None = None) -> None:
        if mat not in VALID_MATERIALS:
            raise ValueError(f"unknown Material '{mat}' (valid: {', '.join(VALID_MATERIALS)})")
        self._material = mat
        if mat == "Straight":
            self.reflectance = 0.0
        elif mat == "Metal":
            self.reflectance = 0.75 if explicit_reflectance is None else max(0.0, min(1.0, float(explicit_reflectance)))
        elif mat == "Glass":
            self.reflectance = 0.45 if explicit_reflectance is None else max(0.0, min(1.0, float(explicit_reflectance)))
            if explicit_transparency is None and self.transparency == 0.0:
                self.transparency = 0.55
        elif mat == "Smooth":
            self.reflectance = 0.30 if explicit_reflectance is None else max(0.0, min(1.0, float(explicit_reflectance)))
        elif explicit_reflectance is not None:
            self.reflectance = max(0.0, min(1.0, float(explicit_reflectance)))
        if explicit_transparency is not None:
            self.transparency = max(0.0, min(1.0, float(explicit_transparency)))

    @property
    def effective_reflectance(self) -> float:
        return 0.0 if self._material == "Straight" else max(0.0, min(1.0, self.reflectance))

    @property
    def effective_mass(self) -> float:
        if self.massless:
            return 0.0
        use_mat = self.material_affects_mass if self.material_affects_mass is not None else (
            bool(self.scene.material_affects_mass) if self.scene is not None else False
        )
        if use_mat:
            return self.mass * MATERIAL_DENSITIES.get(self._material, 1.0)
        return self.mass

    @property
    def position(self) -> Vec3: return self._position
    @position.setter
    def position(self, val: Vec3) -> None:
        self._position = val
        self._propagate_attachments()
    @property
    def rotation(self) -> Vec3: return self._rotation
    @rotation.setter
    def rotation(self, val: Vec3) -> None:
        self._rotation = val
        self._propagate_attachments()

    def _set_transform_raw(self, pos: Vec3, rot: Vec3) -> None:
        self._position, self._rotation = pos, rot

    def _propagate_attachments(self) -> None:
        visited = {id(self)}
        for lnk in self._links:
            lnk.propagate_from(self, visited)
        if self.scene is not None:
            for w in self.scene.welds:
                if w.enabled and w.part0 is self:
                    w.apply()

    @property
    def right_vector(self) -> Vec3: return basis_vectors(self._rotation)[0]
    @property
    def up_vector(self) -> Vec3: return basis_vectors(self._rotation)[1]
    @property
    def look_vector(self) -> Vec3: return basis_vectors(self._rotation)[2]

    def look_at(self, target: Vec3) -> None: self.rotation = look_at_rotation(self._position, target)
    def apply_force(self, force: Vec3) -> None: self._force_accum = self._force_accum + force

    def apply_impulse(self, impulse: Vec3) -> None:
        if self.anchored: return
        m = self.effective_mass
        self.velocity = self.velocity + (impulse / (1.0 if m <= 1e-6 else m))

    def world_aabb(self) -> tuple[Vec3, Vec3]:
        bmin, bmax = self.mesh.bounds()
        ext = Vec3(
            max(abs(bmin.x), abs(bmax.x)) * abs(self.scale.x),
            max(abs(bmin.y), abs(bmax.y)) * abs(self.scale.y),
            max(abs(bmin.z), abs(bmax.z)) * abs(self.scale.z),
        )
        return self._position - ext, self._position + ext

    def intersects(self, other: "Object3D") -> bool:
        if not self.can_collide or not other.can_collide:
            return False
        a_min, a_max = self.world_aabb()
        b_min, b_max = other.world_aabb()
        return (
            a_min.x <= b_max.x and a_max.x >= b_min.x
            and a_min.y <= b_max.y and a_max.y >= b_min.y
            and a_min.z <= b_max.z and a_max.z >= b_min.z
        )

    def add_emitter(self, emitter) -> object:
        emitter.attach_parent(self)
        emitter.scene = self.scene
        if emitter not in self.emitters:
            self.emitters.append(emitter)
        if self.scene is not None and emitter not in self.scene.emitters:
            self.scene.emitters.append(emitter)
        return emitter

    def play_animation(self, clip_name: str | None = None, *, loop: bool = True, speed: float = 1.0) -> None:
        if self.skeleton is None or not self.skeleton.clips:
            raise ValueError(f"object '{self.name}' has no skeletal animations")
        clip_name = clip_name or next(iter(self.skeleton.clips.keys()))
        if clip_name not in self.skeleton.clips:
            raise ValueError(f"animation clip '{clip_name}' not found on '{self.name}'")
        self._active_clip, self._anim_time, self._anim_loop, self._anim_speed, self._anim_playing = clip_name, 0.0, bool(loop), float(speed), True
        self.update_animation(0.0)

    def pause_animation(self) -> None: self._anim_playing = False
    def stop_animation(self) -> None:
        self._anim_playing = False
        self._anim_time = 0.0
        self._active_clip = None
        self._deformed_verts = None

    def set_bone_rotation(self, bone_name: str, rot: Vec3) -> None:
        if self.skeleton is None:
            raise ValueError(f"object '{self.name}' has no skeleton")
        b = self.skeleton.find_bone(bone_name)
        if b is None:
            raise ValueError(f"bone '{bone_name}' not found on '{self.name}'")
        b.rotation = rot
        self._deformed_verts = self.skeleton.deform_vertices(self.mesh.vertices)

    def update_animation(self, dt: float) -> None:
        if not self._anim_playing or self.skeleton is None or self._active_clip is None:
            return
        clip = self.skeleton.clips.get(self._active_clip)
        if clip is None:
            return
        self._anim_time += dt * self._anim_speed
        if clip.duration > 1e-6:
            if self._anim_loop: self._anim_time %= clip.duration
            elif self._anim_time >= clip.duration:
                self._anim_time = clip.duration
                self._anim_playing = False
        for track in clip.tracks:
            bone = self.skeleton.find_bone(track.bone_name)
            if bone is None: continue
            val = track.sample(self._anim_time)
            if track.property == "position": bone.position = val
            elif track.property == "rotation": bone.rotation = val
            elif track.property == "scale": bone.scale = val
        self._deformed_verts = self.skeleton.deform_vertices(self.mesh.vertices)

    def current_local_vertices(self) -> list[Vec3]:
        return self._deformed_verts if self._deformed_verts is not None else self.mesh.vertices


def step_scene_physics(scene, dt: float) -> None:
    if hasattr(scene, 'touch') and scene.touch is not None:
        scene.touch.update(dt)
    dt = max(0.0, min(0.05, float(dt)))
    if dt <= 0.0:
        return

    # 1. Advance skeletal animations & animated textures on objects, GUI, and emitters
    for obj in scene.objects:
        obj.update_animation(dt)
        if isinstance(obj.texture, AnimatedTexture):
            obj.texture.update(dt)
    scene.gui.update_textures(dt)

    # 2. Physics integration (welded children skipped, mutual links grouped)
    welded_children = {id(w.part1) for w in scene.welds if w.enabled}
    visited: set[int] = set()
    components: list[list[Object3D]] = []
    for obj in scene.objects:
        if id(obj) in visited or id(obj) in welded_children:
            continue
        comp, stack = [], [obj]
        visited.add(id(obj))
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for lnk in cur._links:
                if not lnk.enabled: continue
                peer = lnk.other(cur)
                if id(peer) not in visited and id(peer) not in welded_children:
                    visited.add(id(peer))
                    stack.append(peer)
        components.append(comp)

    grav = scene.gravity if scene.gravity_enabled else Vec3(0.0, 0.0, 0.0)
    floor_y = scene.floor_y

    for comp in components:
        if any(p.anchored for p in comp):
            for p in comp:
                p._force_accum = Vec3(0.0, 0.0, 0.0)
                p.velocity = Vec3(0.0, 0.0, 0.0)
            continue
        comp_ids = {id(p) for p in comp}
        attached_extra = [w.part1 for w in scene.welds if w.enabled and id(w.part0) in comp_ids and id(w.part1) not in comp_ids]
        all_parts = comp + attached_extra
        total_mass = sum(p.effective_mass for p in all_parts)
        net_force = Vec3(0.0, 0.0, 0.0)
        if total_mass <= 1e-6:
            avg_gscale = sum(p.gravity_scale for p in comp) / max(1, len(comp))
            for p in all_parts:
                net_force = net_force + p._force_accum
                p._force_accum = Vec3(0.0, 0.0, 0.0)
            accel = (grav * avg_gscale) + net_force
        else:
            for p in all_parts:
                m = p.effective_mass
                if m > 0.0:
                    net_force = net_force + (grav * (p.gravity_scale * m))
                net_force = net_force + p._force_accum
                p._force_accum = Vec3(0.0, 0.0, 0.0)
            accel = net_force / total_mass

        leader = comp[0]
        new_vel = leader.velocity + (accel * dt)
        leader._set_transform_raw(leader.position + (new_vel * dt), leader.rotation + (leader.angular_velocity * dt))
        leader.velocity = new_vel
        if len(comp) > 1:
            vis = {id(leader)}
            for lnk in leader._links:
                lnk.propagate_from(leader, vis)

        if floor_y is not None:
            min_y = None
            for p in comp:
                if not p.can_collide: continue
                bmin, _ = p.world_aabb()
                if min_y is None or bmin.y < min_y:
                    min_y = bmin.y
            if min_y is not None and min_y < floor_y:
                pen = floor_y - min_y
                rest = max(p.restitution for p in comp)
                fric = max(0.0, min(1.0, max(p.friction for p in comp)))
                vx = new_vel.x * max(0.0, 1.0 - fric * dt * 6.0)
                vz = new_vel.z * max(0.0, 1.0 - fric * dt * 6.0)
                vy = -new_vel.y * rest if new_vel.y < -0.5 else 0.0
                leader._set_transform_raw(leader.position + Vec3(0.0, pen, 0.0), leader.rotation)
                leader.velocity = Vec3(vx, vy, vz)
                if len(comp) > 1:
                    vis = {id(leader)}
                    for lnk in leader._links:
                        lnk.propagate_from(leader, vis)

    for _ in range(3):
        for w in scene.welds:
            if w.enabled:
                w.apply()

    # 3. Auto-cull objects with `unfocusOnHide = true`
    cam = scene.camera
    for obj in scene.objects:
        if obj.unfocus_on_hide:
            obj.render = cam.is_visible(obj)

    # 4. Update GUI layout & particles
    scene.gui.update_layout()
    for em in scene.emitters:
        em.update(dt)

    # 5. Update spatial sounds
    for snd in scene.sounds:
        if snd.is_playing:
            snd.update_spatial()
