"""Bidirectional bridge between Olitin values and Python modules/objects (`pyimport`)."""

import importlib
from typing import Any

from olitin.errors import OlitinError
from olitin.values import (
    FALSE,
    NULL,
    PyObjectValue,
    TRUE,
    Table,
    Value,
    first_value,
    pack_multi,
)


def py_to_olitin(obj: Any) -> Value:
    """Convert a Python value into an Olitin Value."""
    if isinstance(obj, Value):
        return obj
    if obj is None:
        return NULL
    if isinstance(obj, bool):
        return TRUE if obj else FALSE
    if isinstance(obj, int):
        return Value("int", obj)
    if isinstance(obj, float):
        return Value("float", obj)
    if isinstance(obj, str):
        return Value("string", obj)
    if isinstance(obj, (list, tuple)):
        tbl = Table()
        for idx, item in enumerate(obj, start=1):
            tbl.set(Value("int", idx), py_to_olitin(item))
        return Value("table", tbl)
    if isinstance(obj, dict):
        tbl = Table()
        for k, v in obj.items():
            tbl.set(py_to_olitin(k), py_to_olitin(v))
        return Value("table", tbl)
    return Value("pyobject", PyObjectValue(obj))


def olitin_to_py(val: Value, interp=None, node=None) -> Any:
    """Convert an Olitin Value into a native Python value (including Olitin callbacks!)."""
    val = first_value(val)
    if val.kind in ("null", "void"):
        return None
    if val.kind in ("int", "float", "string", "bool"):
        return val.data
    if val.kind == "color":
        return val.data.to_hex()
    if val.kind == "pyobject":
        return val.data.obj
    if val.kind == "file":
        return val.data.fp
    if val.kind == "table":
        tbl: Table = val.data
        seq = tbl.items
        extra = tbl.fields
        if seq and not extra:
            return [olitin_to_py(item, interp, node) for item in seq]
        if not seq and not extra:
            return []
        result = {}
        for k, v in tbl.entries:
            result[olitin_to_py(k, interp, node)] = olitin_to_py(v, interp, node)
        return result
    if val.kind in ("function", "method", "builtin") and interp is not None:
        def _callback(*py_args, **py_kwargs):
            ol_args = [py_to_olitin(a) for a in py_args]
            ol_kwargs = {k: py_to_olitin(v) for k, v in py_kwargs.items()}
            res = interp.call_value(val, ol_args, node, kwargs=ol_kwargs)
            return olitin_to_py(res, interp, node)

        return _callback
    return val.data


def import_python_module(module_name: str, line: int, col: int, filename: str) -> Any:
    try:
        return importlib.import_module(module_name)
    except Exception as err:
        raise OlitinError(f"pyimport '{module_name}' failed: {err}", line, col, filename)
