"""3D Mesh primitives, multi-format model loaders (.obj/.mtl, .fbx, .gltf/.glb, .stl, .ply), and skeletal animation."""

import base64
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import struct
import zlib

from olitin.libs.space3d.math3d import Vec2, Vec3, euler_to_matrix, mat_mul_mat, mat_mul_vec3
from olitin.libs.space3d.textures import Texture
from olitin.values import Color


@dataclass
class Bone:
    name: str
    index: int
    parent_index: int = -1
    rest_position: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 0.0))
    position: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 0.0))
    rotation: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 0.0))
    scale: Vec3 = field(default_factory=lambda: Vec3(1.0, 1.0, 1.0))

    def clone(self) -> "Bone":
        return Bone(self.name, self.index, self.parent_index, self.rest_position, self.position, self.rotation, self.scale)


@dataclass
class KeyframeTrack:
    bone_name: str
    property: str  # "position" | "rotation" | "scale"
    keys: list[tuple[float, Vec3]] = field(default_factory=list)

    def sample(self, t: float) -> Vec3:
        if not self.keys:
            return Vec3(1.0, 1.0, 1.0) if self.property == "scale" else Vec3(0.0, 0.0, 0.0)
        if t <= self.keys[0][0]:
            return self.keys[0][1]
        if t >= self.keys[-1][0]:
            return self.keys[-1][1]
        for i in range(len(self.keys) - 1):
            t0, v0 = self.keys[i]
            t1, v1 = self.keys[i + 1]
            if t0 <= t <= t1:
                span = t1 - t0
                alpha = 0.0 if span <= 1e-9 else (t - t0) / span
                return v0.lerp(v1, alpha)
        return self.keys[-1][1]


@dataclass
class AnimationClip:
    name: str
    duration: float
    tracks: list[KeyframeTrack] = field(default_factory=list)


@dataclass
class Skeleton:
    bones: list[Bone] = field(default_factory=list)
    skin_weights: list[list[tuple[int, float]]] = field(default_factory=list)
    clips: dict[str, AnimationClip] = field(default_factory=dict)

    def clone(self) -> "Skeleton":
        return Skeleton([b.clone() for b in self.bones], [list(w) for w in self.skin_weights], dict(self.clips))

    def find_bone(self, name: str) -> Bone | None:
        for b in self.bones:
            if b.name == name:
                return b
        return None

    def compute_world_transforms(self) -> list[tuple[Vec3, tuple]]:
        world: list[tuple[Vec3, tuple] | None] = [None] * len(self.bones)

        def resolve(idx: int):
            if world[idx] is not None:
                return world[idx]
            b = self.bones[idx]
            local_m = euler_to_matrix(b.rotation)
            if b.parent_index < 0 or b.parent_index >= len(self.bones) or b.parent_index == idx:
                world[idx] = (b.position, local_m)
                return world[idx]
            p_pos, p_m = resolve(b.parent_index)
            world[idx] = (p_pos + mat_mul_vec3(p_m, b.position), mat_mul_mat(p_m, local_m))
            return world[idx]

        for i in range(len(self.bones)):
            resolve(i)
        return world  # type: ignore[return-value]

    def deform_vertices(self, bind_vertices: list[Vec3]) -> list[Vec3]:
        if not self.bones or not self.skin_weights:
            return bind_vertices
        world = self.compute_world_transforms()
        out: list[Vec3] = []
        for vi, v in enumerate(bind_vertices):
            weights = self.skin_weights[vi] if vi < len(self.skin_weights) else ()
            if not weights:
                out.append(v)
                continue
            sx = sy = sz = total_w = 0.0
            for b_idx, w in weights:
                if b_idx < 0 or b_idx >= len(self.bones) or w <= 0.0:
                    continue
                b = self.bones[b_idx]
                w_pos, w_m = world[b_idx]
                lv = v - b.rest_position
                sc = Vec3(lv.x * b.scale.x, lv.y * b.scale.y, lv.z * b.scale.z)
                mv = w_pos + mat_mul_vec3(w_m, sc)
                sx += mv.x * w
                sy += mv.y * w
                sz += mv.z * w
                total_w += w
            out.append(Vec3(sx / total_w, sy / total_w, sz / total_w) if total_w > 1e-9 else v)
        return out


