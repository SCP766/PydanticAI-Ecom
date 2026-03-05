from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pydantic_ai.messages import ModelMessage


@dataclass
class ChatSession:
    session_id: str
    customer_id: str
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    messages: list[ModelMessage] = field(default_factory=list[ModelMessage])

    def touch(self) -> None:
        self.updated_at = datetime.now()
