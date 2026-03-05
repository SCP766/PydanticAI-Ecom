from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.core.exceptions.handler import register_exception_handlers
from app.infrastructure.database import EcommerceDatabase
from app.infrastructure.security_monitor import ProductionSecurityMonitor
from app.repositories.chat_session_repo import ChatSessionRepository
from app.services.agent_service import SecureAgentRunner
from app.services.security_service import RateLimiter
from app.v1.routes.chat import router as chat_router


db = EcommerceDatabase()
security_monitor = ProductionSecurityMonitor()
session_repo = ChatSessionRepository()
_rate_limiter = RateLimiter()
runner = SecureAgentRunner(
    monitor=security_monitor,
    rate_limiter=_rate_limiter,
    session_repo=session_repo,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield


app = FastAPI(
    title="Bifrost Support API",
    version="1.0.0",
    lifespan=lifespan,
)

register_exception_handlers(app)
app.include_router(chat_router)
