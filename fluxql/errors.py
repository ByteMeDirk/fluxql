"""Custom exception classes for FluxQL."""


class FluxQLSyntaxError(Exception):
    """Raised when the lexer or parser encounters invalid FluxQL syntax.

    Attributes:
        message: Human-readable error description.
        line: Line number where the error occurred.
        column: Column number where the error occurred.
    """

    def __init__(self, message: str, line: int | None = None, column: int | None = None):
        self.line = line
        self.column = column
        loc = ""
        if line is not None:
            loc = f" at line {line}"
            if column is not None:
                loc += f", column {column}"
        super().__init__(f"{message}{loc}")


class FluxQLRuntimeError(Exception):
    """Raised when a runtime error occurs during FluxQL interpretation.

    Attributes:
        message: Human-readable error description.
    """

    def __init__(self, message: str):
        super().__init__(message)


class FluxQLConnectorError(Exception):
    """Raised when a connector encounters an error reading or writing data.

    Attributes:
        message: Human-readable error description.
    """

    def __init__(self, message: str):
        super().__init__(message)