@dataclass
class Mesh:
    name: str
    vertices: list[Vec3]
    faces: list[tuple[int, int, int]]
    uvs: list[Vec2] = field(default_factory=list)
    face_uvs: list[tuple[int, int, int]] = field(default_factory=list)
    vertex_normals: list[Vec3] = field(default_factory=list)
    default_texture: Texture | None = None
    default_color: Color | None = None
    skeleton: Skeleton | None = None

    def __post_init__(self):
        if not self.vertex_normals and self.vertices and self.faces:
            self.recompute_normals()

    def recompute_normals(self) -> None:
        acc = [[0.0, 0.0, 0.0] for _ in range(len(self.vertices))]
        verts = self.vertices
        for i0, i1, i2 in self.faces:
            if i0 >= len(verts) or i1 >= len(verts) or i2 >= len(verts):
                continue
            n = (verts[i1] - verts[i0]).cross(verts[i2] - verts[i0])
            for idx in (i0, i1, i2):
                acc[idx][0] += n.x
                acc[idx][1] += n.y
                acc[idx][2] += n.z
        self.vertex_normals = [Vec3(a[0], a[1], a[2]).normalize() for a in acc]

    def bounds(self) -> tuple[Vec3, Vec3]:
        if not self.vertices:
            return Vec3(0.0, 0.0, 0.0), Vec3(0.0, 0.0, 0.0)
        xs = [v.x for v in self.vertices]
        ys = [v.y for v in self.vertices]
        zs = [v.z for v in self.vertices]
        return Vec3(min(xs), min(ys), min(zs)), Vec3(max(xs), max(ys), max(zs))


def make_box(w: float = 1.0, h: float = 1.0, d: float = 1.0, name: str = "Box") -> Mesh:
    hx, hy, hz = w * 0.5, h * 0.5, d * 0.5
    verts = [
        Vec3(-hx, -hy,  hz), Vec3( hx, -hy,  hz), Vec3( hx,  hy,  hz), Vec3(-hx,  hy,  hz),
        Vec3( hx, -hy, -hz), Vec3(-hx, -hy, -hz), Vec3(-hx,  hy, -hz), Vec3( hx,  hy, -hz),
        Vec3(-hx, -hy, -hz), Vec3(-hx, -hy,  hz), Vec3(-hx,  hy,  hz), Vec3(-hx,  hy, -hz),
        Vec3( hx, -hy,  hz), Vec3( hx, -hy, -hz), Vec3( hx,  hy, -hz), Vec3( hx,  hy,  hz),
        Vec3(-hx,  hy,  hz), Vec3( hx,  hy,  hz), Vec3( hx,  hy, -hz), Vec3(-hx,  hy, -hz),
        Vec3(-hx, -hy, -hz), Vec3( hx, -hy, -hz), Vec3( hx, -hy,  hz), Vec3(-hx, -hy,  hz),
    ]
    uvs = [Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(1.0, 1.0), Vec2(0.0, 1.0)] * 6
    faces: list[tuple[int, int, int]] = []
    face_uvs: list[tuple[int, int, int]] = []
    for f in range(6):
        b = f * 4
        faces.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])
        face_uvs.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])
    return Mesh(name=name, vertices=verts, faces=faces, uvs=uvs, face_uvs=face_uvs)


def make_cube(size: float = 1.0) -> Mesh:
    return make_box(size, size, size, name="Cube")


def make_pyramid(size: float = 1.0, height: float | None = None) -> Mesh:
    hs = size * 0.5
    hh = (size if height is None else height) * 0.5
    verts = [Vec3(-hs, -hh, -hs), Vec3(hs, -hh, -hs), Vec3(hs, -hh, hs), Vec3(-hs, -hh, hs), Vec3(0.0, hh, 0.0)]
    uvs = [Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(1.0, 1.0), Vec2(0.0, 1.0), Vec2(0.5, 1.0)]
    faces = [(0, 1, 2), (0, 2, 3), (3, 2, 4), (2, 1, 4), (1, 0, 4), (0, 3, 4)]
    return Mesh(name="Pyramid", vertices=verts, faces=faces, uvs=uvs, face_uvs=list(faces))


def make_plane(w: float = 4.0, d: float = 4.0) -> Mesh:
    hx, hz = w * 0.5, d * 0.5
    verts = [Vec3(-hx, 0.0, hz), Vec3(hx, 0.0, hz), Vec3(hx, 0.0, -hz), Vec3(-hx, 0.0, -hz)]
    uvs = [Vec2(0.0, 0.0), Vec2(1.0, 0.0), Vec2(1.0, 1.0), Vec2(0.0, 1.0)]
    faces = [(0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)]
    return Mesh(name="Plane", vertices=verts, faces=faces, uvs=uvs, face_uvs=list(faces))


