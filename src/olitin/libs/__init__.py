"""Built-in standard libraries for Olitin's `import` statement."""

from olitin.libs.glide import build_glide_module
from olitin.libs.space3d import build_space3d_module

BUILTIN_LIBS = {
    "glide": build_glide_module,
    "space3d": build_space3d_module,
}

__all__ = ["BUILTIN_LIBS", "build_glide_module", "build_space3d_module"]
