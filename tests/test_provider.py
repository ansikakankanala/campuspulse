import io
import json

import pytest

from app.llm import provider


def test_groq_request_and_reply(monkeypatch):
    seen = {}

    def fake(request, timeout):
        seen.update(url=request.full_url, auth=request.get_header("Authorization"))
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": " Hi "}}]}).encode())

    monkeypatch.setattr(provider, "urlopen", fake)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    assert provider.Groq().chat([]) == "Hi"
    assert seen == {"url": "https://api.groq.com/openai/v1/chat/completions", "auth": "Bearer test-key"}


def test_groq_without_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(provider.LLMError):
        provider.Groq().chat([])


def test_hybrid_ignores_old_ollama_chat_setting(monkeypatch):
    from flask import Flask
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    with Flask(__name__).app_context():
        assert isinstance(provider.get_ai(), provider.Groq)
    assert not hasattr(provider.OllamaEmbedder, "chat")
