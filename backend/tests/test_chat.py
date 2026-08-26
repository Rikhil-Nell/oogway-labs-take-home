import uuid

from app.agents import orchestrator


async def _no_hits(*args, **kwargs):
    return []


async def _fake_stream(*args, **kwargs):
    for token in ("Grounded ", "answer."):
        yield token


def test_streaming_chat_persists_messages(require_db, monkeypatch, client):
    monkeypatch.setattr(orchestrator, "_retrieve", _no_hits)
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
