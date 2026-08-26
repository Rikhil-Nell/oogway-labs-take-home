# Lenny Growth Assistant — Backend

FastAPI backend for the Lenny Growth Assistant take-home project.

## Local development

From the repository root:

```bash
cp .env.example .env
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs: http://localhost:8000/docs

## Docker (API + DB)

From the repository root:

```bash
cp .env.example .env
docker compose up --build
```
