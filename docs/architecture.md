# Architecture — Lenny Growth Assistant

> System design and technical topology. Product requirements in [PRD.md](./PRD.md); UI in [design.md](./design.md).

## 1. High-level topology

```text
┌─────────────────────────────────────────────────────────────┐
│  Frontend (React + Vite + React Bits)                       │
│  Chat │ Citation chips │ Artifact viewer │ LLM badge        │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP / SSE
┌───────────────────────────▼─────────────────────────────────┐
│  FastAPI (backend/)                                         │
│  /api/v1/sessions │ /chat │ /artifacts │ /health            │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ Agent         │   │ RAG / Retrieve│   │ PostgreSQL    │
│ orchestrator  │   │ (pgvector)    │   │ users         │
│ modes + tools │   │ transcript    │   │ sessions      │
└───────┬───────┘   │ chunks        │   │ messages      │
        │           └───────────────┘   │ artifacts     │
        │                               └───────────────┘
        ▼
┌───────────────┐
│ LLM adapters  │
│ llama.cpp     │
│ Anthropic API │
└───────────────┘
```

**Deployment (local):** `docker compose up --build` runs `db`, `llm` (llama.cpp + GPU), `api`, and `frontend` (nginx → React build, proxies `/api` and `/health` to `api`). App: http://localhost:5173

---

## 2. Repository layout

```text
oogway-labs-take-home/
├── backend/           # uv project, FastAPI, Alembic
│   ├── app/
│   │   ├── api/       # Routers (thin HTTP)
│   │   ├── controllers/
│   │   ├── core/      # config, logging
│   │   ├── db/
│   │   ├── models/    # SQLModel tables
│   │   ├── agents/    # local + Claude adapters, orchestration
│   │   ├── rag/       # ingest, retrieve, seed restore
│   │   └── schemas/
│   └── alembic/
├── frontend/          # React + Vite + Tailwind + React Bits
├── docs/
├── agent-transcripts/
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

---

## 3. Database schema

### Auth & users

**users**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| username | varchar(50) unique | Login identifier |
| password_hash | varchar(255) | bcrypt |
| email | varchar(320) optional | |
| display_name | varchar(100) optional | From registration or chat memory |
| memory_notes | JSONB | Cross-session facts (name, role, etc.) |
| preferred_llm_provider | varchar(20) optional | `llamacpp` \| `anthropic` |
| is_active | boolean | |
| created_at / updated_at | timestamptz | |

**refresh_tokens**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | UUID FK → users | |
| token_hash | varchar(64) | SHA-256 of refresh token |
| expires_at | timestamptz | |
| revoked_at | timestamptz optional | Rotation / reuse detection |

### Chat

**sessions**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | Session identifier |
| user_id | UUID FK → users | Owner |
| title | varchar(255) optional | Auto from first message |
| client_metadata | JSONB | user_agent, etc. |
| created_at / updated_at | timestamptz | |

**messages**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| session_id | UUID FK → sessions | |
| role | varchar(20) | user \| assistant \| system |
| content | text | |
| citations | JSONB optional | Persisted citation chips |
| metadata | JSONB optional | artifact_id, progress, etc. |
| created_at / updated_at | timestamptz | |

**artifacts**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| session_id | UUID FK → sessions | |
| title | varchar(255) | From `# Title` or generated |
| format | varchar(20) | markdown \| html |
| content | text | Full artifact body |
| created_at / updated_at | timestamptz | |

### RAG corpus

**episodes**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| slug | varchar(120) unique | Source file key |
| guest | varchar(255) | Citation display |
| title | varchar(500) | |
| publish_date | date optional | |
| youtube_url | varchar(500) optional | |
| source_path | varchar(500) | Traceability to transcript file |

**transcript_chunks**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| episode_id | UUID FK → episodes | |
| chunk_index | int | Order within episode |
| text | text | Chunk body |
| embedding | vector(768) | pgvector (Jina v5) |

**episode_topics** — optional topic tags per episode for `filter_episodes` tool.

Citations are stored on **messages** as JSONB (no separate join table in v1).

---

## 4. API endpoints

### Health & config
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health` | No | Liveness |
| GET | `/health/db` | No | DB connectivity |
| GET | `/api/v1/config` | No | Provider, model, RAG readiness |

### Auth
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/auth/register` | No | Create account |
| POST | `/api/v1/auth/login` | No | Issue JWT cookies |
| POST | `/api/v1/auth/refresh` | Cookie | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Cookie | Revoke + clear cookies |
| GET | `/api/v1/auth/me` | Yes | Current user |
| PATCH | `/api/v1/auth/me/llm-provider` | Yes | Update preferred LLM provider |

