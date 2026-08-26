import uuid

from app.agents import orchestrator


async def _no_hits(*args, **kwargs):
    return []


async def _markdown_artifact_stream(*args, **kwargs):
    yield "# Retention playbook\n\nUse [1] to validate onboarding."


def test_artifact_chat_creates_persisted_artifact(require_db, monkeypatch, client):
    async def _no_search(*args, **kwargs):
        from app.agents.rag_agent import RetrievalPlan
        return RetrievalPlan(hits=[], searched=False)

    monkeypatch.setattr(orchestrator, "plan_retrieval", _no_search)
    monkeypatch.setattr(orchestrator, "stream_chat", _markdown_artifact_stream)

    register = client.post(
        "/api/v1/auth/register",
        json={
            "username": f"artifact_{uuid.uuid4().hex[:8]}",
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
        json={"content": "Create a retention playbook", "mode": "artifact"},
    )
    assert response.status_code == 200
    assert "event: artifact" in response.text
    assert "event: done" in response.text
    assert "event: token" not in response.text

    listed = client.get(f"/api/v1/sessions/{session_id}/artifacts")
    assert listed.status_code == 200
    artifacts = listed.json()
    assert len(artifacts) == 1
    assert artifacts[0]["format"] == "html"
    assert "Retention playbook" in artifacts[0]["content"]

    messages = client.get(f"/api/v1/sessions/{session_id}/messages")
    assert messages.status_code == 200
    assistant = [item for item in messages.json() if item["role"] == "assistant"][-1]
    assert assistant["metadata"]["artifact_id"] == artifacts[0]["id"]
    assert "artifact panel" in assistant["content"].lower()

    fetched = client.get(f"/api/v1/artifacts/{artifacts[0]['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"]


def test_manual_artifact_create(require_db, registered_user, client):
    client.cookies.update(registered_user["cookies"])
    session = client.post("/api/v1/sessions", json={"title": "Brief"})
    assert session.status_code == 201
    session_id = session.json()["id"]

    created = client.post(
        f"/api/v1/sessions/{session_id}/artifacts",
        json={
            "title": "Growth checklist",
            "format": "markdown",
            "content": "## Checklist\n\n- Measure activation",
        },
    )
    assert created.status_code == 201
    artifact_id = created.json()["id"]

    listed = client.get(f"/api/v1/sessions/{session_id}/artifacts")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    other = client.get(f"/api/v1/artifacts/{artifact_id}")
    assert other.status_code == 200
    assert other.json()["title"] == "Growth checklist"
