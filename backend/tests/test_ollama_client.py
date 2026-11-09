"""Tests for the Phase 4 local Ollama client.

Uses ``httpx.MockTransport`` + monkeypatch to simulate the Ollama HTTP API
without any network access.
"""

from __future__ import annotations

import json

import httpx
import pytest

import app.llm.ollama_client as mod
from app.llm.ollama_client import OllamaClient, OllamaError


@pytest.fixture
def client(monkeypatch):
    """An OllamaClient bound to a MockTransport, with httpx patched away."""

    real_async_client = httpx.AsyncClient

    def make(handler):
        transport = httpx.MockTransport(handler)

        def factory(*args, **kwargs):
            kwargs.pop("transport", None)
            return real_async_client(transport=transport, **kwargs)

        monkeypatch.setattr(mod.httpx, "AsyncClient", factory)
        return OllamaClient(base_url="http://fake:11434", model="gemma3:4b")

    return make


@pytest.mark.asyncio
async def test_generate_returns_response_string(client):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"response": '{"entities": ["A"]}'}, request=request)

    c = client(handler)
    out = await c.generate("my prompt", format="json")
    assert out == '{"entities": ["A"]}'
    assert captured["body"]["model"] == "gemma3:4b"
    assert captured["body"]["format"] == "json"
    assert captured["body"]["prompt"] == "my prompt"


@pytest.mark.asyncio
async def test_generate_passes_system_and_options(client):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"response": "ok"}, request=request)

    c = client(handler)
    await c.generate("p", system="Be precise", temperature=0.4, num_predict=100)
    assert captured["body"]["system"] == "Be precise"
    assert captured["body"]["options"] == {"temperature": 0.4, "num_predict": 100}


@pytest.mark.asyncio
async def test_generate_raises_on_http_error(client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"}, request=request)

    c = client(handler)
    with pytest.raises(OllamaError):
        await c.generate("p")
