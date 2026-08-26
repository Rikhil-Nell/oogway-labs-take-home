# Lenny Growth Assistant — Backend

FastAPI backend for the Lenny Growth Assistant take-home project.

## Local development

From the repository root:

```bash
cp .env.example .env
docker compose up -d db
cd backend
uv sync --all-extras
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Register the first user via `POST /api/v1/auth/register` (or use `/docs`). Sessions require auth cookies.

API docs: http://localhost:8000/docs

## Conversation loop

- `POST /api/v1/sessions/{id}/chat` — SSE stream (`chat`, `ship30`, `artifact`)
- `GET /api/v1/sessions` — current user's conversations
- `GET /api/v1/sessions/{id}/messages` — persisted messages + citation metadata
- `GET/POST /api/v1/sessions/{id}/artifacts` — generated artifact workspace
- `GET /api/v1/config` — active provider/model and RAG readiness

`LLM_PROVIDER=llamacpp` uses the OpenAI-compatible local Qwen server.
`LLM_PROVIDER=anthropic` uses Claude Agent SDK and requires `ANTHROPIC_API_KEY`.

## Docker (API + DB)

From the repository root:

```bash
cp .env.example .env
docker compose up --build
```
