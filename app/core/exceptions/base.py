from __future__ import annotations


class BaseCustomException(Exception):
    """All domain exceptions inherit from this."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class RateLimitedError(BaseCustomException):
    pass


class InputValidationError(BaseCustomException):
    pass


class UnauthorizedError(BaseCustomException):
    pass


class ForbiddenOperationError(BaseCustomException):
    pass


class SessionBlockedError(BaseCustomException):
    pass


class CriticalSecurityError(BaseCustomException):
    pass


class AgentExecutionError(BaseCustomException):
    pass


class SessionNotFoundError(BaseCustomException):
    pass
