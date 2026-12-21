"""Chat providers. The rest of the app depends only on `ChatProvider.chat`, so the language model
backend can be swapped through settings (CHATBOT_PROVIDER) without touching any other code."""
from typing import Optional, Protocol

import httpx
from django.conf import settings


class ProviderUnavailable(Exception):
    """The language model backend could not be reached or returned an unusable answer."""


class ChatProvider(Protocol):
    def chat(self, messages: list) -> str: ...


class OllamaProvider:
    """Talks to a locally hosted model (default Gemma 3) through Ollama's /api/chat endpoint."""

    def __init__(self, url: str, model: str, timeout: float, client: Optional[httpx.Client] = None):
        self._model = model
        self._client = client or httpx.Client(base_url=url.rstrip("/"), timeout=timeout)

    def chat(self, messages: list) -> str:
        try:
            response = self._client.post("/api/chat", json={"model": self._model, "messages": messages, "stream": False})
            response.raise_for_status()
            content = response.json()["message"]["content"].strip()
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            raise ProviderUnavailable("The assistant is not available right now.") from exc
        if not content:
            raise ProviderUnavailable("The assistant returned an empty answer.")
        return content


class EchoProvider:
    """Deterministic stand-in for development and tests: no model required."""

    def chat(self, messages: list) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return f"(echo) You asked: {last_user}"


def get_provider() -> ChatProvider:
    name = settings.CHATBOT_PROVIDER
    if name == "ollama":
        return OllamaProvider(settings.OLLAMA_URL, settings.OLLAMA_MODEL, settings.CHATBOT_TIMEOUT_SECONDS)
    if name == "echo":
        return EchoProvider()
    raise ValueError(f"Unknown CHATBOT_PROVIDER: {name!r}")
