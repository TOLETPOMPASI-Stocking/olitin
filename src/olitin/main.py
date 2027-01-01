"""Command line runner for Olitin: run files, syntax check, interactive REPL, and bundled `olitin pip`."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys

from olitin import __version__
from olitin.checker import check_source
from olitin.errors import OlitinError
from olitin.interpreter import execute
from olitin.repl import run_repl


def _enable_windows_ansi() -> None:
    if os.name == "nt":
        os.system("")


def set_console_title(title: str) -> None:
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            pass
    try:
        if sys.stdout.isatty():
            sys.stdout.write(f"\033]0;{title}\007")
            sys.stdout.flush()
    except Exception:
        pass


def set_console_icon() -> None:
    if os.name != "nt":
        return
    try:
        root_dir = Path(__file__).resolve().parents[2]
        ico_path = root_dir / "assets" / "olitin.ico"
        if not ico_path.is_file():
            return
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if not hwnd:
            return
        user32 = ctypes.windll.user32
        hicon_small = user32.LoadImageW(None, str(ico_path), 1, 16, 16, 0x0010)
        hicon_big = user32.LoadImageW(None, str(ico_path), 1, 32, 32, 0x0010 | 0x0040)
        if hicon_small:
            user32.SendMessageW(hwnd, 0x0080, 0, hicon_small)
        if hicon_big:
            user32.SendMessageW(hwnd, 0x0080, 1, hicon_big)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if args and args[0] == "check":
        return _run_check_cli(args[1:])

    _enable_windows_ansi()
    set_console_title(f"Olitin {__version__}")
    set_console_icon()

    if not args:
        return run_repl()

    if args[0] in ("-v", "--version", "version"):
        print(f"Olitin {__version__}")
        return 0

    if args[0] == "repl":
        return run_repl()

    if args[0] == "pip":
        completed = subprocess.run([sys.executable, "-m", "pip", *args[1:]], check=False)
        return completed.returncode

    if args[0] not in ("run", "check", "-h", "--help") and not args[0].startswith("-"):
        args = ["run", *args]

    parser = argparse.ArgumentParser(
        prog="olitin",
        description="Olitin programming language runner (.oli / .olitin), syntax checker, REPL, and pip bridge.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run an Olitin source file")
    run.add_argument("file", help="source file ending in .oli or .olitin")
    run.add_argument("--show", action="store_true", help="after a successful run, print each top-level variable")

    chk = commands.add_parser("check", help="check an Olitin file or stdin for syntax errors")
    chk.add_argument("file", nargs="?", help="source file to check")
    chk.add_argument("--stdin", action="store_true", help="read source code from stdin")
    chk.add_argument("--json", action="store_true", help="output diagnostics as JSON")
    chk.add_argument("--filename", default=None, help="virtual filename when reading from stdin")

    namespace = parser.parse_args(args)
    if namespace.command == "check":
        return _exec_check(namespace.file, namespace.stdin, namespace.json, namespace.filename)
    return run_file(namespace.file, namespace.show)


def _run_check_cli(check_args: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="olitin check")
    ap.add_argument("file", nargs="?", help="source file to check")
    ap.add_argument("--stdin", action="store_true", help="read source code from stdin")
    ap.add_argument("--json", action="store_true", help="output diagnostics as JSON")
    ap.add_argument("--filename", default=None, help="virtual filename when reading from stdin")
    ns = ap.parse_args(check_args)
    return _exec_check(ns.file, ns.stdin, ns.json, ns.filename)


def _exec_check(file_path: str | None, use_stdin: bool, as_json: bool, virtual_name: str | None) -> int:
    if use_stdin or file_path is None:
        source = sys.stdin.read()
        fname = virtual_name or "<stdin>"
    else:
        p = Path(file_path)
        try:
            source = p.read_text(encoding="utf-8")
        except OSError as err:
            if as_json:
                print(json.dumps({"ok": False, "diagnostics": [{"line": 1, "column": 1, "endColumn": 2, "message": str(err), "severity": "error"}]}))
            else:
                print(f"cannot read {p}: {err.strerror}", file=sys.stderr)
            return 1
        fname = str(p)

    diags = check_source(source, fname)
    if as_json:
        print(json.dumps({"ok": len(diags) == 0, "diagnostics": diags}, ensure_ascii=False))
        return 0
    if not diags:
        print(f"OK: {fname}")
        return 0
    for d in diags:
        print(f"{fname}:{d['line']}:{d['column']}: {d['message']}", file=sys.stderr)
    return 1


def run_file(path: str, show: bool) -> int:
    source_path = Path(path)
    try:
        source = source_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"cannot read {source_path}: {error.strerror}", file=sys.stderr)
        return 1
    try:
        result = execute(source, str(source_path))
    except KeyboardInterrupt:
        print("\n[Olitin] Execution stopped.", file=sys.stderr)
        return 130
    except OlitinError as error:
        if getattr(error, "is_rich", False):
            print(str(error), file=sys.stderr)
        else:
            print(f"\033[31m{error}\033[0m" if hasattr(sys.stderr, "isatty") and sys.stderr.isatty() else str(error), file=sys.stderr)
        return 1
    if show:
        for line in result.lines():
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
