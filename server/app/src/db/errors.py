class SyncConflictError(ValueError):
    """The client ID, record version, or sync cursor conflicts with server state."""


class DependencyError(ValueError):
    """A task change would break the dependency graph."""
