class SyncConflictError(ValueError):
    """The client ID, record version, or sync cursor conflicts with server state."""
