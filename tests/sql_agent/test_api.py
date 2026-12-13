from fastapi.testclient import TestClient

from nudge.sql_agent import api
from nudge.sql_agent.graph import AgentAnswer


def test_ask_returns_agent_answer(monkeypatch):
    seen = {}

    def fake_ask(question):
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
    def boom(question):
        raise RuntimeError("provider down")

    monkeypatch.setattr(api, "ask", boom)
    r = TestClient(api.app).post("/ask", json={"question": "How many?"})
    assert r.status_code == 502
    assert "provider down" not in r.text  # no internal details leak to the page


def test_health():
    r = TestClient(api.app).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
