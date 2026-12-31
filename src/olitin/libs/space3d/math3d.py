"""3D & 2D vector math, Euler rotation matrices, and Roblox-style basis vectors."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Vec2:
    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: "Vec2") -> "Vec2":
        return Vec2(self.x - other.x, self.y - other.y)

    def __neg__(self) -> "Vec2":
        return Vec2(-self.x, -self.y)

    def __mul__(self, other) -> "Vec2":
        if isinstance(other, Vec2):
            return Vec2(self.x * other.x, self.y * other.y)
        s = float(other)
        return Vec2(self.x * s, self.y * s)

    def __truediv__(self, other) -> "Vec2":
        if isinstance(other, Vec2):
            return Vec2(self.x / other.x, self.y / other.y)
        s = float(other)
        return Vec2(self.x / s, self.y / s)

    @property
    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def normalize(self) -> "Vec2":
        l = self.length
        return Vec2(0.0, 0.0) if l <= 1e-12 else Vec2(self.x / l, self.y / l)

    def dot(self, other: "Vec2") -> float:
        return self.x * other.x + self.y * other.y

    def distance(self, other: "Vec2") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def lerp(self, other: "Vec2", alpha: float) -> "Vec2":
        a = float(alpha)
        return Vec2(self.x + (other.x - self.x) * a, self.y + (other.y - self.y) * a)


@dataclass(frozen=True)
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __neg__(self) -> "Vec3":
        return Vec3(-self.x, -self.y, -self.z)

    def __mul__(self, other) -> "Vec3":
        if isinstance(other, Vec3):
            return Vec3(self.x * other.x, self.y * other.y, self.z * other.z)
        s = float(other)
        return Vec3(self.x * s, self.y * s, self.z * s)

    def __truediv__(self, other) -> "Vec3":
        if isinstance(other, Vec3):
            return Vec3(self.x / other.x, self.y / other.y, self.z / other.z)
        s = float(other)
        return Vec3(self.x / s, self.y / s, self.z / s)

    @property
    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def normalize(self) -> "Vec3":
        l = self.length
        return Vec3(0.0, 0.0, 0.0) if l <= 1e-12 else Vec3(self.x / l, self.y / l, self.z / l)

    def dot(self, other: "Vec3") -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other: "Vec3") -> "Vec3":
        return Vec3(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    def distance(self, other: "Vec3") -> float:
        dx, dy, dz = self.x - other.x, self.y - other.y, self.z - other.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)

    def lerp(self, other: "Vec3", alpha: float) -> "Vec3":
        a = float(alpha)
        return Vec3(
            self.x + (other.x - self.x) * a,
            self.y + (other.y - self.y) * a,
            self.z + (other.z - self.z) * a,
        )


def euler_to_matrix(rot_deg: Vec3) -> tuple[tuple[float, float, float], ...]:
    rx, ry, rz = math.radians(rot_deg.x), math.radians(rot_deg.y), math.radians(rot_deg.z)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    return (
        (cy * cz + sy * sx * sz, -cy * sz + sy * sx * cz, sy * cx),
        (cx * sz, cx * cz, -sx),
        (-sy * cz + cy * sx * sz, sy * sz + cy * sx * cz, cy * cx),
    )


def mat_mul_vec3(m, v: Vec3) -> Vec3:
    return Vec3(
        m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z,
        m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z,
        m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z,
    )


def mat_transpose_mul_vec3(m, v: Vec3) -> Vec3:
    return Vec3(
        m[0][0] * v.x + m[1][0] * v.y + m[2][0] * v.z,
        m[0][1] * v.x + m[1][1] * v.y + m[2][1] * v.z,
        m[0][2] * v.x + m[1][2] * v.y + m[2][2] * v.z,
    )


def mat_mul_mat(a, b):
    return tuple(
        tuple(a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] for c in range(3))
        for r in range(3)
    )


def matrix_to_euler(m) -> Vec3:
    sx = max(-1.0, min(1.0, -m[1][2]))
    rx = math.asin(sx)
    if abs(m[1][2]) < 0.99999:
        ry = math.atan2(m[0][2], m[2][2])
        rz = math.atan2(m[1][0], m[1][1])
    else:
        ry = math.atan2(-m[2][0], m[0][0])
        rz = 0.0
    return Vec3(math.degrees(rx), math.degrees(ry), math.degrees(rz))


def rotate_vec3(v: Vec3, rot_deg: Vec3) -> Vec3:
    return mat_mul_vec3(euler_to_matrix(rot_deg), v)


def inverse_rotate_vec3(v: Vec3, rot_deg: Vec3) -> Vec3:
    return mat_transpose_mul_vec3(euler_to_matrix(rot_deg), v)


def basis_vectors(rot_deg: Vec3) -> tuple[Vec3, Vec3, Vec3]:
    m = euler_to_matrix(rot_deg)
    return (
        Vec3(m[0][0], m[1][0], m[2][0]).normalize(),
        Vec3(m[0][1], m[1][1], m[2][1]).normalize(),
        Vec3(m[0][2], m[1][2], m[2][2]).normalize(),
    )


def look_at_rotation(eye: Vec3, target: Vec3) -> Vec3:
    d = (target - eye).normalize()
    if d.length <= 1e-12:
        return Vec3(0.0, 0.0, 0.0)
    yaw = math.degrees(math.atan2(d.x, d.z))
    pitch = math.degrees(-math.asin(max(-1.0, min(1.0, d.y))))
    return Vec3(pitch, yaw, 0.0)
