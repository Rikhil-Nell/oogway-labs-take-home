import uuid

import pytest


@pytest.fixture
def registered_user(require_db, client):
    username = f"user_{uuid.uuid4().hex[:8]}"
    password = "securepass123"
    response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )
    assert response.status_code == 201
    return {"username": username, "password": password, "cookies": response.cookies}


def test_register_and_login(require_db, client):
    username = f"user_{uuid.uuid4().hex[:8]}"
    password = "securepass123"

    register = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )
    assert register.status_code == 201
    assert register.json()["username"] == username
    assert "password" not in register.json()
    assert register.cookies.get("access_token")

    client.cookies.clear()
    login = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert login.status_code == 200
    assert login.cookies.get("access_token")


def test_login_invalid_credentials(require_db, client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "nobody", "password": "wrongpassword"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_session_requires_auth(require_db, registered_user, client):
    client.cookies.clear()
    response = client.post("/api/v1/sessions", json={"title": "Test"})
    assert response.status_code == 401


def test_authenticated_session_flow(require_db, registered_user, client):
    client.cookies.update(registered_user["cookies"])
    create = client.post("/api/v1/sessions", json={"title": "Research"})
    assert create.status_code == 201
    session_id = create.json()["id"]

    fetch = client.get(f"/api/v1/sessions/{session_id}")
    assert fetch.status_code == 200
    assert fetch.json()["title"] == "Research"

    messages = client.get(f"/api/v1/sessions/{session_id}/messages")
    assert messages.status_code == 200
    assert messages.json() == []


def test_llm_provider_preference(require_db, registered_user, client, monkeypatch):
    client.cookies.update(registered_user["cookies"])

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["llm_provider"] == "llamacpp"

    monkeypatch.setattr(
        "app.controllers.auth_controller.provider_is_available",
        lambda provider: provider.value == "llamacpp",
    )
    blocked = client.patch(
        "/api/v1/auth/me/llm-provider",
        json={"provider": "anthropic"},
    )
    assert blocked.status_code == 400

    monkeypatch.setattr(
        "app.controllers.auth_controller.provider_is_available",
        lambda _provider: True,
    )
    updated = client.patch(
        "/api/v1/auth/me/llm-provider",
        json={"provider": "anthropic"},
    )
    assert updated.status_code == 200
    assert updated.json()["llm_provider"] == "anthropic"
    assert updated.json()["preferred_llm_provider"] == "anthropic"
