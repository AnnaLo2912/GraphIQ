"""LLM provider access.

``get_llm()`` returns the configured provider: Groq when ``GROQ_API_KEY`` is
set (hosted, much better answers), otherwise the local Ollama client. Both
expose the same ``generate()`` / ``health()`` interface, so callers never
care which one they got.
"""

from __future__ import annotations

from ..config.settings import settings
from .base import LLMError
from .groq_client import GroqClient, GroqError
from .ollama_client import OllamaClient, OllamaError

__all__ = [
    "GroqClient",
    "GroqError",
    "LLMError",
    "OllamaClient",
    "OllamaError",
    "get_llm",
    "llm_provider_name",
]


def get_llm() -> GroqClient | OllamaClient:
    """Return the active LLM client (Groq if keyed, else Ollama)."""
    if settings.groq_api_key:
        return GroqClient()
    return OllamaClient()


def llm_provider_name() -> str:
    """Human-readable provider label for health/status payloads."""
    return "groq" if settings.groq_api_key else "ollama"
