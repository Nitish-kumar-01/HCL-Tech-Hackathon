"""core/errors.py - typed domain exceptions so callers fail closed consistently."""


class AegisIQError(Exception):
    """Base exception for AegisIQ domain errors."""

    def __init__(self, message: str, reason_code: str = "INTERNAL_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.reason_code = reason_code


class AccessDeniedError(AegisIQError):
    """Raised when a user lacks permission for a requested resource."""

    def __init__(self, message: str = "Access denied.", reason_code: str = "OUT_OF_SCOPE") -> None:
        super().__init__(message, reason_code=reason_code)


class AccountDisabledError(AegisIQError):
    """Raised when an inactive or disabled user attempts access."""

    def __init__(self, message: str = "Account is disabled.") -> None:
        super().__init__(message, reason_code="ACCOUNT_DISABLED")


class NotFoundError(AegisIQError):
    """Raised when a requested entity does not exist."""

    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(message, reason_code="NOT_FOUND")


class IngestionError(AegisIQError):
    """Raised when document loading or parsing fails."""

    def __init__(self, message: str = "Ingestion failed.") -> None:
        super().__init__(message, reason_code="INGESTION_ERROR")
