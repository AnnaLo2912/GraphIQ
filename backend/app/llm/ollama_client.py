"""Client for the local Ollama LLM server.

Wraps Ollama's HTTP API (``/api/generate``) behind a small, testable interface.
We use the local model (Gemma 3 4B) so all inference happens on this machine and
research-paper content is never sent to an external cloud LLM.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from ..config.settings import settings
from .base import LLMError

logger = logging.getLogger("graphiq.llm")


class OllamaError(LLMError):
    """Raised when the Ollama server is unreachable or returns an error."""


class OllamaClient:
    """Thin wrapper around the Ollama generate endpoint."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 300.0,
    ) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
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
        """Generate text for ``prompt`` and return the raw response string.

        ``format="json"`` asks Ollama to constrain output to valid JSON.
        ``system`` is passed as the Ollama system prompt when given.
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": format,
            "options": {"temperature": temperature, "num_predict": num_predict},
        }
        if system:
            payload["system"] = system

        url = f"{self.base_url}/api/generate"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Ollama unreachable at {self.base_url} ({exc}). "
                "Is Ollama installed and running ('ollama serve')?"
            ) from exc

        if resp.status_code != 200:
            raise OllamaError(
                f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        return data.get("response", "").strip()

    async def health(self) -> bool:
        """Return True if Ollama is reachable and the configured model exists."""
        url = f"{self.base_url}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url)
            if resp.status_code != 200:
                return False
            names = {m.get("name") for m in resp.json().get("models", [])}
            # accept "gemma3:4b" or namespace-prefixed variants
            return any(self.model == n or self.model in n for n in names)
        except httpx.HTTPError:
            return False
