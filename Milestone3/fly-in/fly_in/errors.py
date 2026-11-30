"""Custom exceptions for the Fly-in project."""


class FlyInError(Exception):
    """Base class for every project-specific error."""


class ParseError(FlyInError):
    """Raised when the map file is invalid."""

    def __init__(self, message: str, line_no: int | None = None) -> None:
        """Store the message and the offending line number.

        Args:
            message: Human readable cause of the error.
            line_no: 1-based line number in the map file, if known.
        """
        self.message = message
        self.line_no = line_no
        if line_no is not None:
            super().__init__(f"line {line_no}: {message}")
        else:
            super().__init__(message)


class PathNotFoundError(FlyInError):
    """Raised when no valid path links the start zone to the end zone."""


class SimulationError(FlyInError):
    """Raised when a movement or capacity rule is violated."""
