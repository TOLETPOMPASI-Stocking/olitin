"""Errors reported while reading or running Olitin source."""


class OlitinError(Exception):
    """A syntax or runtime problem, with a source location."""

    def __init__(
        self,
        message: str,
        line: int,
        column: int,
        filename: str | None = None,
        thrown_value=None,
    ):
        self.message = message
        self.line = line
        self.column = column
        self.filename = filename
        self.thrown_value = thrown_value
        super().__init__(str(self))

    def __str__(self) -> str:
        if self.filename:
            where = f"{self.filename}:{self.line}:{self.column}"
        else:
            where = f"{self.line}:{self.column}"
        return f"{where}: {self.message}"
