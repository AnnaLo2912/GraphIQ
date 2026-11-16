"""Client for the hosted Groq API (OpenAI-compatible chat completions).

Used for answer generation (and optionally extraction) when ``GROQ_API_KEY``
is set in ``backend/.env``. The interface mirrors ``OllamaClient`` so the
rest of the app can treat either provider interchangeably via
``app.llm.get_llm()``.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from ..config.settings import settings
from .base import LLMError

logger = logging.getLogger("graphiq.llm")


class GroqError(LLMError):
    """Raised when the Groq API is unreachable or returns an error."""


class GroqClient:
    """Thin wrapper around Groq's ``/chat/completions`` endpoint."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.api_key = settings.groq_api_key if api_key is None else api_key
        self.model = model or settings.groq_model
        self.base_url = (base_url or settings.groq_base_url).rstrip("/")
        self.timeout = timeout

    async def generate(
        self,
        prompt: str,
        *,
        format: str | None = None,  # e.g. "json"
        temperature: float = 0.0,
        num_predict: int = 512,
        system: str | None = None,
    ) -> str:
        """Generate text for ``prompt`` and return the raw response string."""
        if not self.api_key:
            raise GroqError(
                "GROQ_API_KEY is not set. Add it to backend/.env "
                "(get a key at https://console.groq.com/keys) or unset it to "
                "fall back to Ollama."
            )

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            # gpt-oss models spend completion tokens on reasoning first, so
            # give the visible answer room to land.
            "max_completion_tokens": max(num_predict, 2048),
        }
        if temperature:
            payload["temperature"] = temperature
        if format == "json":
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload, headers=headers)
                # Some model ids reject optional params (response_format,
                # temperature). Retry once with the minimal payload.
                if resp.status_code == 400:
                    minimal = {
                        k: payload[k]
                        for k in ("model", "messages", "max_completion_tokens")
                        if k in payload
                    }
                    resp = await client.post(url, json=minimal, headers=headers)
        except httpx.HTTPError as exc:
            raise GroqError(
                f"Groq unreachable at {self.base_url} ({exc}). "
                "Check network access to api.groq.com."
            ) from exc

        if resp.status_code == 401:
            raise GroqError(
                "Groq rejected GROQ_API_KEY (HTTP 401). Check the key in "
                "backend/.env."
            )
        if resp.status_code == 404:
            raise GroqError(
                f"Groq model '{self.model}' not found (HTTP 404). Set "
                "GROQ_MODEL in backend/.env to an active model id."
            )
        if resp.status_code == 429:
            raise GroqError(
                "Groq rate limit hit (HTTP 429). Wait a moment and retry."
            )
        if resp.status_code != 200:
            raise GroqError(
                f"Groq returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        choices = data.get("choices") or []
        content = ""
        if choices:
            content = (choices[0].get("message") or {}).get("content") or ""
        if not content.strip():
            raise GroqError(
                "Groq returned an empty completion (reasoning may have "
                "consumed the token budget)."
            )
        return content.strip()

    async def health(self) -> bool:
        """Return True if the key is valid and the configured model exists."""
        if not self.api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
            if resp.status_code != 200:
                return False
            ids = {m.get("id") for m in resp.json().get("data", [])}
            return self.model in ids
        except (httpx.HTTPError, ValueError):
            return False