def make_sphere(radius: float = 0.5, segments: int = 16, rings: int = 12) -> Mesh:
    segments, rings = max(6, int(segments)), max(4, int(rings))
    verts: list[Vec3] = []
    uvs: list[Vec2] = []
    for r in range(rings + 1):
        v = r / rings
        phi = v * math.pi
        y, sin_p = math.cos(phi) * radius, math.sin(phi) * radius
        for s in range(segments + 1):
            u = s / segments
            theta = u * 2.0 * math.pi
            verts.append(Vec3(math.cos(theta) * sin_p, y, math.sin(theta) * sin_p))
            uvs.append(Vec2(u, 1.0 - v))
    faces: list[tuple[int, int, int]] = []
    stride = segments + 1
    for r in range(rings):
        for s in range(segments):
            a = r * stride + s
            b, c, d = a + 1, a + stride, a + stride + 1
            if r != 0:
                faces.append((a, b, c))
            if r != rings - 1:
                faces.append((b, d, c))
    return Mesh(name="Sphere", vertices=verts, faces=faces, uvs=uvs, face_uvs=list(faces))


def make_cylinder(radius: float = 0.5, height: float = 1.0, segments: int = 16) -> Mesh:
    segments = max(6, int(segments))
    hh = height * 0.5
    verts = [Vec3(0.0, hh, 0.0), Vec3(0.0, -hh, 0.0)]
    uvs = [Vec2(0.5, 0.5), Vec2(0.5, 0.5)]
    faces: list[tuple[int, int, int]] = []
    for i in range(segments + 1):
        u = i / segments
        ang = u * 2.0 * math.pi
        x, z = math.cos(ang) * radius, math.sin(ang) * radius
        verts.extend([Vec3(x, hh, z), Vec3(x, -hh, z)])
        uvs.extend([Vec2(u, 1.0), Vec2(u, 0.0)])
    for i in range(segments):
        t0 = 2 + i * 2
        b0, t1, b1 = t0 + 1, t0 + 2, t0 + 3
        faces.extend([(t0, b1, b0), (t0, t1, b1), (0, t1, t0), (1, b0, b1)])
    return Mesh(name="Cylinder", vertices=verts, faces=faces, uvs=uvs, face_uvs=list(faces))


def _load_mtl(mtl_path: Path) -> tuple[Color | None, Texture | None]:
    if not mtl_path.is_file():
        return None, None
    diffuse_color = diffuse_tex = None
    for raw in mtl_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] == "Kd" and len(parts) >= 4 and diffuse_color is None:
            diffuse_color = Color.new(float(parts[1]), float(parts[2]), float(parts[3]))
        elif parts[0] == "map_Kd" and len(parts) >= 2 and diffuse_tex is None:
            tex_p = mtl_path.parent / line[len("map_Kd") :].strip()
            if tex_p.is_file():
                try:
                    diffuse_tex = Texture.load(tex_p)
                except Exception:
                    pass
    return diffuse_color, diffuse_tex


