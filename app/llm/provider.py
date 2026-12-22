"""Hybrid AI: local Ollama makes embeddings, Groq writes answers."""
import json
import os
from urllib.request import Request, urlopen

from flask import current_app


class LLMError(Exception):
    pass


class OllamaEmbedder:
    def __init__(self):
        self.url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
        self.embed_model = os.getenv("OLLAMA_EMBED_MODEL", "embeddinggemma")

    def _post(self, path, body, url=None, headers=None):
        url = url or self.url
        try:
            request = Request(url + path, json.dumps(body).encode(),
                              {"Content-Type": "application/json", **(headers or {})})
            with urlopen(request, timeout=180) as response:
                return json.load(response)
        except (OSError, ValueError) as error:
            detail = error.read().decode(errors="replace") if hasattr(error, "read") else ""
            raise LLMError(f"{url}{path}: {error} {detail}") from error

    def embed(self, texts):
        return self._post("/api/embed", {"model": self.embed_model, "input": texts})["embeddings"]

class Groq(OllamaEmbedder):
    """chat() goes to Groq; embed() is inherited from the local embedder."""

    def __init__(self):
        super().__init__()
        self.key = os.getenv("GROQ_API_KEY", "")
        self.chat_model = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b")

    def chat(self, messages):
        if not self.key:
            raise LLMError("GROQ_API_KEY is missing from .env")
        reply = self._post("/chat/completions", {"model": self.chat_model, "messages": messages, "temperature": 0.1},
                           url="https://api.groq.com/openai/v1",
                           headers={"Authorization": f"Bearer {self.key}", "User-Agent": "CampusPulse/1.0"})
        return (reply["choices"][0]["message"]["content"] or "").strip()


def get_ai():
    if "AI" in current_app.config:  # tests supply a fake
        return current_app.config["AI"]
    return Groq()
