import logging
from typing import Dict, List, Optional

import httpx

from app.core.config import get_settings
from app.services.ai.base_provider import BaseAIProvider

logger = logging.getLogger(__name__)


class NemotronProvider(BaseAIProvider):
    """OpenAI-compatible client for NVIDIA Nemotron."""

    def __init__(self):
        self._settings = get_settings()

    @property
    def provider_name(self) -> str:
        return f"nvidia_nemotron ({self._settings.nvidia_model})"

    @property
    def is_configured(self) -> bool:
        return bool(self._settings.nvidia_api_key and self._settings.nvidia_api_key.strip())

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 600,
    ) -> Optional[str]:
        if not self.is_configured:
            return None

        base = self._settings.nvidia_base_url.rstrip("/")
        endpoint = f"{base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._settings.nvidia_api_key.strip()}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._settings.nvidia_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        attempts = max(1, int(self._settings.nvidia_max_retries) + 1)
        for attempt in range(attempts):
            try:
                with httpx.Client(timeout=self._settings.nvidia_timeout) as client:
                    resp = client.post(endpoint, json=payload, headers=headers)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices") or []
                        if choices:
                            content = (choices[0].get("message") or {}).get("content")
                            if isinstance(content, str) and content.strip():
                                return content.strip()
                        return None
                    if resp.status_code in {401, 403, 404}:
                        logger.warning("Nemotron API returned %s; falling back.", resp.status_code)
                        return None
            except Exception as exc:
                logger.warning("Nemotron attempt %d failed: %s", attempt + 1, exc)

        return None
