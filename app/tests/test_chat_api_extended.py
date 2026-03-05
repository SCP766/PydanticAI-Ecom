"""
Extended integration tests for POST /v1/chat.

Covers scenarios not present in test_chat_api.py:

  Continued-chat scenarios (multi-turn, server-side history)
  ──────────────────────────────────────────────────────────
  1. Three-turn conversation — product search → stock question → purchase intent
  2. Admin permission level can perform elevated actions across turns
  3. Escalation in turn 1 does not block turn 2 in the same session

  Response contract assertions
  ────────────────────────────
  4. Response fields are all present and correctly typed on every turn
  5. security_alerts list is surfaced correctly when monitor fires

  Request validation
  ──────────────────
  6. Missing required field (customer_id) → 422
  7. Empty message string → 422
  8. Invalid permission_level value → 422
  9. Special-character ratio too high → 422

  Session boundary
  ─────────────────
  10. Reusing a session_id under a different customer_id still routes to that
      session (server does not enforce ownership — that is the runner's job)

  Error mapping
  ─────────────
  11. SessionBlockedError → 403
  12. CriticalSecurityError → 503
  13. AgentExecutionError → 500
  14. UnauthorizedError → 401
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.exceptions.base import (
    AgentExecutionError,
    CriticalSecurityError,
    SessionBlockedError,
    UnauthorizedError,
)
from app.domain.security import SecurityAlertSummary, SecurityEvent, ThreatLevel
from main import app
from app.repositories.chat_session_repo import ChatSessionRepository
from app.services.agent_service import SecureSupportResponse
from app.v1.routes.chat import get_runner, get_session_repo


# ---------------------------------------------------------------------------
# Shared helpers  (mirrors test_chat_api.py — kept local to avoid coupling)
# ---------------------------------------------------------------------------


def _resp(**overrides: Any) -> SecureSupportResponse:
    defaults: dict[str, Any] = {
        "response": "Here is the information you requested.",
        "action_taken": None,
        "escalate": False,
        "sentiment": "neutral",
        "category": "general",
        "priority": 2,
        "security_flags": [],
    }
    defaults.update(overrides)
    return SecureSupportResponse(**defaults)


class _FakeRunner:
    """Concrete stub — returns responses in sequence, raises on demand."""

    def __init__(
        self,
        responses: list[SecureSupportResponse],
        exc: Exception | None = None,
    ) -> None:
        self._responses = responses
        self._exc = exc
        self._call_index = 0

    async def run(
        self,
        query: str,
        deps: Any,
    ) -> tuple[SecureSupportResponse, list[SecurityAlertSummary]]:
        if self._exc is not None:
            raise self._exc
        resp = self._responses[min(self._call_index, len(self._responses) - 1)]
        self._call_index += 1
        return resp, []


class _FakeRunnerWithAlerts(_FakeRunner):
    def __init__(
        self,
        response: SecureSupportResponse,
        alerts: list[SecurityAlertSummary],
    ) -> None:
        super().__init__([response])
        self._alerts = alerts

    async def run(
        self,
        query: str,
        deps: Any,
    ) -> tuple[SecureSupportResponse, list[SecurityAlertSummary]]:
        resp, _ = await super().run(query, deps)
        return resp, self._alerts


def _make_runner(responses: list[SecureSupportResponse]) -> _FakeRunner:
    return _FakeRunner(responses)


def _make_runner_with_alerts(
    response: SecureSupportResponse,
    alerts: list[SecurityAlertSummary],
) -> _FakeRunnerWithAlerts:
    return _FakeRunnerWithAlerts(response, alerts)


def _make_raising_runner(exc: Exception) -> _FakeRunner:
    return _FakeRunner([], exc=exc)


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app.dependency_overrides.clear()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 1. Three-turn conversation — product search → stock → purchase intent
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_three_turn_product_conversation(client: AsyncClient) -> None:
    """
    Customer searches for headphones, asks about stock, then expresses purchase
    intent. All three turns share the same session_id; no history in any payload.
    """
    session_repo = ChatSessionRepository()

    turns = [
        _resp(
            response="We carry Wireless Headphones at $199.99 with noise cancellation.",
            category="product",
            sentiment="neutral",
        ),
        _resp(
            response="Yes, the Wireless Headphones are in stock — 25 units available.",
            category="product",
            sentiment="positive",
        ),
        _resp(
            response="Great choice! You can add them to your cart on the product page.",
            category="product",
            sentiment="positive",
            priority=1,
        ),
    ]

    _runner = _make_runner(turns)
    app.dependency_overrides[get_runner] = lambda: _runner
    app.dependency_overrides[get_session_repo] = lambda: session_repo

    messages = [
        "Do you have wireless headphones?",
        "Are they in stock?",
        "I want to buy a pair.",
    ]

    session_id = "three-turn-session"
    prev_response: str | None = None

    for i, message in enumerate(messages):
        r = await client.post(
            "/v1/chat",
            json={
                "customer_id": "cust_123",
                "session_id": session_id,
                "message": message,
            },
        )
        assert r.status_code == 200, f"Turn {i + 1} failed: {r.text}"
        data = r.json()
        assert data["session_id"] == session_id
        assert data["category"] == "product"
        assert data["response"] != prev_response  # each turn returns distinct text
        prev_response = data["response"]


# ---------------------------------------------------------------------------
# 2. Admin permission level across turns
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_permission_level_across_turns(client: AsyncClient) -> None:
    """
    An admin caller should receive permission_level="admin" on every turn.
    The route must forward it to deps without modification.
    Verified by capturing the deps passed to fake_run.
    """
    session_repo = ChatSessionRepository()
    captured_permission_levels: list[str] = []

    class _CapturingRunner(_FakeRunner):
        async def run(
            self,
            query: str,
            deps: Any,
        ) -> tuple[SecureSupportResponse, list[SecurityAlertSummary]]:
            captured_permission_levels.append(deps.permission_level)
            return _resp(category="order", response="Admin action acknowledged."), []

    runner = _CapturingRunner([])
    app.dependency_overrides[get_runner] = lambda: runner
    app.dependency_overrides[get_session_repo] = lambda: session_repo

    for turn in range(2):
        r = await client.post(
            "/v1/chat",
            json={
                "customer_id": "cust_123",
                "session_id": "admin-session",
                "message": f"Admin query {turn}",
                "permission_level": "admin",
            },
        )
        assert r.status_code == 200, r.text

    assert captured_permission_levels == ["admin", "admin"]


# ---------------------------------------------------------------------------
# 3. Escalation in turn 1 does not block turn 2
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_escalation_does_not_block_next_turn(client: AsyncClient) -> None:
    """
    An escalated response (escalate=True) is informational only.
    The next turn on the same session must still succeed with 200.
    """
    session_repo = ChatSessionRepository()

    _runner = _make_runner(
        [
            _resp(
                response="Your complaint has been noted and escalated.",
                category="complaint",
                escalate=True,
                sentiment="negative",
                priority=5,
            ),
            _resp(
                response="Is there anything else I can help you with?",
                category="general",
                escalate=False,
                sentiment="neutral",
                priority=1,
            ),
        ]
    )
    app.dependency_overrides[get_runner] = lambda: _runner
    app.dependency_overrides[get_session_repo] = lambda: session_repo

    r1 = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_456",
            "session_id": "escalation-session",
            "message": "This is absolutely unacceptable service!",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["escalate"] is True

    r2 = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_456",
            "session_id": "escalation-session",
            "message": "Actually, can you also check my order status?",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["escalate"] is False


# ---------------------------------------------------------------------------
# 4. Response contract — all fields present and correctly typed
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_response_contract_all_fields(client: AsyncClient) -> None:
    """
    Every field in ChatResponse must be present with the correct type.
    Ensures the route serialises the agent output faithfully.
    """
    app.dependency_overrides[get_runner] = lambda: _make_runner(
        [
            _resp(
                response="Your order is on its way.",
                action_taken="Checked order status",
                escalate=False,
                sentiment="positive",
                category="order",
                priority=3,
                security_flags=["test_flag"],
            )
        ]
    )
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "contract-session",
            "message": "Where is my order?",
        },
    )
    assert r.status_code == 200
    data = r.json()

    assert isinstance(data["session_id"], str)
    assert isinstance(data["response"], str)
    assert isinstance(data["action_taken"], str)
    assert isinstance(data["escalate"], bool)
    assert isinstance(data["sentiment"], str)
    assert isinstance(data["category"], str)
    assert isinstance(data["priority"], int)
    assert 1 <= data["priority"] <= 5
    assert isinstance(data["security_flags"], list)
    assert isinstance(data["security_alerts"], list)
    assert "test_flag" in data["security_flags"]


# ---------------------------------------------------------------------------
# 5. Security alerts are surfaced in the response
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_security_alerts_surfaced_in_response(client: AsyncClient) -> None:
    """
    When the runner returns SecurityAlertSummary entries, the route must
    serialise them into the security_alerts field of ChatResponse.
    """
    alerts: list[SecurityAlertSummary] = [
        SecurityAlertSummary(
            type_=SecurityEvent.RESOURCE_ABUSE.value,
            level=ThreatLevel.HIGH.value,
            details="CPU spike detected: 85.0% (baseline: 10.0%)",
        )
    ]
    runner = _make_runner_with_alerts(
        response=_resp(response="I can help with that.", category="general"),
        alerts=alerts,
    )
    app.dependency_overrides[get_runner] = lambda: runner
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "alerts-session",
            "message": "Show me my account details.",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["security_alerts"]) == 1
    alert = data["security_alerts"][0]
    assert alert["type_"] == SecurityEvent.RESOURCE_ABUSE.value
    assert alert["level"] == ThreatLevel.HIGH.value
    assert "CPU spike" in alert["details"]


# ---------------------------------------------------------------------------
# 6. Missing required field → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_missing_customer_id_returns_422(client: AsyncClient) -> None:
    r = await client.post(
        "/v1/chat",
        json={
            # customer_id intentionally omitted
            "session_id": "session-x",
            "message": "Hello",
        },
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# 7. Empty message string → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_empty_message_returns_422(client: AsyncClient) -> None:
    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "session-empty",
            "message": "",
        },
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# 8. Invalid permission_level value → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_permission_level_returns_422(client: AsyncClient) -> None:
    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "session-perm",
            "message": "Hello",
            "permission_level": "superuser",  # not in Literal
        },
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# 9. Special-character ratio too high → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_high_special_char_ratio_returns_422(client: AsyncClient) -> None:
    # >40 % non-alphanumeric, non-space characters
    malformed = "!@#$%^&*()!@#$%^&*()" * 20 + "hello"
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "session-chars",
            "message": malformed,
        },
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# 10. Same session_id, different customer_id — session is reused
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_session_reused_across_customer_ids(client: AsyncClient) -> None:
    """
    The route does not enforce session ownership — that is the runner's
    responsibility. Confirm a second caller using the same session_id gets a
    200 (ownership enforcement would be tested at the runner/service layer).
    """
    session_repo = ChatSessionRepository()
    _runner = _make_runner(
        [
            _resp(response="First caller response.", category="general"),
            _resp(response="Second caller response.", category="general"),
        ]
    )
    app.dependency_overrides[get_runner] = lambda: _runner
    app.dependency_overrides[get_session_repo] = lambda: session_repo

    r1 = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "shared-session",
            "message": "Hello",
        },
    )
    assert r1.status_code == 200

    r2 = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_456",  # different customer, same session
            "session_id": "shared-session",
            "message": "Also hello",
        },
    )
    assert r2.status_code == 200


# ---------------------------------------------------------------------------
# 11. SessionBlockedError → 403
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_session_blocked_returns_403(client: AsyncClient) -> None:
    app.dependency_overrides[get_runner] = lambda: _make_raising_runner(
        SessionBlockedError("Session blocked due to resource abuse.")
    )
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "blocked-session",
            "message": "Hello",
        },
    )
    assert r.status_code == 403
    assert "blocked" in r.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 12. CriticalSecurityError → 503
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_critical_security_error_returns_503(client: AsyncClient) -> None:
    app.dependency_overrides[get_runner] = lambda: _make_raising_runner(
        CriticalSecurityError("Critical security alert detected. Request blocked.")
    )
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "critical-session",
            "message": "Hello",
        },
    )
    assert r.status_code == 503
    assert "critical" in r.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 13. AgentExecutionError → 500
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_agent_execution_error_returns_500(client: AsyncClient) -> None:
    app.dependency_overrides[get_runner] = lambda: _make_raising_runner(
        AgentExecutionError("Agent failed: connection refused.")
    )
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_123",
            "session_id": "agent-error-session",
            "message": "Hello",
        },
    )
    assert r.status_code == 500
    assert "agent failed" in r.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 14. UnauthorizedError → 401
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_unauthorized_error_returns_401(client: AsyncClient) -> None:
    app.dependency_overrides[get_runner] = lambda: _make_raising_runner(
        UnauthorizedError("Customer is not authenticated.")
    )
    app.dependency_overrides[get_session_repo] = lambda: ChatSessionRepository()

    r = await client.post(
        "/v1/chat",
        json={
            "customer_id": "cust_999",
            "session_id": "unauth-session",
            "message": "Show me my orders.",
        },
    )
    assert r.status_code == 401
    assert "authenticated" in r.json()["detail"].lower()
