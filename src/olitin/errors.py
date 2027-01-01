"""Errors reported while reading or running Olitin source (with Stack Trace & RichText support)."""


class OlitinError(Exception):
    """A syntax or runtime problem, with a source location and optional call stack."""

    def __init__(
        self,
        message: str,
        line: int,
        column: int,
        filename: str | None = None,
        thrown_value=None,
        traceback_frames: list[tuple[str, str | None, int, int]] | None = None,
        is_rich: bool = False,
    ):
        self.message = message
        self.line = line
        self.column = column
        self.filename = filename
        self.thrown_value = thrown_value
        self.traceback_frames: list[tuple[str, str | None, int, int]] = (
            list(traceback_frames) if traceback_frames else []
        )
        self.is_rich = bool(is_rich)
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        if self.filename:
            where = f"{self.filename}:{self.line}:{self.column}"
        else:
            where = f"{self.line}:{self.column}"
        header = f"{where}: {self.message}"
        if not self.traceback_frames:
            return header
        lines = [header, "Stack trace (most recent call last):"]
        for fn_name, fname, ln, col in self.traceback_frames:
            loc = f"{fname}:{ln}:{col}" if fname else f"{ln}:{col}"
            lines.append(f"  at {fn_name} ({loc})")
        return "\n".join(lines)

    def __str__(self) -> str:
        return self._format_message()
