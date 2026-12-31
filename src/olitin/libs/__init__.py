"""Built-in standard libraries for Olitin's `import` statement."""

from olitin.libs.glide import build_glide_module

BUILTIN_LIBS = {
    "glide": build_glide_module,
}

__all__ = ["BUILTIN_LIBS", "build_glide_module"]