def load_obj(path: str | Path) -> Mesh:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"OBJ file not found: '{p}'")
    verts: list[Vec3] = []
    uvs: list[Vec2] = []
    faces: list[tuple[int, int, int]] = []
    face_uvs: list[tuple[int, int, int]] = []
    default_color = default_tex = None

    for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v" and len(parts) >= 4:
            verts.append(Vec3(float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "vt" and len(parts) >= 3:
            uvs.append(Vec2(float(parts[1]), float(parts[2])))
        elif tag == "mtllib" and len(parts) >= 2:
            c, t = _load_mtl(p.parent / line[len("mtllib") :].strip())
            if c is not None: default_color = c
            if t is not None: default_tex = t
        elif tag == "f" and len(parts) >= 4:
            v_idx: list[int] = []
            t_idx: list[int] = []
            for tok in parts[1:]:
                comps = tok.split("/")
                vi = int(comps[0])
                v_idx.append(vi - 1 if vi > 0 else len(verts) + vi)
                if len(comps) >= 2 and comps[1]:
                    ti = int(comps[1])
                    t_idx.append(ti - 1 if ti > 0 else len(uvs) + ti)
            for i in range(1, len(v_idx) - 1):
                faces.append((v_idx[0], v_idx[i], v_idx[i + 1]))
                if len(t_idx) == len(v_idx):
                    face_uvs.append((t_idx[0], t_idx[i], t_idx[i + 1]))

    return Mesh(p.stem, verts, faces, uvs, face_uvs, default_texture=default_tex, default_color=default_color)


def load_stl(path: str | Path) -> Mesh:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"STL file not found: '{p}'")
    data = p.read_bytes()
    verts: list[Vec3] = []
    faces: list[tuple[int, int, int]] = []
    if data[:5].lower() == b"solid" and b"facet" in data[:512].lower():
        tri: list[int] = []
        for raw in data.decode("utf-8", errors="ignore").splitlines():
            parts = raw.strip().split()
            if len(parts) == 4 and parts[0].lower() == "vertex":
                tri.append(len(verts))
                verts.append(Vec3(float(parts[1]), float(parts[2]), float(parts[3])))
                if len(tri) == 3:
                    faces.append((tri[0], tri[1], tri[2]))
                    tri = []
    else:
        if len(data) < 84:
            raise ValueError(f"invalid binary STL file: '{p}'")
        tri_count = struct.unpack_from("<I", data, 80)[0]
        off = 84
        for _ in range(tri_count):
            if off + 50 > len(data):
                break
            _, _, _, x1, y1, z1, x2, y2, z2, x3, y3, z3 = struct.unpack_from("<12f", data, off)
            b = len(verts)
            verts.extend([Vec3(x1, y1, z1), Vec3(x2, y2, z2), Vec3(x3, y3, z3)])
            faces.append((b, b + 1, b + 2))
            off += 50
    return Mesh(p.stem, verts, faces)


def load_ply(path: str | Path) -> Mesh:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"PLY file not found: '{p}'")
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    v_count = f_count = header_end = 0
    for idx, raw in enumerate(lines):
        s = raw.strip()
        if s.startswith("element vertex"): v_count = int(s.split()[-1])
        elif s.startswith("element face"): f_count = int(s.split()[-1])
        elif s == "end_header":
            header_end = idx + 1
            break
    verts = []
    for i in range(header_end, min(len(lines), header_end + v_count)):
        parts = lines[i].split()
        if len(parts) >= 3:
            verts.append(Vec3(float(parts[0]), float(parts[1]), float(parts[2])))
    faces = []
    for i in range(header_end + v_count, min(len(lines), header_end + v_count + f_count)):
        parts = lines[i].split()
        if len(parts) >= 4:
            cnt = int(parts[0])
            idxs = [int(x) for x in parts[1 : 1 + cnt]]
            for k in range(1, len(idxs) - 1):
                faces.append((idxs[0], idxs[k], idxs[k + 1]))
    return Mesh(p.stem, verts, faces)


_GLTF_COMP_FMT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
_GLTF_TYPE_CNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _quat_to_euler_deg(qx: float, qy: float, qz: float, qw: float) -> Vec3:
    rx = math.atan2(2.0 * (qw * qx + qy * qz), 1.0 - 2.0 * (qx * qx + qy * qy))
    ry = math.asin(max(-1.0, min(1.0, 2.0 * (qw * qy - qz * qx))))
    rz = math.atan2(2.0 * (qw * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz))
    return Vec3(math.degrees(rx), math.degrees(ry), math.degrees(rz))


