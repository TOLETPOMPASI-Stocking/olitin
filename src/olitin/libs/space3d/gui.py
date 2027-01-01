"""Roblox-inspired 2D GUI, Layout, Modifier, and BillboardGui system for space3d."""

from dataclasses import dataclass, field
import math

from olitin.libs.space3d.math3d import Vec2, Vec3, euler_to_matrix, mat_transpose_mul_vec3
from olitin.libs.space3d.textures import AnimatedTexture, Texture
from olitin.values import Color


# --- Layout & Visual Modifiers (Roblox Studio style) ---

@dataclass
class UICorner:
    radius: float = 8.0


@dataclass
class UIStroke:
    color: Color = field(default_factory=lambda: Color.from_rgb(255, 255, 255))
    thickness: float = 2.0
    transparency: float = 0.0


@dataclass
class UIShadow:
    color: Color = field(default_factory=lambda: Color.from_rgb(0, 0, 0))
    offset: Vec2 = field(default_factory=lambda: Vec2(4.0, 4.0))
    transparency: float = 0.45
    blur: float = 4.0


@dataclass
class UIPadding:
    top: float = 8.0
    bottom: float = 8.0
    left: float = 8.0
    right: float = 8.0


@dataclass
class UIGradient:
    color_a: Color = field(default_factory=lambda: Color.from_rgb(6, 182, 212))
    color_b: Color = field(default_factory=lambda: Color.from_rgb(168, 85, 247))
    rotation: float = 0.0  # degrees: 0 = left->right, 90 = top->bottom


@dataclass
class UIScale:
    scale: float = 1.0


@dataclass
class UIAspectRatioConstraint:
    ratio: float = 1.0  # width / height


@dataclass
class UIListLayout:
    direction: str = "vertical"          # "vertical" | "horizontal"
    padding: float = 8.0
    horizontal_align: str = "left"       # "left" | "center" | "right"
    vertical_align: str = "top"          # "top" | "center" | "bottom"


@dataclass
class UIGridLayout:
    cell_size: Vec2 = field(default_factory=lambda: Vec2(64.0, 64.0))
    cell_padding: Vec2 = field(default_factory=lambda: Vec2(8.0, 8.0))
    columns: int = 0                     # 0 = auto-fit from container width


UI_MODIFIER_TYPES = (
    UICorner,
    UIStroke,
    UIShadow,
    UIPadding,
    UIGradient,
    UIScale,
    UIAspectRatioConstraint,
    UIListLayout,
    UIGridLayout,
)


def _anchor_factors(anchor: str) -> tuple[float, float]:
    a = str(anchor).strip().lower().replace("_", "-")
    mapping = {
        "top-left": (0.0, 0.0),
        "top-center": (0.5, 0.0),
        "top-right": (1.0, 0.0),
        "left-center": (0.0, 0.5),
        "center-left": (0.0, 0.5),
        "center": (0.5, 0.5),
        "right-center": (1.0, 0.5),
        "center-right": (1.0, 0.5),
        "bottom-left": (0.0, 1.0),
        "bottom-center": (0.5, 1.0),
        "bottom-right": (1.0, 1.0),
    }
    return mapping.get(a, (0.0, 0.0))


