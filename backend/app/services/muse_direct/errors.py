"""Error surface for direct Meta Muse transport."""


class MuseDirectError(RuntimeError):
    """A transport or protocol failure while talking to Meta Muse."""

class MuseAuthError(MuseDirectError):
    """The stored Muse cookie is missing, expired or rejected."""

class MuseCancelledError(MuseDirectError):
    """The active generation run was manually cancelled by the operator."""

class MuseMailDisabledError(MuseDirectError):
    """Meta has not enabled Muse Mail for this account."""

class MuseMailMissingError(MuseDirectError):
    """Muse Mail is enabled for the account but no mailbox was created yet."""


__all__ = [
    "MuseDirectError",
    "MuseAuthError",
    "MuseCancelledError",
    "MuseMailDisabledError",
    "MuseMailMissingError",
]