def load_gltf(path: str | Path) -> Mesh:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"glTF/GLB file not found: '{p}'")
    raw = p.read_bytes()
    bin_chunk: bytes | None = None
    if raw[:4] == b"glTF":
        off = 12
        gltf = None
        while off + 8 <= len(raw):
            clen, ctype = struct.unpack_from("<II", raw, off)
            cdata = raw[off + 8 : off + 8 + clen]
            off += 8 + clen
            if ctype == 0x4E4F534A:
                gltf = json.loads(cdata.decode("utf-8"))
            elif ctype == 0x004E4942:
                bin_chunk = cdata
        if gltf is None:
            raise ValueError(f"GLB missing JSON chunk: '{p}'")
    else:
        gltf = json.loads(raw.decode("utf-8"))

    buffers: list[bytes] = []
    for buf in gltf.get("buffers", []):
        uri = buf.get("uri")
        if uri is None: buffers.append(bin_chunk or b"")
        elif uri.startswith("data:"): buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else: buffers.append((p.parent / uri).read_bytes())

    bviews, accessors = gltf.get("bufferViews", []), gltf.get("accessors", [])

    def read_accessor(acc_idx: int) -> list:
        acc = accessors[acc_idx]
        bv = bviews[acc["bufferView"]]
        buf = buffers[bv["buffer"]]
        fmt_ch, comp_size = _GLTF_COMP_FMT[acc["componentType"]]
        n_comp = _GLTF_TYPE_CNT[acc["type"]]
        stride = bv.get("byteStride") or (comp_size * n_comp)
        base_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        pack_fmt = f"<{n_comp}{fmt_ch}"
        return [
            vals[0] if n_comp == 1 else vals
            for i in range(acc["count"])
            for vals in (struct.unpack_from(pack_fmt, buf, base_off + i * stride),)
        ]

    verts: list[Vec3] = []
    uvs: list[Vec2] = []
    faces: list[tuple[int, int, int]] = []
    face_uvs: list[tuple[int, int, int]] = []
    skin_weights: list[list[tuple[int, float]]] = []
    default_color = default_tex = None

    materials, textures, images = gltf.get("materials", []), gltf.get("textures", []), gltf.get("images", [])
    if materials:
        pbr = materials[0].get("pbrMetallicRoughness", {})
        bcf = pbr.get("baseColorFactor")
        if bcf and len(bcf) >= 3:
            default_color = Color.new(bcf[0], bcf[1], bcf[2])
        bct = pbr.get("baseColorTexture")
        if bct is not None and bct.get("index") is not None:
            img_def = images[textures[bct["index"]]["source"]]
            try:
                if "uri" in img_def:
                    uri = img_def["uri"]
                    default_tex = Texture.from_bytes(base64.b64decode(uri.split(",", 1)[1]), f"{p.stem}_tex") if uri.startswith("data:") else Texture.load(p.parent / uri)
                elif "bufferView" in img_def:
                    bv = bviews[img_def["bufferView"]]
                    buf = buffers[bv["buffer"]]
                    boff = bv.get("byteOffset", 0)
                    default_tex = Texture.from_bytes(buf[boff : boff + bv["byteLength"]], f"{p.stem}_tex")
            except Exception:
                pass

    for mesh_def in gltf.get("meshes", []):
        for prim in mesh_def.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            v_base, uv_base = len(verts), len(uvs)
            pos_data = read_accessor(attrs["POSITION"])
            for x, y, z in pos_data:
                verts.append(Vec3(float(x), float(y), float(z)))
            has_uv = "TEXCOORD_0" in attrs
            if has_uv:
                for u, v in read_accessor(attrs["TEXCOORD_0"]):
                    uvs.append(Vec2(float(u), 1.0 - float(v)))
            if "JOINTS_0" in attrs and "WEIGHTS_0" in attrs:
                for js, ws in zip(read_accessor(attrs["JOINTS_0"]), read_accessor(attrs["WEIGHTS_0"])):
                    skin_weights.append([(int(j), float(w)) for j, w in zip(js, ws) if float(w) > 1e-5])
            else:
                skin_weights.extend([[] for _ in range(len(pos_data))])
            idxs = read_accessor(prim["indices"]) if "indices" in prim else list(range(len(pos_data)))
            for i in range(0, len(idxs) - 2, 3):
                a, b, c = int(idxs[i]), int(idxs[i + 1]), int(idxs[i + 2])
                faces.append((v_base + a, v_base + b, v_base + c))
                if has_uv:
                    face_uvs.append((uv_base + a, uv_base + b, uv_base + c))

    skeleton = None
    nodes, skins = gltf.get("nodes", []), gltf.get("skins", [])
    if skins:
        joint_nodes: list[int] = skins[0].get("joints", [])
        node_to_bone = {n_idx: b_idx for b_idx, n_idx in enumerate(joint_nodes)}
        parent_map = {ch: n_idx for n_idx, nd in enumerate(nodes) for ch in nd.get("children", [])}
        bones: list[Bone] = []
        for b_idx, n_idx in enumerate(joint_nodes):
            nd = nodes[n_idx]
            t = nd.get("translation", [0.0, 0.0, 0.0])
            r = nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
            s = nd.get("scale", [1.0, 1.0, 1.0])
            pos = Vec3(float(t[0]), float(t[1]), float(t[2]))
            rot = _quat_to_euler_deg(float(r[0]), float(r[1]), float(r[2]), float(r[3]))
            scl = Vec3(float(s[0]), float(s[1]), float(s[2]))
            bones.append(Bone(nd.get("name") or f"Bone_{b_idx}", b_idx, node_to_bone.get(parent_map.get(n_idx, -1), -1), pos, pos, rot, scl))

        clips: dict[str, AnimationClip] = {}
        for a_i, anim in enumerate(gltf.get("animations", [])):
            aname = anim.get("name") or f"Clip_{a_i}"
            samplers = anim.get("samplers", [])
            tracks: list[KeyframeTrack] = []
            max_dur = 0.0
            for ch in anim.get("channels", []):
                tgt = ch.get("target", {})
                n_idx, path_prop = tgt.get("node"), tgt.get("path")
                if n_idx not in node_to_bone or path_prop not in ("translation", "rotation", "scale"):
                    continue
                samp = samplers[ch["sampler"]]
                keys = []
                for ts, val in zip(read_accessor(samp["input"]), read_accessor(samp["output"])):
                    tf = float(ts)
                    max_dur = max(max_dur, tf)
                    if path_prop == "rotation":
                        v3, prop_name = _quat_to_euler_deg(float(val[0]), float(val[1]), float(val[2]), float(val[3])), "rotation"
                    else:
                        v3 = Vec3(float(val[0]), float(val[1]), float(val[2]))
                        prop_name = "position" if path_prop == "translation" else "scale"
                    keys.append((tf, v3))
                tracks.append(KeyframeTrack(bones[node_to_bone[n_idx]].name, prop_name, keys))
            clips[aname] = AnimationClip(aname, max_dur, tracks)
        skeleton = Skeleton(bones, skin_weights, clips)

    return Mesh(p.stem, verts, faces, uvs, face_uvs, default_texture=default_tex, default_color=default_color, skeleton=skeleton)


