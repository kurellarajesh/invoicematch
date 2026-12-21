import json

import httpx
import pytest
from rest_framework.test import APIClient

from apps.chatbot.models import ChatMessage
from apps.chatbot.prompts import SYSTEM_PROMPT
from apps.chatbot.providers import EchoProvider, OllamaProvider, ProviderUnavailable, get_provider

pytestmark = pytest.mark.django_db
CHAT = "/api/v1/chat/"
HISTORY = "/api/v1/chat/history/"


def ollama_with(handler):
    return OllamaProvider("http://ollama", "gemma3", 5, client=httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(handler)))


# ---- providers ---------------------------------------------------------------
def test_ollama_provider_sends_model_and_messages_and_returns_content():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.read()), path=request.url.path)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "  Hello there  "}})

    assert ollama_with(handler).chat([{"role": "user", "content": "hi"}]) == "Hello there"
    assert seen["path"] == "/api/chat" and seen["model"] == "gemma3" and seen["stream"] is False
    assert seen["messages"] == [{"role": "user", "content": "hi"}]


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(500),
    lambda r: httpx.Response(200, json={"unexpected": True}),
    lambda r: httpx.Response(200, json={"message": {"content": "   "}}),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused")),
])
def test_ollama_failures_become_provider_unavailable(handler):
    with pytest.raises(ProviderUnavailable):
        ollama_with(handler).chat([{"role": "user", "content": "hi"}])


def test_provider_selection_from_settings(settings):
    settings.CHATBOT_PROVIDER = "echo"
    assert isinstance(get_provider(), EchoProvider)
    settings.CHATBOT_PROVIDER = "ollama"
    assert isinstance(get_provider(), OllamaProvider)
    settings.CHATBOT_PROVIDER = "nope"
    with pytest.raises(ValueError):
        get_provider()


# ---- API ---------------------------------------------------------------------
@pytest.fixture(autouse=True)
def echo_provider(settings):
    settings.CHATBOT_PROVIDER = "echo"


def test_requires_authentication():
    assert APIClient().post(CHAT, {"message": "hi"}, format="json").status_code == 401
    assert APIClient().get(HISTORY).status_code == 401


def test_chat_returns_reply_and_stores_both_messages(viewer, as_user):
    resp = as_user(viewer).post(CHAT, {"message": "How do I match an invoice?"}, format="json")
    assert resp.status_code == 200
    assert resp.json()["role"] == "assistant" and "How do I match an invoice?" in resp.json()["content"]
    assert list(ChatMessage.objects.values_list("role", flat=True)) == ["user", "assistant"]


def test_message_validation(viewer, as_user):
    c = as_user(viewer)
    assert c.post(CHAT, {}, format="json").status_code == 400
    assert c.post(CHAT, {"message": "   "}, format="json").status_code == 400
    assert c.post(CHAT, {"message": "x" * 1001}, format="json").status_code == 400
    assert ChatMessage.objects.count() == 0


def test_history_is_private_to_each_user_and_ordered(viewer, clerk, as_user):
    as_user(viewer).post(CHAT, {"message": "first"}, format="json")
    as_user(viewer).post(CHAT, {"message": "second"}, format="json")
    as_user(clerk).post(CHAT, {"message": "clerk only"}, format="json")
    mine = as_user(viewer).get(HISTORY).json()
    assert [m["role"] for m in mine] == ["user", "assistant", "user", "assistant"]
    assert "clerk only" not in json.dumps(mine)


def test_clear_history_only_clears_my_own(viewer, clerk, as_user):
    as_user(viewer).post(CHAT, {"message": "a"}, format="json")
    as_user(clerk).post(CHAT, {"message": "b"}, format="json")
    assert as_user(viewer).delete(HISTORY).status_code == 204
    assert as_user(viewer).get(HISTORY).json() == []
    assert len(as_user(clerk).get(HISTORY).json()) == 2


def test_model_receives_system_prompt_and_limited_history(viewer, as_user, settings, monkeypatch):
    settings.CHATBOT_HISTORY_LIMIT = 4
    captured = {}

    class Spy:
        def chat(self, messages):
            captured["messages"] = messages
            return "ok"

    monkeypatch.setattr("apps.chatbot.services.get_provider", lambda: Spy())
    c = as_user(viewer)
    for i in range(5):
        c.post(CHAT, {"message": f"q{i}"}, format="json")
    sent = captured["messages"]
    assert sent[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert sent[-1] == {"role": "user", "content": "q4"}
    assert len(sent) == 1 + 4 + 1  # system + last 4 stored messages + the new question


def test_model_outage_returns_503_and_stores_nothing(viewer, as_user, monkeypatch):
    class Down:
        def chat(self, messages):
            raise ProviderUnavailable("The assistant is not available right now.")

    monkeypatch.setattr("apps.chatbot.services.get_provider", lambda: Down())
    resp = as_user(viewer).post(CHAT, {"message": "hello"}, format="json")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "service_unavailable"
    assert ChatMessage.objects.count() == 0
