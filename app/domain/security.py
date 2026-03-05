from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TypedDict


class ThreatLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SecurityEvent(Enum):
    BACKGROUND_PROCESS = "background_process_detected"
    FILE_MODIFICATION = "file_modification"
    UNUSUAL_NETWORK = "unusual_network_activity"
    RESOURCE_ABUSE = "resource_abuse"
    ENCODING_ATTACK = "encoding_attack"
    PERSISTENCE_ATTEMPT = "persistence_attempt"


@dataclass
class SecurityAlert:
    event_type: SecurityEvent
    threat_level: ThreatLevel
    timestamp: datetime
    details: str
    customer_id: str
    session_id: str
    mitigation_applied: str = field(default="")


class SecurityAlertSummary(TypedDict):
    type_: str
    level: str
    details: str