def _decode_fbx_binary_prop(data: bytes, pos: int) -> tuple[object, int]:
    tcode = chr(data[pos])
    pos += 1
    if tcode == "Y": return struct.unpack_from("<h", data, pos)[0], pos + 2
    if tcode == "C": return bool(data[pos]), pos + 1
    if tcode == "I": return struct.unpack_from("<i", data, pos)[0], pos + 4
    if tcode == "F": return struct.unpack_from("<f", data, pos)[0], pos + 4
    if tcode == "D": return struct.unpack_from("<d", data, pos)[0], pos + 8
    if tcode == "L": return struct.unpack_from("<q", data, pos)[0], pos + 8
    if tcode in ("S", "R"):
        slen = struct.unpack_from("<I", data, pos)[0]
        raw = data[pos + 4 : pos + 4 + slen]
        return (raw.decode("utf-8", errors="ignore") if tcode == "S" else raw), pos + 4 + slen
    if tcode in ("f", "d", "l", "i", "b"):
        arr_len, encoding, comp_len = struct.unpack_from("<III", data, pos)
        payload = data[pos + 12 : pos + 12 + comp_len]
        if encoding == 1:
            payload = zlib.decompress(payload)
        fmt_ch = {"f": "f", "d": "d", "l": "q", "i": "i", "b": "?"}[tcode]
        return list(struct.unpack(f"<{arr_len}{fmt_ch}", payload)), pos + 12 + comp_len
    raise ValueError(f"unsupported FBX binary property type {tcode!r}")


def _parse_fbx_binary_nodes(data: bytes, start: int, end: int, is_v75: bool) -> list[tuple[str, list, list]]:
    nodes = []
    pos = start
    null_size = 25 if is_v75 else 13
    while pos + null_size <= end:
        if is_v75:
            end_offset, num_props, prop_list_len, name_len = struct.unpack_from("<QQQB", data, pos)
            pos += 25
        else:
            end_offset, num_props, prop_list_len, name_len = struct.unpack_from("<IIIB", data, pos)
            pos += 13
        if end_offset == 0 and num_props == 0 and prop_list_len == 0 and name_len == 0:
            break
        name = data[pos : pos + name_len].decode("utf-8", errors="ignore")
        pos += name_len
        props = []
        for _ in range(num_props):
            val, pos = _decode_fbx_binary_prop(data, pos)
            props.append(val)
        children = _parse_fbx_binary_nodes(data, pos, end_offset, is_v75) if pos < end_offset else []
        nodes.append((name, props, children))
        pos = end_offset
    return nodes


def _triangulate_fbx_poly_indices(poly_idxs: list[int]) -> list[tuple[int, int, int]]:
    faces: list[tuple[int, int, int]] = []
    poly: list[int] = []
    for raw_i in poly_idxs:
        if raw_i < 0:
            poly.append(~raw_i)
            for k in range(1, len(poly) - 1):
                faces.append((poly[0], poly[k], poly[k + 1]))
            poly = []
        else:
            poly.append(raw_i)
    return faces


