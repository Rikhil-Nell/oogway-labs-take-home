# PROJECT.md — Living project state

> **Agents:** Read this file at the start of each backend task. Update sections when you complete work, change scope, or add models/endpoints.

**Last updated:** 2026-08-27

---

## Phase tracker

| Phase | Scope | Status |
|-------|--------|--------|
| 1 | Backend scaffold, Docker, Alembic, health | ✅ Done |
| 2 | Docs (PRD, design, architecture) | ✅ Done |
| 3 | Auth (user/password, JWT, rate limits) | ✅ Done |
| 4 | Sessions scoped to users | ✅ Done |
| 5 | Transcript ingestion + RAG + citations | ✅ Done |
| 5a | Model download script + Jina embeddings wrapper | ✅ Done |
| 5b | llama.cpp server in docker compose | ✅ Done |
| 5c | Pre-built seed tarball + `scripts/setup.py` + background ingest | ✅ Done |
| 6 | Dual-provider chat, Ship 30, artifacts | ✅ Done |
| 7 | React frontend + React Bits | ✅ Done |
| 8 | llama.cpp local + Anthropic toggle | ✅ Done |
| 9 | Tests, agent transcripts, demo video | 🟨 Tests/transcript done; video pending |

---

## Scope decisions (locked)

- **Users:** Product-side dept (Growth PM + Product Marketer)
- **Auth:** Username/password (not Google OAuth); bcrypt + JWT cookies
- **Rate limiting:** In-memory (`slowapi`); no Redis node
- **DB:** Local Postgres via Docker (`pgvector/pg16`)
- **Agent layer:** Custom orchestrator + dual LLM adapters (llama.cpp, Anthropic Messages API)
- **Frontend:** React + Vite + Tailwind; React Bits via shadcn registry
- **Citations:** UI chips, expand on click
- **LLM:** llama.cpp/Qwen local default; Anthropic optional via UI toggle

---

## Database models

| Table | Purpose | Migration |
|-------|---------|-----------|
| `users` | username, password_hash, profile, memory_notes, provider pref | `b2c3d4e5f6a7` + `a1b2c3d4e5f7` |
| `refresh_tokens` | Hashed refresh tokens, rotation | `b2c3d4e5f6a7` |
| `sessions` | Chat sessions (`user_id` FK) | `a1b2c3d4e5f6` + `b2c3d4e5f6a7` |
| `messages` | Chat messages + citations/metadata | `a1b2c3d4e5f6` + `d4e5f6a7b8c9` |
| `transcript_chunks` | pgvector transcript retrieval | `c3d4e5f6a7b8` |
| `artifacts` | Markdown/HTML outputs | `e5f6a7b8c9d0` |

---

## API endpoints

### Live
| Method | Path | Auth | Notes |
|--------|------|------|-------|
| GET | `/health` | No | Liveness |
| GET | `/health/db` | No | DB check |
| POST | `/api/v1/auth/register` | No | Rate limited; `ALLOW_REGISTRATION` env |
| POST | `/api/v1/auth/login` | No | Rate limited |
| POST | `/api/v1/auth/refresh` | Cookie | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Cookie | Revoke + clear cookies |
| GET | `/api/v1/auth/me` | Yes | Current user |
| GET | `/api/v1/config` | No | Provider/model/RAG status |
| GET | `/api/v1/sessions` | Yes | List own sessions |
| POST | `/api/v1/sessions` | Yes | Create chat session |
| GET | `/api/v1/sessions/{id}` | Yes | Own session only |
| DELETE | `/api/v1/sessions/{id}` | Yes | Delete own session |
| GET | `/api/v1/sessions/{id}/messages` | Yes | Own session only |
| POST | `/api/v1/sessions/{id}/chat` | Yes | SSE grounded reply |
| GET/POST | `/api/v1/sessions/{id}/artifacts` | Yes | Artifact list/create |
| GET | `/api/v1/artifacts/{id}` | Yes | Own artifact |
| GET | `/api/v1/rag/status` | No | Episode/chunk counts |
| POST | `/api/v1/rag/episodes/filter` | Yes | `filter_episodes` tool |
| POST | `/api/v1/rag/chunks/search` | Yes | `search_transcript_chunks` tool |

## Environment variables

See **[`docs/configuration.md`](configuration.md)** for local vs Docker, paths, and profiles.

Quick reference: copy `.env.example` → `.env` at repo root. Key groups:

- `DATABASE_*` — Postgres (`localhost:5433` local, `db:5432` in compose)
- `SECRET_KEY`, auth cookies — JWT
- `LLM_*` / `ANTHROPIC_*` — chat provider
- `EMBEDDING_*`, `MODELS_DIR` — query-time RAG (CPU in Docker, optional CUDA locally)
- `AUTO_*`, `SEED_*` — background RAG load on API start
- `LLM_PORT`, `FRONTEND_PORT`, `LLM_N_GPU_LAYERS` — compose only

---

## Backend conventions

1. **Models** → **Alembic revision** → **Schemas** → **Controller** → **Router**
2. All models imported in `app/models/__init__.py`
3. Repo-root `.env` loaded by `app/core/config.py` (see `docs/configuration.md`)
4. Traction-style `database.py` and `alembic/env.py` — don't replace

---

## Changelog

### 2026-08-27
- Doc alignment: custom orchestrator (not Claude Agent SDK) across PRD/architecture/AGENTS
- Cross-session user memory (`memory_notes`, `app/agents/memory.py`)
- Agentic RAG planner (`app/agents/rag_agent.py`) — retrieval only when needed
- Artifact UX: side panel, HTML default, progress streaming

### 2026-08-26 (later)
- Streaming grounded chat with bounded memory and persisted citation metadata
- Local llama.cpp + Anthropic Messages API provider adapter
- Ship 30 and Markdown artifact modes; artifact API and viewer
- React/Vite frontend with auth, session sidebar, SSE chat, citation chips, and artifact panel
- React Bits SpotlightCard installed through shadcn registry MCP
- Model download script (`scripts/download_models.py`) for Qwen GGUF + Jina embeddings
- Unified setup (`scripts/setup.py`) — parallel downloads with Rich terminal UI
- Pre-built RAG seed bundle (`scripts/build_seed_bundle.py`) — pg_dump tarball, ~50–100 MB
- Background ingest on API start; `GET /api/v1/rag/status` exposes phase/progress
- `app/rag/embeddings.py` — Jina v5 query/document encode helpers
- `models/` directory with gitignore for local artifacts

### 2026-08-26
- Added AGENTS.md, PROJECT.md, backend cursor rule
- Added User, RefreshToken; sessions linked to users
- Auth API: register, login, refresh, logout, me
- In-memory rate limiting + request volume logging

### 2026-08-25
- Initial backend scaffold, sessions/messages, Docker Compose

---

## Open items

- [ ] Publish generated RAG seed tarball to HuggingFace
- [ ] Record final demo video
- [x] Auth: username/password with JWT cookies (replaces anonymous sessions)
