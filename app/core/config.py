import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str = field(
        default_factory=lambda: os.environ.get(
            "OLLAMA_BASE_URL", "http://localhost:11434/v1"
        )
    )
    ollama_model: str = field(
        default_factory=lambda: os.environ.get("OLLAMA_MODEL", "qwen3:8b")
    )
    rate_limit_per_hour: int = 50
    max_input_length: int = 2000
    special_char_ratio_threshold: float = 0.4

    def __post_init__(self) -> None:
        if not self.ollama_base_url:
            raise ValueError("OLLAMA_BASE_URL must be set and non-empty.")
        if not self.ollama_model:
            raise ValueError("OLLAMA_MODEL must be set and non-empty.")


settings = Settings()