def _load_fbx_binary(p: Path, data: bytes) -> Mesh:
    version = struct.unpack_from("<I", data, 23)[0]
    root_nodes = _parse_fbx_binary_nodes(data, 27, len(data), version >= 7500)
    objects_node = next((ch for nm, _, ch in root_nodes if nm == "Objects"), [])
    conns_node = next((ch for nm, _, ch in root_nodes if nm == "Connections"), [])

    verts: list[Vec3] = []
    uvs: list[Vec2] = []
    faces: list[tuple[int, int, int]] = []
    face_uvs: list[tuple[int, int, int]] = []
    bones: list[Bone] = []
    bone_id_to_idx: dict[int, int] = {}
    default_tex = None
    clips: dict[str, AnimationClip] = {}
    curve_data: dict[int, tuple[list[float], list[float]]] = {}
    curve_node_prop: dict[int, str] = {}
    subdeformer_data: dict[int, tuple[list[int], list[float]]] = {}

    for nm, props, ch in objects_node:
        if nm == "Geometry" and not verts:
            v_raw = next((c_p[0] for c_n, c_p, _ in ch if c_n == "Vertices" and c_p), [])
            p_raw = next((c_p[0] for c_n, c_p, _ in ch if c_n == "PolygonVertexIndex" and c_p), [])
            for i in range(0, len(v_raw) - 2, 3):
                verts.append(Vec3(float(v_raw[i]), float(v_raw[i + 1]), float(v_raw[i + 2])))
            faces = _triangulate_fbx_poly_indices([int(x) for x in p_raw])
            for c_n, _, uv_ch in ch:
                if c_n == "LayerElementUV":
                    uv_raw = next((u_p[0] for u_n, u_p, _ in uv_ch if u_n == "UV" and u_p), [])
                    for i in range(0, len(uv_raw) - 1, 2):
                        uvs.append(Vec2(float(uv_raw[i]), float(uv_raw[i + 1])))
                    uv_idx = next((u_p[0] for u_n, u_p, _ in uv_ch if u_n == "UVIndex" and u_p), None)
                    if uv_idx and len(uv_idx) == len(p_raw):
                        poly_u: list[int] = []
                        for pi, ui in zip(p_raw, uv_idx):
                            poly_u.append(int(ui))
                            if pi < 0:
                                for k in range(1, len(poly_u) - 1):
                                    face_uvs.append((poly_u[0], poly_u[k], poly_u[k + 1]))
                                poly_u = []
                    break
        elif nm == "Model" and len(props) >= 3 and str(props[2]) == "LimbNode":
            oid = int(props[0])
            bname = str(props[1]).split("\x00")[0] or f"Bone_{len(bones)}"
            lcl_t = Vec3(0.0, 0.0, 0.0)
            lcl_r = Vec3(0.0, 0.0, 0.0)
            for p_n, _, p_ch in ch:
                if p_n == "Properties70":
                    for pr_n, pr_p, _ in p_ch:
                        if pr_n == "P" and len(pr_p) >= 7:
                            if pr_p[0] == "Lcl Translation": lcl_t = Vec3(float(pr_p[4]), float(pr_p[5]), float(pr_p[6]))
                            elif pr_p[0] == "Lcl Rotation": lcl_r = Vec3(float(pr_p[4]), float(pr_p[5]), float(pr_p[6]))
            b_idx = len(bones)
            bone_id_to_idx[oid] = b_idx
            bones.append(Bone(bname, b_idx, -1, lcl_t, lcl_t, lcl_r))
        elif nm == "Deformer" and len(props) >= 3 and str(props[2]) == "Cluster":
            idxs = next((c_p[0] for c_n, c_p, _ in ch if c_n == "Indexes" and c_p), [])
            wts = next((c_p[0] for c_n, c_p, _ in ch if c_n == "Weights" and c_p), [])
            subdeformer_data[int(props[0])] = ([int(x) for x in idxs], [float(x) for x in wts])
        elif nm == "Video" and default_tex is None:
            content = next((c_p[0] for c_n, c_p, _ in ch if c_n == "Content" and c_p and isinstance(c_p[0], bytes)), None)
            fname = next((c_p[0] for c_n, c_p, _ in ch if c_n in ("RelativeFilename", "FileName") and c_p), None)
            try:
                if content: default_tex = Texture.from_bytes(content, f"{p.stem}_fbx_tex")
                elif fname and (p.parent / Path(str(fname)).name).is_file():
                    default_tex = Texture.load(p.parent / Path(str(fname)).name)
            except Exception:
                pass
        elif nm == "AnimationCurve" and props:
            kt = next((c_p[0] for c_n, c_p, _ in ch if c_n == "KeyTime" and c_p), [])
            kv = next((c_p[0] for c_n, c_p, _ in ch if c_n == "KeyValueFloat" and c_p), [])
            curve_data[int(props[0])] = ([t / 46186158000.0 for t in kt], [float(v) for v in kv])
        elif nm == "AnimationCurveNode" and len(props) >= 2:
            cname = str(props[1]).split("\x00")[0]
            if cname in ("T", "R", "S"):
                curve_node_prop[int(props[0])] = {"T": "position", "R": "rotation", "S": "scale"}[cname]

    skin_weights: list[list[tuple[int, float]]] = [[] for _ in range(len(verts))]
    cnode_to_bone: dict[int, int] = {}
    cnode_axes: dict[int, dict[str, tuple[list[float], list[float]]]] = {}
    for nm, props, _ in conns_node:
        if nm != "C" or len(props) < 3 or not isinstance(props[1], int) or not isinstance(props[2], int):
            continue
        cid, pid = props[1], props[2]
        rel = str(props[3]) if len(props) >= 4 else ""
        if cid in bone_id_to_idx and pid in bone_id_to_idx:
            bones[bone_id_to_idx[cid]].parent_index = bone_id_to_idx[pid]
        if cid in bone_id_to_idx and pid in subdeformer_data:
            b_idx = bone_id_to_idx[cid]
            for vi, w in zip(*subdeformer_data[pid]):
                if 0 <= vi < len(skin_weights) and w > 1e-5:
                    skin_weights[vi].append((b_idx, w))
        if cid in curve_node_prop and pid in bone_id_to_idx:
            cnode_to_bone[cid] = bone_id_to_idx[pid]
        if cid in curve_data and pid in curve_node_prop:
            axis = rel.split("|")[-1] if rel else ""
            if axis in ("X", "Y", "Z"):
                cnode_axes.setdefault(pid, {})[axis] = curve_data[cid]

    if cnode_axes:
        tracks: list[KeyframeTrack] = []
        max_dur = 0.0
        for cn_id, axes in cnode_axes.items():
            b_idx = cnode_to_bone.get(cn_id)
            if b_idx is None: continue
            prop = curve_node_prop[cn_id]
            all_t = sorted({t for ts, _ in axes.values() for t in ts})
            if not all_t: continue
            max_dur = max(max_dur, all_t[-1])

            def sample_ax(ax: str, t: float, default: float) -> float:
                if ax not in axes: return default
                ts, vs = axes[ax]
                if not ts: return default
                if t <= ts[0]: return vs[0]
                if t >= ts[-1]: return vs[-1]
                for i in range(len(ts) - 1):
                    if ts[i] <= t <= ts[i + 1]:
                        sp = ts[i + 1] - ts[i]
                        return vs[i] + (vs[i + 1] - vs[i]) * (0.0 if sp <= 1e-9 else (t - ts[i]) / sp)
                return vs[-1]

            dv = 1.0 if prop == "scale" else 0.0
            keys = [(t, Vec3(sample_ax("X", t, dv), sample_ax("Y", t, dv), sample_ax("Z", t, dv))) for t in all_t]
            tracks.append(KeyframeTrack(bones[b_idx].name, prop, keys))
        if tracks:
            clips["Default"] = AnimationClip("Default", max_dur, tracks)

    skeleton = Skeleton(bones, skin_weights, clips) if bones else None
    return Mesh(p.stem, verts, faces, uvs, face_uvs, default_texture=default_tex, skeleton=skeleton)


