"""Domain-specific exceptions for OOAD business rules."""


class DomainError(Exception):
    """Base exception for all domain errors."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class InvalidTransitionError(DomainError):
    """Raised when a state machine transition is illegal."""

    def __init__(self, entity: str, current_state: str, target_state: str):
        super().__init__(
            f"Invalid {entity} state transition: {current_state} -> {target_state}",
            status_code=409,
        )
        self.entity = entity
        self.current_state = current_state
        self.target_state = target_state


class ValidationConflictError(DomainError):
    """Raised when an itinerary or booking change violates consistency rules."""

    def __init__(self, message: str, conflicts: list[str] | None = None):
        super().__init__(message, status_code=409)
        self.conflicts = conflicts or []


class NotFoundError(DomainError):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, identifier: object):
        super().__init__(f"{resource} '{identifier}' not found", status_code=404)


class AuthorizationError(DomainError):
    """Raised when a user lacks permission for an action."""

    def __init__(self, message: str = "Not authorized to perform this action"):
        super().__init__(message, status_code=403)


class ProviderError(DomainError):
    """Raised when an external booking provider call fails."""

    def __init__(self, message: str):
        super().__init__(message, status_code=502)
