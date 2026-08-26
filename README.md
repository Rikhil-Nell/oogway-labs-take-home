# Lenny Growth Assistant

Take-home project for the Forward Deployed Engineer role.

## Quick start (evaluators)

```powershell
cp .env.example .env
.\scripts\setup.ps1              # parallel: chat model + embeddings + RAG seed
docker compose up --build
```

```bash
cp .env.example .env
./scripts/setup.sh
docker compose up --build
```

- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- App: http://localhost:5173
- RAG progress: http://localhost:8000/api/v1/rag/status

The API starts immediately; RAG data loads in the **background** (restore from seed bundle ~2–5 min, or slow embed fallback).

### What `setup.ps1` downloads (in parallel)

| Asset | Size | Time (typical) |
|-------|------|----------------|
| Qwen 3.5 9B Q4_K_M (chat) | ~5.7 GB | 10–30 min |
| Jina v5 text nano (embeddings) | ~600 MB | 2–5 min |
| RAG seed bundle (303 episodes + vectors) | ~50–100 MB | 1–3 min |

Options: `--force`, `--no-seed`, `--chat-only`, `--no-chat`

**Configuration:** see [`docs/configuration.md`](docs/configuration.md) for `.env` profiles (evaluator vs local dev vs maintainer).

### RAG seed bundle (fast path)

Full corpus embeddings are shipped as a **pg_dump tarball** so evaluators don't re-embed on CPU:

1. **You (maintainer, once):** run full ingest, then `.\scripts\build-seed-bundle.ps1` → upload `data/seed/lenny-rag-seed-v1.tar.gz` to HuggingFace
2. **Evaluators:** set `SEED_BUNDLE_HF_REPO` in `.env` (or `SEED_BUNDLE_URL`); `setup.ps1` downloads it
3. **On API start:** background `pg_restore` loads all 303 episodes (~2–5 min)

If no bundle is configured, the API falls back to background ingest (~60–120 min
on a typical CPU) — all episodes, no subset. The API remains available while it runs.

### API + database only

```bash
cp .env.example .env
docker compose up --build
```

DB only: `docker compose up -d db`

### Local API with Docker DB (dev)

```bash
cp .env.example .env
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

> **Port 5433:** Docker Postgres maps to host port **5433** to avoid conflicting with local PostgreSQL on 5432.

### Full stack in Docker

Requires NVIDIA GPU + [setup script](#quick-start-evaluators) first:

```bash
docker compose up --build
```

- llama.cpp: http://localhost:8080/v1
- Postgres: localhost:5433
- React app: http://localhost:5173

### LLM provider

Local AI through llama.cpp (Qwen by default) is the default. Logged-in users can
switch **Local AI ↔ Claude** in the app; the choice is saved per user. To make the
server default Claude instead:

```env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=...
ANTHROPIC_MODEL=claude-sonnet-4-6
```

Both providers share the same bounded history, RAG context, citations, Ship 30,
and artifact pipeline.

## Chat API

`POST /api/v1/sessions/{id}/chat` accepts:

```json
{ "content": "How do guests approach retention?", "mode": "chat" }
```

Modes are `chat`, `ship30`, and `artifact`. The response is Server-Sent Events:
`status`, `token`, `citation`, `artifact`, `done`, or `error`.

## Manual evaluator checklist

1. Register, create a conversation, and confirm it appears in the sidebar.
2. Ask “How do Lenny's guests approach product-led growth?” and expand a citation.
3. Ask a follow-up; confirm the previous turn remains in context.
4. Select **Ship 30 essay** and verify a structured 1,000–1,400 word response.
5. Select **Create artifact** and verify the right-hand Preview/Source panel.
6. Restart Compose and confirm sessions/messages persist.
7. Set `LLM_PROVIDER=anthropic` with a key and confirm the provider badge changes.

## Tests

From `backend/` (Postgres optional — integration tests skip when DB is down):

```bash
cd backend
uv run alembic upgrade head   # when Postgres is running
uv run pytest -q
```

| Area | Test files |
|------|------------|
| Health & config | `test_health.py`, `test_config.py` |
| Auth | `test_auth.py` |
| Chat & SSE | `test_chat.py` |
| Artifacts | `test_artifacts.py` |
| Agent prompts / memory | `test_agent_unit.py`, `test_memory.py` |
| RAG planner | `test_rag_agent.py` |
| Provider resolution | `test_provider.py` |

Typical result: **23 passed**, **9 skipped** (DB-dependent) when Postgres is not running.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Chat returns “Local LLM unavailable” | `llm` container down or models missing | Run `.\scripts\setup.ps1`; `docker compose up llm` or full stack |
| No citations / “corpus not ready” | RAG seed still restoring | Watch `GET /api/v1/rag/status` until `ready: true` (~2–5 min with seed bundle) |
| `/health/db` fails | Postgres not up or wrong port | `docker compose up -d db`; use port **5433** on host |
| Claude toggle greyed out | No API key | Set `ANTHROPIC_API_KEY` in `.env`, restart API |
| Registration 403 | Closed eval environment | Set `ALLOW_REGISTRATION=true` in `.env` |
| Artifact panel empty | Stream still running or HTML parse error | Wait for `artifact` SSE event; check browser console |
| Slow first artifact (Claude) | Full RAG + long generation | Normal for Sonnet; progress shows in UI during draft |
| Alembic errors on upgrade | Stale DB volume | `docker compose down -v` (destroys data) then `up` + migrate |

Logs: `docker compose logs -f api` for retrieval phase, provider, and errors.

## Repository layout

```text
backend/          FastAPI, agent loop, RAG, Alembic
frontend/         React + Vite + Tailwind + React Bits
docs/             PRD.md, design.md, architecture.md
scripts/          setup.py, download_models.py, seed builders
agent-transcripts/
docker-compose.yml
Dockerfile
```

See `backend/README.md` for backend-specific notes.