def _load_fbx_ascii(p: Path, text: str) -> Mesh:
    def extract(label: str) -> list[float]:
        m = re.search(rf"{label}\s*:\s*\*\d+\s*\{{\s*a\s*:\s*([^}}]+)\}}", text) or re.search(rf"{label}\s*:\s*([0-9eE.+\-,\s]+)", text)
        return [float(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()] if m else []

    v_raw = extract("Vertices")
    verts = [Vec3(v_raw[i], v_raw[i + 1], v_raw[i + 2]) for i in range(0, len(v_raw) - 2, 3)]
    faces = _triangulate_fbx_poly_indices([int(x) for x in extract("PolygonVertexIndex")])
    uv_raw = extract(r"\bUV")
    uvs = [Vec2(uv_raw[i], uv_raw[i + 1]) for i in range(0, len(uv_raw) - 1, 2)]
    bones = [Bone(bm.group(1), idx, -1) for idx, bm in enumerate(re.finditer(r'Model\s*:\s*\d+\s*,\s*"Model::([^"]+)"\s*,\s*"LimbNode"', text))]
    default_tex = None
    fm = re.search(r'(?:RelativeFilename|FileName)\s*:\s*"([^"]+)"', text)
    if fm and (p.parent / Path(fm.group(1)).name).is_file():
        try:
            default_tex = Texture.load(p.parent / Path(fm.group(1)).name)
        except Exception:
            pass
    return Mesh(p.stem, verts, faces, uvs, default_texture=default_tex, skeleton=Skeleton(bones) if bones else None)


def load_fbx(path: str | Path) -> Mesh:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"FBX file not found: '{p}'")
    data = p.read_bytes()
    return _load_fbx_binary(p, data) if data.startswith(b"Kaydara FBX Binary  \x00") else _load_fbx_ascii(p, data.decode("utf-8", errors="ignore"))


def load_mesh(path: str | Path) -> Mesh:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".obj": return load_obj(p)
    if ext == ".fbx": return load_fbx(p)
    if ext in (".gltf", ".glb"): return load_gltf(p)
    if ext == ".stl": return load_stl(p)
    if ext == ".ply": return load_ply(p)
    raise ValueError(f"unsupported 3D model format '{ext}' (supported: .obj, .fbx, .gltf, .glb, .stl, .ply)")
