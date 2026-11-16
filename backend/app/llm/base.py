"""Shared error type for every LLM provider (Ollama, Groq, ...).

Callers that should work with whatever backend is configured (generation,
extraction, scripts) catch ``LLMError`` instead of a provider-specific class.
"""

from __future__ import annotations


class LLMError(RuntimeError):
    """Raised when an LLM provider is unreachable or returns an error."""
