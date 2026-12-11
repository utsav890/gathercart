from abc import ABC, abstractmethod
from typing import Dict, List, Optional


class BaseAIProvider(ABC):
    """Modular AI provider interface so models/providers can be swapped cleanly."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human/system identifier for this provider."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if API credentials are present."""

    @abstractmethod
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> Optional[str]:
        """Execute a chat completion and return assistant text, or None if unavailable."""
