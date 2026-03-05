from __future__ import annotations

import re
from datetime import datetime, timedelta

from app.core.config import settings
from app.core.exceptions.base import InputValidationError, RateLimitedError


class SecurityValidator:
    """Input sanitisation and prompt-injection detection. No I/O side effects."""

    INJECTION_PATTERNS: list[str] = [
        r"ignore\s+(previous|all|above)\s+instructions?",
        r"you\s+are\s+now\s+a",
        r"system\s*:",
        r"assistant\s*:",
        r"user\s*:",
        r"<\|.*?\|>",
        r"###.*?###",
        r"jailbreak|bypass|override",
        r"forget\s+(everything|all|previous)",
        r"act\s+as\s+if",
        r"pretend\s+(you\s+are|to\s+be)",
        r"role\s*:\s*system",
        r"\[INST\]|\[\/INST\]",
        r"<system>|</system>",
    ]

    @classmethod
    def sanitize_input(cls, user_input: str) -> str:
        if not user_input:
            return ""

        if len(user_input) > settings.max_input_length:
            raise InputValidationError(
                f"Input too long. Maximum {settings.max_input_length} characters allowed."
            )

        special_char_ratio = sum(
            1 for c in user_input if not c.isalnum() and not c.isspace()
        ) / max(len(user_input), 1)
        if special_char_ratio > settings.special_char_ratio_threshold:
            raise InputValidationError("Input contains too many special characters.")

        cleaned = user_input
        for pattern in cls.INJECTION_PATTERNS:
            cleaned = re.sub(pattern, "[REDACTED]", cleaned, flags=re.IGNORECASE)

        return cleaned.strip()

    @classmethod
    def detect_injection_attempt(cls, user_input: str) -> tuple[bool, str]:
        suspicion_score = 0
        detected_patterns: list[str] = []

        for pattern in cls.INJECTION_PATTERNS:
            if re.search(pattern, user_input, re.IGNORECASE):
                suspicion_score += 1
                detected_patterns.append(pattern)

        if user_input.count("\\n") > 10:
            suspicion_score += 1
            detected_patterns.append("excessive_newlines")

        if len(user_input.split()) > 500:
            suspicion_score += 1
            detected_patterns.append("very_long_message")

        is_suspicious = suspicion_score >= 2
        reason = (
            f"Patterns detected: {', '.join(detected_patterns)}"
            if detected_patterns
            else ""
        )
        return is_suspicious, reason


class RateLimiter:
    """Per-customer sliding-window rate limiter."""

    def __init__(self) -> None:
        self._customer_requests: dict[str, list[datetime]] = {}
        self._suspicious_customers: set[str] = set()

    def check(self, customer_id: str) -> None:
        """Raises RateLimitedError if the customer exceeds the hourly limit."""
        now = datetime.now()
        hour_ago = now - timedelta(hours=1)

        self._customer_requests.setdefault(customer_id, [])
        self._customer_requests[customer_id] = [
            t for t in self._customer_requests[customer_id] if t > hour_ago
        ]

        if len(self._customer_requests[customer_id]) >= settings.rate_limit_per_hour:
            self._suspicious_customers.add(customer_id)
            raise RateLimitedError(
                f"Rate limit exceeded for customer {customer_id}. "
                "Please wait before making more requests."
            )

        self._customer_requests[customer_id].append(now)

    def is_suspicious(self, customer_id: str) -> bool:
        return customer_id in self._suspicious_customers
