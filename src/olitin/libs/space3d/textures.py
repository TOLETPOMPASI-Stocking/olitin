"""Texture (.png, .jpg, .bmp, .webp, .gif) and Skybox loaders for space3d."""

from dataclasses import dataclass
import math
from pathlib import Path
import struct
import zlib

from olitin.values import Color


def _load_png_pure(data: bytes) -> tuple[int, int, bytes]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a valid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: list[bytes] = []
    palette: list[tuple[int, int, int]] = []
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, flt, interlace = struct.unpack(">IIBBBBB", chunk)
            if bit_depth != 8 or interlace != 0:
                raise ValueError("pure-Python PNG fallback supports 8-bit non-interlaced PNGs; install pillow for full format support")
        elif ctype == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk), 3)]
        elif ctype == b"IDAT":
            idat_chunks.append(chunk)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(b"".join(idat_chunks))
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if bpp is None:
        raise ValueError(f"unsupported PNG color type {color_type}")
    stride = width * bpp
    recon = bytearray(height * stride)
    src_i = 0

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        return a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)

    for y in range(height):
        flt = raw[src_i]
        src_i += 1
        row_off = y * stride
        for x in range(stride):
            val = raw[src_i]
            src_i += 1
            a = recon[row_off + x - bpp] if x >= bpp else 0
            b = recon[row_off - stride + x] if y > 0 else 0
            c = recon[row_off - stride + x - bpp] if (x >= bpp and y > 0) else 0
            if flt == 0: out = val
            elif flt == 1: out = (val + a) & 0xFF
            elif flt == 2: out = (val + b) & 0xFF
            elif flt == 3: out = (val + ((a + b) >> 1)) & 0xFF
            elif flt == 4: out = (val + paeth(a, b, c)) & 0xFF
            else: out = val
            recon[row_off + x] = out

    rgba = bytearray(width * height * 4)
    dst = 0
    for y in range(height):
        row_off = y * stride
        for x in range(width):
            p = row_off + x * bpp
            if color_type == 6:
                rgba[dst : dst + 4] = recon[p : p + 4]
            elif color_type == 2:
                rgba[dst : dst + 4] = bytes((recon[p], recon[p + 1], recon[p + 2], 255))
            elif color_type == 0:
                g = recon[p]
                rgba[dst : dst + 4] = bytes((g, g, g, 255))
            elif color_type == 4:
                g, a_v = recon[p], recon[p + 1]
                rgba[dst : dst + 4] = bytes((g, g, g, a_v))
            elif color_type == 3:
                r, g, b = palette[recon[p]]
                rgba[dst : dst + 4] = bytes((r, g, b, 255))
            dst += 4
    return width, height, bytes(rgba)


