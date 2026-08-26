# AGENTS.md — Lenny Growth Assistant

Instructions for AI coding agents working in this repository.

## Project

Internal AI assistant over Lenny's Podcast transcripts. Monorepo: `backend/` (FastAPI), `frontend/` (React + Vite), `docs/`.

**Read first:** [`docs/PROJECT.md`](docs/PROJECT.md) — living scope, status, and conventions. Update it when you change architecture, models, or phase status.

**Product context:** [`docs/PRD.md`](docs/PRD.md) · **UI:** [`docs/design.md`](docs/design.md) · **System:** [`docs/architecture.md`](docs/architecture.md) · **Env:** [`docs/configuration.md`](docs/configuration.md)

## Stack (backend)

| Layer | Choice |
|-------|--------|
| Framework | FastAPI |
| ORM | SQLModel (SQLAlchemy metadata for Alembic) |
| DB | PostgreSQL + pgvector (Docker) |
| Migrations | Alembic async (`backend/alembic/env.py` — do not rewrite; matches traction pattern) |
| Package manager | uv — **`scripts/sync-backend.ps1`** to install deps; never `uv sync --extra X` alone |
| Agent layer | Custom orchestrator (`app/agents/orchestrator.py`); llama.cpp + Anthropic Messages API |
| Auth | Username/password, bcrypt, JWT httpOnly cookies + refresh rotation |

## Backend layout

```text
backend/app/
  api/v1/routers/   # Thin HTTP — validation + delegate to controllers
  controllers/      # Business logic
  core/             # config, security, logging, rate_limit, middleware
  db/database.py    # Async engine + get_db
  models/           # SQLModel tables — import all in models/__init__.py for Alembic
  schemas/          # Pydantic request/response (not DB models)
  agents/           # LLM adapters, prompts, conversation orchestration
  rag/              # Ingest, restore, retrieve
```

**Rules:**
- Routers stay thin; logic lives in controllers.
- New tables → model in `models/`, register in `models/__init__.py`, Alembic revision.
- Request/response types in `schemas/`, never expose `password_hash`.
- Use `async`/`await` end-to-end with `AsyncSession`.
- Run from `backend/`: `uv run uvicorn app.main:app --reload`

## Security (non-negotiable)

- Passwords: **bcrypt** only; never log or return secrets.
- Auth cookies: `httpOnly`, `SameSite=lax`, `secure` when not in development.
- Login failures: generic message ("Invalid username or password"); no user enumeration.
- Refresh tokens: store **SHA-256 hash** in DB; rotate on refresh; revoke family on reuse.
- Rate limits: **in-memory** (`slowapi`) — no Redis required for this project.
- HTML artifacts (frontend): sandbox/sanitize — see `docs/architecture.md`.

## What not to do

- Do not add a nested git repo under `backend/`.
- Do not commit `.env`, API keys, or agent transcripts with secrets.
- Do not replace SQLModel/Alembic env.py with sync SQLAlchemy boilerplate.
- Do not skip updating `docs/PROJECT.md` after meaningful backend changes.

## Commands

```bash
# First-time setup (parallel downloads + Rich UI)
./scripts/setup.sh             # or .\scripts\setup.ps1 on Windows

# Refresh backend deps only (safe — does not uninstall other packages)
./scripts/sync-backend.sh

# Optional: CUDA torch for fast local RAG ingest (NVIDIA GPU)
./scripts/install-cuda-torch.sh

# Or download models only (~6 GB)
./scripts/download-models.sh

# Build RAG seed tarball (maintainer — after full ingest)
./scripts/build-seed-bundle.ps1

# DB only
docker compose up -d db

# Migrations
cd backend && uv run alembic upgrade head

# Dev server
cd backend && uv run uvicorn app.main:app --reload --port 8000

# Tests
cd backend && uv run pytest -q

# Full stack
docker compose up --build
```

**uv rule:** Only `sync-backend.*` runs `uv sync`. All other scripts use `uv run --no-sync`. Never `uv sync --extra rag` (or any single extra) — it uninstalls everything else.

## Current phase

See **Phase tracker** in `docs/PROJECT.md`. Backend before frontend. Auth + sessions before RAG/agents.
