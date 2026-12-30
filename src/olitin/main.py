"""Command line runner for Olitin: run files, interactive REPL, and bundled `olitin pip`."""

import argparse
import ctypes
import os
from pathlib import Path
import subprocess
import sys

from olitin import __version__
from olitin.errors import OlitinError
from olitin.interpreter import execute
from olitin.repl import run_repl


def _enable_windows_ansi() -> None:
    if os.name == "nt":
        os.system("")


def set_console_title(title: str) -> None:
    """Set the terminal window title cleanly (like Python's console title)."""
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
    """Apply Olitin's custom icon (assets/olitin.ico) to the Windows console window."""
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
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        LR_DEFAULTSIZE = 0x0040
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        user32 = ctypes.windll.user32
        hicon_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        hicon_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 32, 32, LR_LOADFROMFILE | LR_DEFAULTSIZE)
        if hicon_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
        if hicon_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    _enable_windows_ansi()
    set_console_title(f"Olitin {__version__}")
    set_console_icon()

    args = list(sys.argv[1:] if argv is None else argv)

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

    if args[0] not in ("run", "-h", "--help") and not args[0].startswith("-"):
        args = ["run", *args]

    parser = argparse.ArgumentParser(
        prog="olitin",
        description="Olitin programming language runner (.oli / .olitin), REPL, and pip bridge.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run an Olitin source file")
    run.add_argument("file", help="source file ending in .oli or .olitin")
    run.add_argument(
        "--show",
        action="store_true",
        help="after a successful run, print each top-level variable",
    )
    namespace = parser.parse_args(args)
    return run_file(namespace.file, namespace.show)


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
        print(error, file=sys.stderr)
        return 1
    if show:
        for line in result.lines():
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
