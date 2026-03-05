from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    customer_id: str = Field(..., description="Authenticated customer ID")
    message: str = Field(..., description="Customer's current message", min_length=1)
    session_id: str = Field(
        ...,
        description=(
            "Unique session identifier. Reuse the same ID across turns to "
            "continue the conversation. History is stored server-side."
        ),
    )
    permission_level: Literal["customer", "admin", "readonly"] = Field(
        default="customer",
        description="Caller's permission level",
    )
