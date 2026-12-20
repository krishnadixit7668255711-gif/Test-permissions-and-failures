"""Exception hierarchy. Every failure the agent can see is one of these."""


class TriageError(Exception):
    """Base class."""


class PermissionDenied(TriageError):
    """Actor is not allowed to perform the requested action."""


class ValidationError(TriageError):
    """Tool name or arguments are malformed / out of range."""


class NotFound(ValidationError):
    """Referenced ticket does not exist."""


class ToolFailure(TriageError):
    """A tool (or a dependency of a tool) failed at run time."""


class ToolTimeout(ToolFailure):
    pass


class CircuitOpen(ToolFailure):
    """Too many consecutive failures: the tool is not even attempted."""
