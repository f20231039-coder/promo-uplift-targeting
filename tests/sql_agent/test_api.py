from fastapi.testclient import TestClient

import pytest

from nudge.sql_agent import api
from nudge.sql_agent.graph import AgentAnswer


def test_ask_returns_agent_answer(monkeypatch):
    seen = {}

    def fake_ask(question, llm=None):
        seen["q"] = question
        return AgentAnswer(answer="5 customers.", sql="select 5 as n limit 1000", columns=["n"], rows=[[5]],
                           retries=0, latency_ms=12)

    monkeypatch.setattr(api, "ask", fake_ask)
    r = TestClient(api.app).post("/ask", json={"question": "  How many?  "})
    assert r.status_code == 200
    body = r.json()
    assert seen["q"] == "How many?"
    assert body["answer"] == "5 customers." and body["rows"] == [[5]] and body["columns"] == ["n"]
    for key in ("sql", "blocked", "refused", "reason", "retries", "latency_ms", "model"):
        assert key in body


def test_empty_question_rejected():
    client = TestClient(api.app)
    assert client.post("/ask", json={"question": ""}).status_code == 422
    assert client.post("/ask", json={"question": "   "}).status_code == 422
    assert client.post("/ask", json={}).status_code == 422
    assert client.post("/ask", json={"question": "x" * 1001}).status_code == 422


def test_agent_failure_is_a_clean_502(monkeypatch):
    def boom(question, llm=None):
        raise RuntimeError("provider down")

    monkeypatch.setattr(api, "ask", boom)
    r = TestClient(api.app).post("/ask", json={"question": "How many?"})
    assert r.status_code == 502
    assert "provider down" not in r.text  # no internal details leak to the page


def test_health():
    r = TestClient(api.app).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


class FakeLLM:
    def __init__(self, provider):
        self.provider, self.model_name = provider, f"{provider}-model"


@pytest.fixture
def two_providers(monkeypatch):
    monkeypatch.setattr(api, "available_providers", lambda: ["gemini", "bedrock"])
    monkeypatch.setattr(api, "choose_provider", lambda: "gemini")
    monkeypatch.setattr(api, "get_llm", lambda provider=None, max_retries=6: FakeLLM(provider))


def _answer():
    return AgentAnswer(answer="ok", sql="select 1 limit 1000", columns=["n"], rows=[[1]], retries=0, latency_ms=5)


def test_auto_falls_back_to_bedrock_when_gemini_fails(monkeypatch, two_providers):
    calls = []

    def fake_ask(question, llm=None):
        calls.append(llm.provider)
        if llm.provider == "gemini":
            raise RuntimeError("429 quota")
        return _answer()

    monkeypatch.setattr(api, "ask", fake_ask)
    body = TestClient(api.app).post("/ask", json={"question": "How many?"}).json()
    assert calls == ["gemini", "bedrock"]
    assert body["provider"] == "bedrock" and body["fallback"] is True and body["model"] == "bedrock-model"


def test_auto_uses_gemini_without_fallback_when_it_works(monkeypatch, two_providers):
    monkeypatch.setattr(api, "ask", lambda question, llm=None: _answer())
    body = TestClient(api.app).post("/ask", json={"question": "How many?"}).json()
    assert body["provider"] == "gemini" and body["fallback"] is False and body["model"] == "gemini-model"


def test_explicit_model_choice_is_used_and_never_falls_back(monkeypatch, two_providers):
    calls = []

    def fake_ask(question, llm=None):
        calls.append(llm.provider)
        raise RuntimeError("down")

    monkeypatch.setattr(api, "ask", fake_ask)
    r = TestClient(api.app).post("/ask", json={"question": "How many?", "model": "gemini"})
    assert r.status_code == 502 and calls == ["gemini"]


def test_choosing_a_model_without_a_key_is_rejected(monkeypatch):
    monkeypatch.setattr(api, "available_providers", lambda: ["gemini"])
    r = TestClient(api.app).post("/ask", json={"question": "How many?", "model": "bedrock"})
    assert r.status_code == 400
    assert TestClient(api.app).post("/ask", json={"question": "x", "model": "gpt"}).status_code == 422


def test_health_lists_available_models(monkeypatch):
    monkeypatch.setattr(api, "available_providers", lambda: ["gemini", "bedrock"])
    assert TestClient(api.app).get("/health").json()["providers"] == ["gemini", "bedrock"]