### Sessions & chat
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/sessions` | Yes | List own sessions |
| POST | `/api/v1/sessions` | Yes | Create chat session |
| GET | `/api/v1/sessions/{id}` | Yes | Get session |
| DELETE | `/api/v1/sessions/{id}` | Yes | Delete session |
| GET | `/api/v1/sessions/{id}/messages` | Yes | List messages |
| POST | `/api/v1/sessions/{id}/chat` | Yes | SSE stream (chat / ship30 / artifact) |

### Artifacts & RAG
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET/POST | `/api/v1/sessions/{id}/artifacts` | Yes | List / create artifacts |
| GET | `/api/v1/artifacts/{id}` | Yes | Fetch artifact for viewer |
| GET | `/api/v1/rag/status` | No | Ingest/restore progress |
| POST | `/api/v1/rag/episodes/filter` | Yes | Agent tool: filter by guest/topic |
| POST | `/api/v1/rag/chunks/search` | Yes | Agent tool: vector search |

---

## 5. Ingestion & retrieval flow

```text
Lenny transcript repo (files)
        │
        ▼
  Ingest / seed restore
  · parse / chunk
  · embed (local Jina v5)
  · store episodes + transcript_chunks
        │
        ▼
  User message
        │
        ▼
  Agentic retrieval planner (optional)
  · skip for greetings / meta / memory turns
  · filter_episodes + search_transcript_chunks when needed
        │
        ▼
  Orchestrator builds prompt + history + USER MEMORY
        │
        ▼
  LLM adapter (llama.cpp or Anthropic Messages API)
        │
        ▼
  SSE response + citation metadata → persist message
```

**Traceability:** Each chunk retains `episode_id`, guest/title, and excerpt for citation chip expansion.

Ingestion restores a pre-built seed in the background, then falls back to full local embedding.

---

## 6. Agent routing (custom orchestrator)

Implemented in `app/agents/orchestrator.py` with mode-specific system prompts in `app/agents/prompts.py`.

| Mode | Trigger | Output |
|------|---------|--------|
| **chat** | Default Q&A | Answer + citation refs when RAG ran |
| **ship30** | Composer skill | ~1,000–1,400 word structured essay |
| **artifact** | Composer skill | Markdown or HTML/CSS in side panel |

**Retrieval:** `app/agents/rag_agent.py` decides whether to search the corpus (tool-calling loop for Anthropic; heuristics for local). Casual turns (e.g. “do you remember me?”) skip RAG and use **USER MEMORY** + session history instead.

**LLM adapters:** `app/agents/llm.py` streams tokens from llama.cpp (OpenAI-compatible) or the Anthropic Messages API — same orchestrator for both providers.

---

## 7. LLM & embedding configuration

Full matrix (local vs Docker, paths, torch): **[`docs/configuration.md`](configuration.md)**

```env
# Chat
LLM_PROVIDER=llamacpp        # llamacpp | anthropic
LLM_BASE_URL=http://llm:8080/v1   # compose override; localhost:8080 for local uvicorn
LLM_MODEL=qwen3.5-9b
ANTHROPIC_API_KEY=           # optional cloud

# Query-time embeddings (RAG retrieval)
EMBEDDING_DEVICE=cpu         # forced in Docker API; auto/cuda on host
MODELS_DIR=/app/models       # compose mount; ../models for local backend cwd
```

- **Demo default:** llama.cpp serving Qwen 3.5 9B (`llm` service)
- **Anthropic:** `LLM_PROVIDER=anthropic` + API key; no `llm` container needed
- **Ingest** runs on host (`scripts/seed-transcripts.ps1`); API container restores from seed bundle or background-ingests with CPU torch

---

## 8. Artifact security

Generated HTML is **untrusted**.

| Approach | Plan |
|----------|------|
| HTML artifacts | DOMPurify sanitize + iframe `sandbox="allow-scripts"` |
| Allowed | Semantic HTML, Tailwind classes, inline styles in artifact document |
| Blocked | Untrusted navigation, form submission to parent; scripts run only inside sandboxed iframe |
| Markdown | Render to safe HTML subset before display |

Policy documented here; implementation in frontend viewer + optional backend validation.

---

## 9. Observability & resilience

- **Logging:** Structured stdout (request id, session id, model, retrieval hit count)
- **Health:** `/health`, `/health/db`
- **Graceful degradation:**
  - Missing API keys → clear 503/message
  - llama.cpp down → user-facing error, no stack trace leak
  - Empty retrieval → honest assistant response
  - DB connection failure → health endpoint red, chat blocked

---

## 10. Deployment

### Docker Compose services

| Service | Image / build | Notes |
|---------|---------------|-------|
| `db` | pgvector/pgvector:pg16 | Healthcheck, volume `pgdata`, host port 5433 |
| `llm` | `llm/Dockerfile` | llama.cpp server, `./models` mount, NVIDIA GPU |
| `api` | Root `Dockerfile` | `alembic upgrade head` → uvicorn; RAG restore/ingest on boot |
| `frontend` | `frontend/Dockerfile` | nginx serves Vite build; proxies API to `api:8000`; host port 5173 |

### Local dev (API on host)

```bash
docker compose up -d db
cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload
cd frontend && npm run dev
```

---

## 11. Testing strategy

| Layer | Coverage |
|-------|----------|
| API | Health, sessions, chat contract, error shapes |
| RAG | Retrieval returns expected chunks for known query |
| Agent routing | Ship 30 / artifact intents hit correct skill |
| UI | Manual test plan in README (streaming, citations, artifact panel) |

---

## 12. Extension points (client engineer handoff)

- Add transcript sources: extend ingest script + chunk schema
- New modes/skills: add prompt + branch in `orchestrator.py`
- Swap embedder: config-only if interface unchanged
- Claude Agent SDK: optional future adapter — would require subprocess/SSE bridge rework

---

## 13. Open technical items

- Local chat and embedding models are separate by design
- Demo uses **llama.cpp** instead of Ollama (documented in PRD assumptions)
- Agent layer is a **custom orchestrator**, not the Claude Agent SDK subprocess
