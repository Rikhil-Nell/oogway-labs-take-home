import uuid

from app.agents import orchestrator


async def _no_hits(*args, **kwargs):
    return []


async def _fake_stream(*args, **kwargs):
    for token in ("Grounded ", "answer."):
        yield token


def test_streaming_chat_persists_messages(require_db, monkeypatch, client):
    async def _no_search(*args, **kwargs):
        from app.agents.rag_agent import RetrievalPlan
        return RetrievalPlan(hits=[], searched=False)

    monkeypatch.setattr(orchestrator, "plan_retrieval", _no_search)
    monkeypatch.setattr(orchestrator, "stream_chat", _fake_stream)

    register = client.post(
        "/api/v1/auth/register",
        json={
            "username": f"chat_{uuid.uuid4().hex[:8]}",
            "password": "securepass123",
        },
    )
    assert register.status_code == 201
    client.cookies.update(register.cookies)

    created = client.post("/api/v1/sessions", json={})
    assert created.status_code == 201
    session_id = created.json()["id"]

    response = client.post(
        f"/api/v1/sessions/{session_id}/chat",
        json={"content": "What drives retention?", "mode": "chat"},
    )
    assert response.status_code == 200
    assert "event: status" in response.text
    assert "event: token" in response.text
    assert "event: done" in response.text

    messages = client.get(f"/api/v1/sessions/{session_id}/messages")
    assert messages.status_code == 200
    payload = messages.json()
    assert [message["role"] for message in payload] == ["user", "assistant"]
    assert payload[1]["content"] == "Grounded answer."

    sessions = client.get("/api/v1/sessions")
    assert sessions.status_code == 200
    assert sessions.json()[0]["title"] == "What drives retention?"


async def _ship30_stream(*args, **kwargs):
    yield "# Hook\n\nStructured essay body."


def test_ship30_mode_streams_and_persists(require_db, monkeypatch, client):
    async def _no_search(*args, **kwargs):
        from app.agents.rag_agent import RetrievalPlan
        return RetrievalPlan(hits=[], searched=False)

    monkeypatch.setattr(orchestrator, "plan_retrieval", _no_search)
    monkeypatch.setattr(orchestrator, "stream_chat", _ship30_stream)

    register = client.post(
        "/api/v1/auth/register",
        json={
            "username": f"ship30_{uuid.uuid4().hex[:8]}",
            "password": "securepass123",
        },
    )
    assert register.status_code == 201
    client.cookies.update(register.cookies)

    created = client.post("/api/v1/sessions", json={})
    session_id = created.json()["id"]

    response = client.post(
        f"/api/v1/sessions/{session_id}/chat",
        json={"content": "Write a Ship 30 essay on retention", "mode": "ship30"},
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    assert "event: artifact" not in response.text

    messages = client.get(f"/api/v1/sessions/{session_id}/messages")
    assistant = next(item for item in messages.json() if item["role"] == "assistant")
    assert "Structured essay body" in assistant["content"]
    assert assistant["metadata"]["mode"] == "ship30"
