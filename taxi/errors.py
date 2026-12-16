"""Domain-specific exceptions.

The user interface catches these exceptions and displays a friendly message.
Keeping them separate from generic exceptions means unexpected programming
errors are not silently swallowed.
"""

from __future__ import annotations


class TaxiError(Exception):
    """Base class for every expected application error."""


class ValidationError(TaxiError):
    """The supplied input is not valid."""


class AuthenticationError(TaxiError):
    """A login attempt failed."""


class NotFoundError(TaxiError):
    """A requested record does not exist."""


class ConflictError(TaxiError):
    """A booking would create a schedule conflict."""


class PermissionDeniedError(TaxiError):
    """The current user is not allowed to perform the action."""


class OperationNotAllowedError(TaxiError):
    """The action is not valid for the current state of a record."""


class DataStorageError(TaxiError):
    """A data file could not be read or written safely."""
