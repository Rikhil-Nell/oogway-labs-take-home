# Lenny Growth Assistant

Take-home project for the Forward Deployed Engineer role.

## Quick start

### API + database (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- DB only: `docker compose up -d db`

### Local API with Docker DB

```bash
cp .env.example .env
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Repository layout

```text
backend/          FastAPI app, Alembic, uv project
frontend/         SolidJS + Vite (planned)
docs/             PRD.md, design.md, architecture.md
agent-transcripts/
docker-compose.yml
Dockerfile
```

See `backend/README.md` for backend-specific notes.
