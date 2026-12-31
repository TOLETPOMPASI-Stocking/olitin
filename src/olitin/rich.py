"""HTML / Roblox RichText-style terminal formatting for richPrint, richInput, and richFormat."""

import re

from olitin.values import Color

_TAG_RE = re.compile(r"<(/?)([A-Za-z][A-Za-z0-9]*)([^>]*)>")
_ATTR_RE = re.compile(r'([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'>]+))')
_RGB_RE = re.compile(r"^rgb\s*\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$", re.IGNORECASE)


def _parse_color(raw: str, named_colors: dict[str, tuple[int, int, int]]) -> Color | None:
    s = raw.strip()
    if not s:
        return None
    low = s.lower()
    if low in named_colors:
        r, g, b = named_colors[low]
        return Color.from_rgb(r, g, b)
    m = _RGB_RE.match(s)
    if m:
        return Color.from_rgb(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if s.startswith("#") or len(s) in (3, 6):
        try:
            return Color.from_hex(s)
        except ValueError:
            return None
    return None


def _build_ansi_state(
    fg_stack: list[Color],
    bg_stack: list[Color],
    bold: int,
    italic: int,
    underline: int,
    strike: int,
    dim: int,
) -> str:
    parts = ["\033[0m"]
    if bold > 0:
        parts.append("\033[1m")
    if dim > 0:
        parts.append("\033[2m")
    if italic > 0:
        parts.append("\033[3m")
    if underline > 0:
        parts.append("\033[4m")
    if strike > 0:
        parts.append("\033[9m")
    if fg_stack:
        parts.append(fg_stack[-1].ansi_fg())
    if bg_stack:
        parts.append(bg_stack[-1].ansi_bg())
    return "".join(parts)


def _unescape_entities(text: str) -> str:
    return (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
        .replace("&amp;", "&")
    )


def format_rich_text(text: str, named_colors: dict[str, tuple[int, int, int]]) -> str:
    """Convert Roblox/HTML-like markup tags into ANSI terminal escape codes."""
    fg_stack: list[Color] = []
    bg_stack: list[Color] = []
    bold = 0
    italic = 0
    underline = 0
    strike = 0
    dim = 0
    tag_stack: list[tuple[str, str]] = []
    styled = False

    out: list[str] = []
    pos = 0

    for m in _TAG_RE.finditer(text):
        start, end = m.span()
        if start > pos:
            out.append(_unescape_entities(text[pos:start]))
        pos = end

        is_close = m.group(1) == "/"
        tag = m.group(2).lower()
        attr_str = m.group(3) or ""

        if tag == "br":
            out.append("\n")
            continue

        if not is_close:
            attrs: dict[str, str] = {}
            for am in _ATTR_RE.finditer(attr_str):
                val = am.group(2) if am.group(2) is not None else (
                    am.group(3) if am.group(3) is not None else (am.group(4) or "")
                )
                attrs[am.group(1).lower()] = val

            if "=" in attr_str and not attrs and attr_str.lstrip().startswith("="):
                raw_eq = attr_str.lstrip()[1:].strip().strip('"').strip("'")
                attrs["color"] = raw_eq

            if tag in ("b", "strong"):
                bold += 1
                tag_stack.append((tag, "bold"))
                styled = True
                out.append("\033[1m")
            elif tag in ("i", "em"):
                italic += 1
                tag_stack.append((tag, "italic"))
                styled = True
                out.append("\033[3m")
            elif tag == "u":
                underline += 1
                tag_stack.append((tag, "underline"))
                styled = True
                out.append("\033[4m")
                if "color" in attrs:
                    c = _parse_color(attrs["color"], named_colors)
                    if c is not None:
                        fg_stack.append(c)
                        tag_stack.append((tag, "fg_extra"))
                        out.append(c.ansi_fg())
            elif tag in ("s", "strike", "del"):
                strike += 1
                tag_stack.append((tag, "strike"))
                styled = True
                out.append("\033[9m")
            elif tag == "dim":
                dim += 1
                tag_stack.append((tag, "dim"))
                styled = True
                out.append("\033[2m")
            elif tag in ("font", "color", "c", "span"):
                c_raw = attrs.get("color") or attrs.get("fg") or ""
                bg_raw = attrs.get("bg") or attrs.get("bgcolor") or ""
                c = _parse_color(c_raw, named_colors) if c_raw else None
                bgc = _parse_color(bg_raw, named_colors) if bg_raw else None
                if c is not None:
                    fg_stack.append(c)
                    tag_stack.append((tag, "fg"))
                    styled = True
                    out.append(c.ansi_fg())
                if bgc is not None:
                    bg_stack.append(bgc)
                    tag_stack.append((tag, "bg"))
                    styled = True
                    out.append(bgc.ansi_bg())
                if c is None and bgc is None:
                    tag_stack.append((tag, "noop"))
            elif tag in ("bg", "mark"):
                c_raw = attrs.get("color") or attrs.get("bg") or ("yellow" if tag == "mark" else "")
                bgc = _parse_color(c_raw, named_colors) if c_raw else None
                if bgc is not None:
                    bg_stack.append(bgc)
                    tag_stack.append((tag, "bg"))
                    styled = True
                    out.append(bgc.ansi_bg())
                else:
                    tag_stack.append((tag, "noop"))
            else:
                out.append(m.group(0))
            continue

        if tag not in ("b", "strong", "i", "em", "u", "s", "strike", "del", "dim", "font", "color", "c", "span", "bg", "mark"):
            out.append(m.group(0))
            continue

        popped = False
        while tag_stack:
            t_name, eff = tag_stack[-1]
            if t_name == tag and eff == "fg_extra":
                tag_stack.pop()
                if fg_stack:
                    fg_stack.pop()
                popped = True
                continue
            if t_name == tag or (
                tag in ("b", "strong") and t_name in ("b", "strong")
            ) or (
                tag in ("i", "em") and t_name in ("i", "em")
            ) or (
                tag in ("s", "strike", "del") and t_name in ("s", "strike", "del")
            ):
                tag_stack.pop()
                if eff == "bold":
                    bold = max(0, bold - 1)
                elif eff == "italic":
                    italic = max(0, italic - 1)
                elif eff == "underline":
                    underline = max(0, underline - 1)
                elif eff == "strike":
                    strike = max(0, strike - 1)
                elif eff == "dim":
                    dim = max(0, dim - 1)
                elif eff == "fg" and fg_stack:
                    fg_stack.pop()
                elif eff == "bg" and bg_stack:
                    bg_stack.pop()
                popped = True
                if tag_stack and tag_stack[-1][0] == t_name and eff == "bg" and tag_stack[-1][1] == "fg":
                    tag_stack.pop()
                    if fg_stack:
                        fg_stack.pop()
                break
            break

        if popped:
            out.append(_build_ansi_state(fg_stack, bg_stack, bold, italic, underline, strike, dim))

    if pos < len(text):
        out.append(_unescape_entities(text[pos:]))

    if styled and (fg_stack or bg_stack or bold or italic or underline or strike or dim):
        out.append("\033[0m")

    return "".join(out)
