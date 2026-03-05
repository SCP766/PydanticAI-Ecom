from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from app.core.exceptions.base import InputValidationError
from app.infrastructure.database import EcommerceDatabase
from app.infrastructure.security_monitor import ProductionSecurityMonitor
from app.repositories.chat_session_repo import ChatSessionRepository
from app.services.agent_service import SecureSupportDependencies, SecureAgentRunner
from app.services.security_service import SecurityValidator
from app.v1.response.chat import ChatResponse, SecurityAlertOut
from app.v1.schema.chat import ChatRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/chat", tags=["chat"])


def get_runner() -> SecureAgentRunner:
    from main import runner

    return runner


def get_db():  # noqa: ANN202
    from main import db

    return db


def get_monitor():  # noqa: ANN202
    from main import security_monitor

    return security_monitor


def get_session_repo() -> ChatSessionRepository:
    from main import session_repo

    return session_repo


@router.post("", response_model=ChatResponse, summary="Send a chat message")
async def chat(
    body: ChatRequest,
    agent_runner: SecureAgentRunner = Depends(get_runner),
    db: EcommerceDatabase = Depends(get_db),
    monitor: ProductionSecurityMonitor = Depends(get_monitor),
    session_repo: ChatSessionRepository = Depends(get_session_repo),
) -> ChatResponse:
    """
    POST /v1/chat

    Send a message within a session. Pass the same ``session_id`` on every turn
    to continue the conversation — history is managed server-side.

    Errors:
    - 422: input validation failure
    - 429: rate limit exceeded
    - 403: forbidden operation or blocked session
    - 503: critical security alert
    - 500: agent execution failure
    """
    try:
        clean_message = SecurityValidator.sanitize_input(body.message)
    except InputValidationError:
        raise

    is_suspicious, reason = SecurityValidator.detect_injection_attempt(body.message)
    if is_suspicious:
        logger.warning(
            "Injection attempt detected for customer %s session %s: %s",
            body.customer_id,
            body.session_id,
            reason,
        )

    deps = SecureSupportDependencies(
        customer_id=body.customer_id,
        db=db,
        security_monitor=monitor,
        is_authenticated=True,
        permission_level=body.permission_level,
        session_id=body.session_id,
    )

    agent_response, alert_summaries = await agent_runner.run(
        query=clean_message,
        deps=deps,
    )

    return ChatResponse(
        session_id=body.session_id,
        response=agent_response.response,
        action_taken=agent_response.action_taken,
        escalate=agent_response.escalate,
        sentiment=agent_response.sentiment,
        category=agent_response.category,
        priority=agent_response.priority,
        security_flags=agent_response.security_flags,
        security_alerts=[
            SecurityAlertOut(
                type_=a["type_"],
                level=a["level"],
                details=a["details"],
            )
            for a in alert_summaries
        ],
    )
