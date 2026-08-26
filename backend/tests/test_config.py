def test_public_config_shape(client):
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    body = response.json()
    assert body["default_llm_provider"] in {"llamacpp", "anthropic"}
    assert body["llm_provider"] == body["default_llm_provider"]
    assert isinstance(body["llm_model"], str) and body["llm_model"]
    assert isinstance(body["rag_ready"], bool)
    assert isinstance(body["rag_phase"], str)
    providers = body["llm_providers"]
    assert len(providers) == 2
    ids = {item["id"] for item in providers}
    assert ids == {"llamacpp", "anthropic"}
    local = next(item for item in providers if item["id"] == "llamacpp")
    assert local["label"] == "Local AI"
    assert local["available"] is True