class UIElement:
    """Base class for Frame, TextLabel, TextButton, ImageLabel, ImageButton, ProgressBar, TextBox, ScrollingFrame, BillboardGui."""

    def __init__(
        self,
        kind: str,
        *,
        name: str = "",
        position: Vec2 | None = None,
        size: Vec2 | None = None,
        anchor: str = "top-left",
        color: Color | None = None,
        transparency: float = 0.0,
        visible: bool = True,
        render: bool = True,
        z_index: int = 1,
        rotation: float = 0.0,
        clip_descendants: bool = False,
        # Text properties
        text: str = "",
        font_size: int = 18,
        text_color: Color | None = None,
        align: str = "center",
        bold: bool = False,
        # Button properties
        hover_color: Color | None = None,
        pressed_color: Color | None = None,
        on_click=None,
        on_hover=None,
        on_leave=None,
        # Image properties
        image: Texture | None = None,
        # ProgressBar properties
        value: float = 100.0,
        max_value: float = 100.0,
        fill_color: Color | None = None,
        bg_color: Color | None = None,
        show_text: bool = False,
        # TextBox properties
        placeholder: str = "",
        on_submit=None,
        on_change=None,
        # ScrollingFrame properties
        scroll_speed: float = 28.0,
        # BillboardGui properties
        adornee=None,  # Object3D or Vec3
        studs_offset: Vec3 | None = None,
        max_distance: float = 120.0,
        # Shorthand modifier fields
        corner_radius: float = 0.0,
        border_width: float = 0.0,
        border_color: Color | None = None,
        scene=None,
    ):
        self.kind = kind
        self.name = name or kind
        self.position = position or Vec2(0.0, 0.0)
        self.size = size or Vec2(160.0, 44.0)
        self.anchor = anchor
        self.color = color or (
            Color.from_rgb(30, 41, 59) if kind in ("Frame", "ScrollingFrame", "TextBox")
            else Color.from_rgb(51, 65, 85) if kind in ("TextButton", "ImageButton")
            else Color.from_rgb(255, 255, 255)
        )
        self.transparency = max(0.0, min(1.0, float(transparency)))
        if kind in ("TextLabel", "BillboardGui") and color is None and transparency == 0.0:
            self.transparency = 1.0  # transparent background by default for labels/billboards
        self.visible = bool(visible)
        self.render = bool(render)
        self.z_index = int(z_index)
        self.rotation = float(rotation)
        self.clip_descendants = bool(clip_descendants) or (kind == "ScrollingFrame")

        # Text
        self.text = str(text)
        self.font_size = max(8, int(font_size))
        self.text_color = text_color or Color.from_rgb(248, 250, 252)
        self.align = align
        self.bold = bool(bold)

        # Button / hover state
        self.hover_color = hover_color
        self.pressed_color = pressed_color
        self.on_click = on_click
        self.on_hover = on_hover
        self.on_leave = on_leave
        self._hovered = False
        self._pressed = False

        # Image
        self.image: Texture | None = image

        # ProgressBar
        self.value = float(value)
        self.max_value = max(1e-6, float(max_value))
        self.fill_color = fill_color or Color.from_rgb(34, 197, 94)
        self.bg_color = bg_color or Color.from_rgb(30, 41, 59)
        self.show_text = bool(show_text)

        # TextBox
        self.placeholder = str(placeholder)
        self.focused = False
        self.on_submit = on_submit
        self.on_change = on_change

        # ScrollingFrame
        self.scroll_y = 0.0
        self.max_scroll = 0.0
        self.scroll_speed = float(scroll_speed)

        # BillboardGui
        self.adornee = adornee
        self.studs_offset = studs_offset or Vec3(0.0, 1.8, 0.0)
        self.max_distance = float(max_distance)
        self._billboard_visible = True

        # Hierarchy & Modifiers
        self.scene = scene
        self.parent: "UIElement | None" = None
        self.children: list["UIElement"] = []
        self.modifiers: list[object] = []
        self.emitters: list[object] = []

        if corner_radius > 0.0:
            self.modifiers.append(UICorner(radius=float(corner_radius)))
        if border_width > 0.0:
            self.modifiers.append(UIStroke(color=border_color or Color.from_rgb(148, 163, 184), thickness=float(border_width)))

        # Computed absolute rect in screen pixels: (x, y, w, h)
        self.abs_rect: tuple[float, float, float, float] = (0.0, 0.0, self.size.x, self.size.y)

    @property
    def focus(self) -> bool:
        return self.render

    @focus.setter
    def focus(self, val: bool) -> None:
        self.render = bool(val)

    def add(self, child) -> object:
        if isinstance(child, UI_MODIFIER_TYPES):
            # Replace existing modifier of the same class so updates are clean
            self.modifiers = [m for m in self.modifiers if type(m) is not type(child)]
            self.modifiers.append(child)
            return child
        if isinstance(child, UIElement):
            if child.parent is not None and child in child.parent.children:
                child.parent.children.remove(child)
            elif self.scene is not None and child in self.scene.gui.roots:
                self.scene.gui.roots.remove(child)
            child.parent = self
            child.scene = self.scene
            self.children.append(child)
            return child
        # ParticleEmitter2D / ParticleEmitter3D attached to UI
        if hasattr(child, "attach_parent"):
            child.attach_parent(self)
            if child not in self.emitters:
                self.emitters.append(child)
            if self.scene is not None and child not in self.scene.emitters:
                self.scene.emitters.append(child)
            return child
        raise TypeError(f"cannot add {type(child).__name__} to UIElement")

    def remove(self, child) -> None:
        if child in self.children:
            self.children.remove(child)
            child.parent = None
        elif child in self.modifiers:
            self.modifiers.remove(child)
        elif child in self.emitters:
            self.emitters.remove(child)

    def get_modifier(self, cls):
        for m in self.modifiers:
            if isinstance(m, cls):
                return m
        return None

    def contains_point(self, px: float, py: float) -> bool:
        x, y, w, h = self.abs_rect
        return x <= px <= x + w and y <= py <= y + h


