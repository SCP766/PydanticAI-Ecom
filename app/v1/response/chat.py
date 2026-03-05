from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class SecurityAlertOut(BaseModel):
    type_: str
    level: str
    details: str


class ChatResponse(BaseModel):
    session_id: str
    response: str
    action_taken: Optional[str] = None
    escalate: bool
    sentiment: str
    category: str
    priority: int = Field(ge=1, le=5)
    security_flags: list[str] = Field(default_factory=list)
    security_alerts: list[SecurityAlertOut] = Field(
        default_factory=list[SecurityAlertOut]
    )