def _load_bmp_pure(data: bytes) -> tuple[int, int, bytes]:
    if not data.startswith(b"BM"):
        raise ValueError("not a BMP file")
    pixel_offset = struct.unpack_from("<I", data, 10)[0]
    width, height = struct.unpack_from("<ii", data, 18)
    bpp = struct.unpack_from("<H", data, 28)[0]
    if bpp not in (24, 32):
        raise ValueError("pure-Python BMP fallback supports 24/32-bit BMP; install pillow for other formats")
    top_down = height < 0
    h = abs(height)
    bytes_per_px = bpp // 8
    row_stride = ((width * bytes_per_px + 3) // 4) * 4
    rgba = bytearray(width * h * 4)
    for y in range(h):
        src_y = y if top_down else (h - 1 - y)
        row_start = pixel_offset + src_y * row_stride
        for x in range(width):
            p = row_start + x * bytes_per_px
            b, g, r = data[p], data[p + 1], data[p + 2]
            a = data[p + 3] if bytes_per_px == 4 else 255
            dst = (y * width + x) * 4
            rgba[dst : dst + 4] = bytes((r, g, b, a))
    return width, height, bytes(rgba)


@dataclass
class Texture:
    width: int
    height: int
    pixels: bytes
    path: str = "<memory>"

    @classmethod
    def from_bytes(cls, data: bytes, name: str = "<embedded>") -> "Texture":
        try:
            from io import BytesIO
            from PIL import Image
            img = Image.open(BytesIO(data)).convert("RGBA")
            return cls(img.width, img.height, img.tobytes(), path=name)
        except ImportError:
            if data.startswith(b"\x89PNG"):
                w, h, px = _load_png_pure(data)
                return cls(w, h, px, path=name)
            if data.startswith(b"BM"):
                w, h, px = _load_bmp_pure(data)
                return cls(w, h, px, path=name)
            raise RuntimeError(f"cannot decode image '{name}' without Pillow; run: olitin pip install pillow")

    @classmethod
    def load(cls, path: str | Path) -> "Texture":
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(f"texture file not found: '{p}'")
        return cls.from_bytes(p.read_bytes(), name=str(p))

    @classmethod
    def solid(cls, color: Color, width: int = 2, height: int = 2) -> "Texture":
        px = bytes((color.r255, color.g255, color.b255, 255)) * (width * height)
        return cls(width, height, px, path="<solid>")

    @classmethod
    def checker(cls, c1: Color, c2: Color, size: int = 64, cells: int = 8) -> "Texture":
        buf = bytearray(size * size * 4)
        cell_px = max(1, size // max(1, cells))
        for y in range(size):
            for x in range(size):
                c = c1 if ((x // cell_px) + (y // cell_px)) % 2 == 0 else c2
                dst = (y * size + x) * 4
                buf[dst : dst + 4] = bytes((c.r255, c.g255, c.b255, 255))
        return cls(size, size, bytes(buf), path="<checker>")

    def sample(self, u: float, v: float) -> tuple[int, int, int, int]:
        uu = u % 1.0
        vv = 1.0 - (v % 1.0)
        x = min(self.width - 1, max(0, int(uu * self.width)))
        y = min(self.height - 1, max(0, int(vv * self.height)))
        idx = (y * self.width + x) * 4
        return (self.pixels[idx], self.pixels[idx + 1], self.pixels[idx + 2], self.pixels[idx + 3])

    def average_color(self) -> tuple[int, int, int]:
        step = max(1, (self.width * self.height) // 256)
        r = g = b = cnt = 0
        total = self.width * self.height
        for i in range(0, total, step):
            idx = i * 4
            r += self.pixels[idx]
            g += self.pixels[idx + 1]
            b += self.pixels[idx + 2]
            cnt += 1
        return (255, 255, 255) if cnt == 0 else (r // cnt, g // cnt, b // cnt)


@dataclass
class Skybox:
    image: Texture | None = None
    faces: dict[str, Texture] | None = None
    top_color: Color = Color.from_rgb(35, 78, 150)
    bottom_color: Color = Color.from_rgb(135, 195, 245)

    def sample_direction(self, dx: float, dy: float, dz: float) -> tuple[int, int, int]:
        if self.faces:
            ax, ay, az = abs(dx), abs(dy), abs(dz)
            face_key = "front"
            u = v = 0.5
            if ax >= ay and ax >= az:
                if dx > 0:
                    face_key, u, v = "right", (-dz / ax + 1.0) * 0.5, (dy / ax + 1.0) * 0.5
                else:
                    face_key, u, v = "left", (dz / ax + 1.0) * 0.5, (dy / ax + 1.0) * 0.5
            elif ay >= ax and ay >= az:
                if dy > 0:
                    face_key, u, v = "up", (dx / ay + 1.0) * 0.5, (-dz / ay + 1.0) * 0.5
                else:
                    face_key, u, v = "down", (dx / ay + 1.0) * 0.5, (dz / ay + 1.0) * 0.5
            else:
                if dz >= 0:
                    face_key, u, v = "front", (dx / max(1e-6, az) + 1.0) * 0.5, (dy / max(1e-6, az) + 1.0) * 0.5
                else:
                    face_key, u, v = "back", (-dx / max(1e-6, az) + 1.0) * 0.5, (dy / max(1e-6, az) + 1.0) * 0.5
            tex = self.faces.get(face_key)
            if tex is not None:
                r, g, b, _ = tex.sample(u, v)
                return (r, g, b)

        if self.image is not None:
            u = 0.5 + math.atan2(dx, dz) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, dy))) / math.pi
            r, g, b, _ = self.image.sample(u, v)
            return (r, g, b)

        t = max(0.0, min(1.0, (dy + 1.0) * 0.5))
        c = self.bottom_color.lerp(self.top_color, t)
        return (c.r255, c.g255, c.b255)