def project_world_to_screen(scene, world_pos: Vec3) -> tuple[float, float, float] | None:
    """Project a 3D world point to 2D screen (sx, sy, depth). Returns None if behind camera."""
    cam = scene.camera
    cam_m = euler_to_matrix(cam.rotation)
    cv = mat_transpose_mul_vec3(cam_m, world_pos - cam.position)
    if cv.z <= cam.near:
        return None
    w = max(1.0, float(scene.width))
    h = max(1.0, float(scene.height))
    aspect = w / h
    f = 1.0 / math.tan(math.radians(cam.fov) * 0.5)
    px = (cv.x * f / (cv.z * aspect)) * 0.5 + 0.5
    py = 0.5 - (cv.y * f / cv.z) * 0.5
    return px * w, py * h, cv.z


class GUIManager:
    """Manages all 2D GUI trees, BillboardGuis, layout passes, and mouse/keyboard UI interaction."""

    def __init__(self, scene):
        self.scene = scene
        self.roots: list[UIElement] = []
        self.focused_textbox: UIElement | None = None

    def add_root(self, elem: UIElement) -> UIElement:
        elem.scene = self.scene
        elem.parent = None
        self.roots.append(elem)
        return elem

    def remove(self, elem: UIElement) -> None:
        if elem in self.roots:
            self.roots.remove(elem)
        elif elem.parent is not None:
            elem.parent.remove(elem)

    def clear(self) -> None:
        self.roots.clear()
        self.focused_textbox = None

    def all_visible_elements(self) -> list[UIElement]:
        """Return all rendered elements in hierarchical Z-order (parent always before its children, siblings sorted by z_index)."""
        self.update_layout()
        ordered: list[UIElement] = []

        def walk(el: UIElement):
            if not el.visible or not el.render:
                return
            if el.kind == "BillboardGui" and not el._billboard_visible:
                return
            ordered.append(el)
            if el.children:
                kids = sorted(enumerate(el.children), key=lambda pair: (pair[1].z_index, pair[0]))
                for _, ch in kids:
                    walk(ch)

        roots_sorted = sorted(enumerate(self.roots), key=lambda pair: (pair[1].z_index, pair[0]))
        for _, r in roots_sorted:
            walk(r)
        return ordered

    def update_textures(self, dt: float) -> None:
        def walk(el: UIElement):
            if isinstance(el.image, AnimatedTexture):
                el.image.update(dt)
            for ch in el.children:
                walk(ch)
        for r in self.roots:
            walk(r)

    def update_layout(self) -> None:
        """Compute `abs_rect` for all elements honoring anchors, UIPadding, UIScale, UIAspectRatioConstraint, UIListLayout, UIGridLayout, and BillboardGui."""
        sw, sh = float(self.scene.width), float(self.scene.height)

        def compute(el: UIElement, px: float, py: float, pw: float, ph: float, forced_rect=None):
            if el.kind == "BillboardGui":
                target_pos = None
                if el.adornee is not None:
                    target_pos = el.adornee.position if hasattr(el.adornee, "position") else el.adornee
                if isinstance(target_pos, Vec3):
                    wp = target_pos + el.studs_offset
                    proj = project_world_to_screen(self.scene, wp)
                    if proj is None or proj[2] > el.max_distance:
                        el._billboard_visible = False
                        el.abs_rect = (-9999.0, -9999.0, 0.0, 0.0)
                        return
                    el._billboard_visible = True
                    sx, sy, _ = proj
                    bw, bh = el.size.x, el.size.y
                    scale_mod = el.get_modifier(UIScale)
                    if scale_mod is not None:
                        bw *= scale_mod.scale
                        bh *= scale_mod.scale
                    ax, ay = sx - bw * 0.5, sy - bh * 0.5
                    el.abs_rect = (ax, ay, bw, bh)
                else:
                    el._billboard_visible = False
                    return
            elif forced_rect is not None:
                ax, ay, bw, bh = forced_rect
                el.abs_rect = (ax, ay, bw, bh)
            else:
                bw, bh = el.size.x, el.size.y
                ar = el.get_modifier(UIAspectRatioConstraint)
                if ar is not None and ar.ratio > 0:
                    bh = bw / ar.ratio
                sc_mod = el.get_modifier(UIScale)
                if sc_mod is not None:
                    bw *= sc_mod.scale
                    bh *= sc_mod.scale
                fx, fy = _anchor_factors(el.anchor)
                ax = px + pw * fx - bw * fx + el.position.x
                ay = py + ph * fy - bh * fy + el.position.y
                el.abs_rect = (ax, ay, bw, bh)

            ax, ay, bw, bh = el.abs_rect
            pad = el.get_modifier(UIPadding)
            in_x = ax + (pad.left if pad else 0.0)
            in_y = ay + (pad.top if pad else 0.0)
            in_w = max(0.0, bw - ((pad.left + pad.right) if pad else 0.0))
            in_h = max(0.0, bh - ((pad.top + pad.bottom) if pad else 0.0))

            if el.kind == "ScrollingFrame":
                in_y -= el.scroll_y

            list_lay = el.get_modifier(UIListLayout)
            grid_lay = el.get_modifier(UIGridLayout)
            vis_kids = [c for c in el.children if c.visible and c.render]

            if list_lay is not None:
                horiz = list_lay.direction.lower().startswith("h")
                cursor = 0.0
                total_content = 0.0
                for ch in vis_kids:
                    cw, ch_h = ch.size.x, ch.size.y
                    ar = ch.get_modifier(UIAspectRatioConstraint)
                    if ar is not None and ar.ratio > 0:
                        ch_h = cw / ar.ratio
                    sm = ch.get_modifier(UIScale)
                    if sm is not None:
                        cw *= sm.scale
                        ch_h *= sm.scale
                    if horiz:
                        cx = in_x + cursor
                        if list_lay.vertical_align == "center":
                            cy = in_y + (in_h - ch_h) * 0.5
                        elif list_lay.vertical_align == "bottom":
                            cy = in_y + in_h - ch_h
                        else:
                            cy = in_y
                        cursor += cw + list_lay.padding
                        total_content = max(total_content, ch_h)
                    else:
                        if list_lay.horizontal_align == "center":
                            cx = in_x + (in_w - cw) * 0.5
                        elif list_lay.horizontal_align == "right":
                            cx = in_x + in_w - cw
                        else:
                            cx = in_x
                        cy = in_y + cursor
                        cursor += ch_h + list_lay.padding
                        total_content = cursor
                    compute(ch, in_x, in_y, in_w, in_h, forced_rect=(cx, cy, cw, ch_h))
                if el.kind == "ScrollingFrame":
                    el.max_scroll = max(0.0, total_content - in_h)
                    el.scroll_y = max(0.0, min(el.max_scroll, el.scroll_y))
            elif grid_lay is not None:
                cw, ch_h = grid_lay.cell_size.x, grid_lay.cell_size.y
                px_pad, py_pad = grid_lay.cell_padding.x, grid_lay.cell_padding.y
                cols = grid_lay.columns if grid_lay.columns > 0 else max(1, int((in_w + px_pad) // max(1.0, cw + px_pad)))
                max_y_end = 0.0
                for idx, ch in enumerate(vis_kids):
                    r_i, c_i = divmod(idx, cols)
                    cx = in_x + c_i * (cw + px_pad)
                    cy = in_y + r_i * (ch_h + py_pad)
                    max_y_end = max(max_y_end, (r_i + 1) * (ch_h + py_pad))
                    compute(ch, in_x, in_y, in_w, in_h, forced_rect=(cx, cy, cw, ch_h))
                if el.kind == "ScrollingFrame":
                    el.max_scroll = max(0.0, max_y_end - in_h)
                    el.scroll_y = max(0.0, min(el.max_scroll, el.scroll_y))
            else:
                max_end = 0.0
                for ch in el.children:
                    if not ch.visible or not ch.render:
                        continue
                    compute(ch, in_x, in_y, in_w, in_h)
                    max_end = max(max_end, (ch.abs_rect[1] + ch.abs_rect[3]) - in_y)
                if el.kind == "ScrollingFrame":
                    el.max_scroll = max(0.0, max_end - in_h)
                    el.scroll_y = max(0.0, min(el.max_scroll, el.scroll_y))

        for r in self.roots:
            if r.visible and r.render:
                compute(r, 0.0, 0.0, sw, sh)

    def _fire_cb(self, cb, args: list):
        if cb is None or cb.kind in ("null", "void"):
            return
        interp = self.scene.interp
        if interp is None:
            return
        from olitin.ast import Node
        interp.call_value(cb, args, Node(1, 1))

    def process_pointer(self, mx: float, my: float, pressed_left: bool, released_left: bool, wheel: float) -> bool:
        """Update hover/click/scroll/textbox focus. Returns True if pointer is over an interactive/opaque UI element."""
        from olitin.values import Value

        elems = self.all_visible_elements()
        top_hit = None
        over_any = False

        # Scan top-to-bottom (reverse draw order)
        for el in reversed(elems):
            if el.kind == "BillboardGui":
                continue
            hit = el.contains_point(mx, my)
            if hit:
                if el.kind in ("TextButton", "ImageButton", "TextBox", "ScrollingFrame") or el.transparency < 0.99:
                    over_any = True
                if top_hit is None and el.kind in ("TextButton", "ImageButton", "TextBox", "ScrollingFrame"):
                    top_hit = el

        # Hover & leave transitions for buttons
        for el in elems:
            if el.kind in ("TextButton", "ImageButton"):
                is_hov = (el is top_hit)
                if is_hov and not el._hovered:
                    el._hovered = True
                    self._fire_cb(el.on_hover, [Value("ui_element", el)])
                elif not is_hov and el._hovered:
                    el._hovered = False
                    el._pressed = False
                    self._fire_cb(el.on_leave, [Value("ui_element", el)])

        if pressed_left:
            # Update TextBox focus
            if top_hit is not None and top_hit.kind == "TextBox":
                if self.focused_textbox is not None and self.focused_textbox is not top_hit:
                    self.focused_textbox.focused = False
                top_hit.focused = True
                self.focused_textbox = top_hit
            else:
                if self.focused_textbox is not None:
                    self.focused_textbox.focused = False
                    self.focused_textbox = None

            if top_hit is not None and top_hit.kind in ("TextButton", "ImageButton"):
                top_hit._pressed = True

        if released_left:
            for el in elems:
                if el.kind in ("TextButton", "ImageButton") and el._pressed:
                    el._pressed = False
                    if el is top_hit:
                        self._fire_cb(el.on_click, [Value("ui_element", el)])

        # Scroll hovered ScrollingFrame
        if abs(wheel) > 1e-6:
            for el in reversed(elems):
                if el.kind == "ScrollingFrame" and el.contains_point(mx, my):
                    el.scroll_y = max(0.0, min(el.max_scroll, el.scroll_y - wheel * el.scroll_speed))
                    break

        self.scene.mouse.is_over_ui = over_any
        return over_any

    def process_text_input(self, char: str = "", special: str = "") -> bool:
        """Forward keystrokes to the currently focused TextBox. Returns True if consumed."""
        tb = self.focused_textbox
        if tb is None or not tb.visible or not tb.render:
            return False
        from olitin.values import Value

        if special == "BACKSPACE":
            if tb.text:
                tb.text = tb.text[:-1]
                self._fire_cb(tb.on_change, [Value("string", tb.text)])
            return True
        if special == "ENTER":
            self._fire_cb(tb.on_submit, [Value("string", tb.text)])
            return True
        if char and ord(char[0]) >= 32:
            tb.text += char
            self._fire_cb(tb.on_change, [Value("string", tb.text)])
            return True
        return False


# --- Pygame / OpenGL Overlay GUI Renderer (with Global Caches for 60+ FPS) ---

_GUI_FONT_CACHE: dict[tuple[int, bool], object] = {}
_GUI_TEXT_CACHE: dict[tuple[str, int, bool, int, int, int], object] = {}
_GUI_GRAD_CACHE: dict[tuple, object] = {}
_GUI_IMG_CACHE: dict[tuple[int, int, int, int], object] = {}


def _get_cached_font(sz: int, bold: bool):
    import pygame
    key = (sz, bold)
    fnt = _GUI_FONT_CACHE.get(key)
    if fnt is None:
        fnt = pygame.font.SysFont("segoeui,arial,dejavusans", sz, bold=bold)
        _GUI_FONT_CACHE[key] = fnt
    return fnt


def _get_cached_text(text: str, sz: int, bold: bool, rgb: tuple[int, int, int]):
    key = (text, sz, bold, rgb[0], rgb[1], rgb[2])
    surf = _GUI_TEXT_CACHE.get(key)
    if surf is None:
        if len(_GUI_TEXT_CACHE) > 256:
            _GUI_TEXT_CACHE.clear()
        surf = _get_cached_font(sz, bold).render(text, True, rgb)
        _GUI_TEXT_CACHE[key] = surf
    return surf


def _get_cached_gradient(iw: int, ih: int, ca: Color, cb: Color, rot: float, alpha: int):
    import pygame
    key = (iw, ih, ca.r255, ca.g255, ca.b255, cb.r255, cb.g255, cb.b255, int(round(rot)), alpha)
    surf = _GUI_GRAD_CACHE.get(key)
    if surf is None:
        if len(_GUI_GRAD_CACHE) > 64:
            _GUI_GRAD_CACHE.clear()
        panel = pygame.Surface((iw, ih), pygame.SRCALPHA)
        steps = max(2, min(24, iw if abs(math.cos(math.radians(rot))) >= 0.5 else ih))
        vertical = abs(math.sin(math.radians(rot))) > abs(math.cos(math.radians(rot)))
        for i in range(steps):
            t = i / max(1, steps - 1)
            gc = ca.lerp(cb, t)
            if vertical:
                y0 = int(i * ih / steps)
                y1 = int((i + 1) * ih / steps) + 1
                pygame.draw.rect(panel, (gc.r255, gc.g255, gc.b255, alpha), (0, y0, iw, max(1, y1 - y0)))
            else:
                x0 = int(i * iw / steps)
                x1 = int((i + 1) * iw / steps) + 1
                pygame.draw.rect(panel, (gc.r255, gc.g255, gc.b255, alpha), (x0, 0, max(1, x1 - x0), ih))
        _GUI_GRAD_CACHE[key] = panel
        surf = panel
    return surf


def render_gui_to_pygame_surface(scene, target_surf, ui_particles_fn=None, world_particles_fn=None) -> None:
    """Draw world-space 2D particles -> 2D GUI elements -> UI-space particles in clean back-to-front order."""
    import pygame

    # 1. World-space 2D billboards (smoke, clouds, mist) ALWAYS behind HUD & menus!
    if world_particles_fn is not None:
        world_particles_fn(target_surf)

    elems = scene.gui.all_visible_elements()

    for el in elems:
        if el.kind == "BillboardGui":
            continue
        x, y, w, h = el.abs_rect
        iw, ih = max(1, int(round(w))), max(1, int(round(h)))
        ix, iy = int(round(x)), int(round(y))

        corner = el.get_modifier(UICorner)
        rad = int(min(iw * 0.5, ih * 0.5, corner.radius)) if corner else 0
        shadow = el.get_modifier(UIShadow)
        stroke = el.get_modifier(UIStroke)
        grad = el.get_modifier(UIGradient)

        # 1. UIShadow
        if shadow is not None and el.transparency < 0.99:
            sa = int(max(0.0, min(1.0, (1.0 - shadow.transparency) * (1.0 - el.transparency))) * 255)
            if sa > 0:
                sh_s = pygame.Surface((iw, ih), pygame.SRCALPHA)
                pygame.draw.rect(sh_s, (shadow.color.r255, shadow.color.g255, shadow.color.b255, sa), (0, 0, iw, ih), border_radius=rad)
                target_surf.blit(sh_s, (int(round(x + shadow.offset.x)), int(round(y + shadow.offset.y))))

        # 2. Background fill (supports hover/pressed colors, UIGradient, transparency)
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

        alpha = int(max(0.0, min(1.0, 1.0 - el.transparency)) * 255)
        if alpha > 0:
            if grad is not None:
                panel = _get_cached_gradient(iw, ih, grad.color_a, grad.color_b, grad.rotation, alpha)
                target_surf.blit(panel, (ix, iy))
            elif alpha >= 254:
                pygame.draw.rect(target_surf, (bg_c.r255, bg_c.g255, bg_c.b255, 255), (ix, iy, iw, ih), border_radius=rad)
            else:
                panel = pygame.Surface((iw, ih), pygame.SRCALPHA)
                pygame.draw.rect(panel, (bg_c.r255, bg_c.g255, bg_c.b255, alpha), (0, 0, iw, ih), border_radius=rad)
                target_surf.blit(panel, (ix, iy))

        # 3. ProgressBar fill
        if el.kind == "ProgressBar":
            ratio = max(0.0, min(1.0, el.value / el.max_value))
            fw = int(round(iw * ratio))
            if fw > 0:
                fill_s = pygame.Surface((fw, ih), pygame.SRCALPHA)
                pygame.draw.rect(fill_s, (el.fill_color.r255, el.fill_color.g255, el.fill_color.b255, max(1, alpha)), (0, 0, fw, ih), border_radius=min(rad, fw // 2))
                target_surf.blit(fill_s, (ix, iy))

        # 4. ImageLabel / ImageButton texture (including AnimatedTexture!)
        if el.kind in ("ImageLabel", "ImageButton") and el.image is not None:
            tex = el.image
            ver = getattr(tex, "_gl_version", 0)
            ikey = (id(tex), ver, iw, ih)
            img_s = _GUI_IMG_CACHE.get(ikey)
            if img_s is None:
                if len(_GUI_IMG_CACHE) > 64:
                    _GUI_IMG_CACHE.clear()
                raw_s = pygame.image.frombuffer(tex.pixels, (tex.width, tex.height), "RGBA")
                img_s = pygame.transform.smoothscale(raw_s, (iw, ih))
                _GUI_IMG_CACHE[ikey] = img_s
            if alpha < 255:
                tmp = img_s.copy()
                tmp.set_alpha(alpha)
                target_surf.blit(tmp, (ix, iy))
            else:
                target_surf.blit(img_s, (ix, iy))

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
            ts = _get_cached_text(display_txt, el.font_size, el.bold, (txt_col.r255, txt_col.g255, txt_col.b255))
            ty = iy + (ih - ts.get_height()) // 2
            al = el.align.lower()
            if al == "left":
                tx = ix + 10
            elif al == "right":
                tx = ix + iw - ts.get_width() - 10
            else:
                tx = ix + (iw - ts.get_width()) // 2
            target_surf.blit(ts, (tx, ty))

        # 6. UIStroke (border)
        if stroke is not None and stroke.thickness > 0:
            sta = int(max(0.0, min(1.0, 1.0 - stroke.transparency)) * 255)
            st_s = pygame.Surface((iw, ih), pygame.SRCALPHA)
            pygame.draw.rect(
                st_s,
                (stroke.color.r255, stroke.color.g255, stroke.color.b255, sta),
                (0, 0, iw, ih),
                width=max(1, int(round(stroke.thickness))),
                border_radius=rad,
            )
            target_surf.blit(st_s, (ix, iy))
        elif el.kind == "TextBox" and el.focused:
            st_s = pygame.Surface((iw, ih), pygame.SRCALPHA)
            pygame.draw.rect(st_s, (6, 182, 212, 255), (0, 0, iw, ih), width=2, border_radius=rad)
            target_surf.blit(st_s, (ix, iy))

    if ui_particles_fn is not None:
        ui_particles_fn(target_surf)


def render_gui_to_tkinter(scene, canvas) -> None:
    """Fallback Tkinter renderer for 2D GUI elements."""
    for el in scene.gui.all_visible_elements():
        if el.kind == "BillboardGui":
            continue
        x, y, w, h = el.abs_rect
        shadow = el.get_modifier(UIShadow)
        if shadow is not None and el.transparency < 0.99:
            canvas.create_rectangle(x + shadow.offset.x, y + shadow.offset.y, x + w + shadow.offset.x, y + h + shadow.offset.y, fill=shadow.color.to_hex(), outline="")
        if el.transparency < 0.99:
            bg_c = el.bg_color if el.kind == "ProgressBar" else el.color
            stroke = el.get_modifier(UIStroke)
            canvas.create_rectangle(x, y, x + w, y + h, fill=bg_c.to_hex(), outline=stroke.color.to_hex() if stroke else "", width=stroke.thickness if stroke else 0)
        if el.kind == "ProgressBar":
            ratio = max(0.0, min(1.0, el.value / el.max_value))
            canvas.create_rectangle(x, y, x + w * ratio, y + h, fill=el.fill_color.to_hex(), outline="")
        txt = el.text or (el.placeholder if el.kind == "TextBox" else "")
        if txt:
            canvas.create_text(x + w * 0.5, y + h * 0.5, text=txt, fill=el.text_color.to_hex(), font=("Segoe UI", max(8, el.font_size // 2 + 4), "bold" if el.bold else "normal"))
