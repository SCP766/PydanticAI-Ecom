from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions.base import (
    AgentExecutionError,
    BaseCustomException,
    CriticalSecurityError,
    ForbiddenOperationError,
    InputValidationError,
    RateLimitedError,
    SessionBlockedError,
    SessionNotFoundError,
    UnauthorizedError,
)

_STATUS_MAP: dict[type[BaseCustomException], int] = {
    RateLimitedError: 429,
    InputValidationError: 422,
    UnauthorizedError: 401,
    ForbiddenOperationError: 403,
    SessionBlockedError: 403,
    SessionNotFoundError: 404,
    CriticalSecurityError: 503,
    AgentExecutionError: 500,
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BaseCustomException)
    async def handle_domain_exception(  # type: ignore[arg-type]
        _request: Request, exc: BaseCustomException
    ) -> JSONResponse:
        status_code = _STATUS_MAP.get(type(exc), 500)
        return JSONResponse(
            status_code=status_code,
            content={"detail": exc.message},
        )
