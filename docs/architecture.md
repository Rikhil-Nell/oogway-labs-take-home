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
│ Claude Agent  │   │ RAG / Retrieve│   │ PostgreSQL    │
│ SDK           │   │ (pgvector)    │   │ sessions      │
│ skills/tools  │   │ transcript    │   │ messages      │
└───────┬───────┘   │ chunks        │   │ artifacts     │
        │           └───────────────┘   └───────────────┘
        ▼
┌───────────────┐
│ LLM providers │
│ llama.cpp     │
│ Anthropic     │
└───────────────┘
```

**Deployment (local):** `docker compose` runs `db` (pgvector/pg16) + `api` (FastAPI). Frontend dev server on host (`localhost:5173`) or static build served later.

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

### Current (phase 1)

**sessions**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | Session identifier |
| title | varchar(255) | Optional, auto-generated later |
| client_metadata | JSONB | user_agent, etc. |
| created_at | timestamptz | |
| updated_at | timestamptz | |

**messages**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| session_id | UUID FK → sessions | |
| role | varchar(20) | user \| assistant \| system |
| content | text | |
| created_at | timestamptz | |
| updated_at | timestamptz | |

### Planned

**artifacts**
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| session_id | UUID FK | |
| type | varchar | markdown \| html |
| content | text | |
| created_at | timestamptz | |

**transcript_chunks** (RAG)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| source_id | varchar | Episode / file identifier |
| source_title | text | Display label for citation chip |
| guest | text | Optional |
| chunk_text | text | |
| embedding | vector | pgvector |
| metadata | JSONB | timestamps, URLs |

**message_citations** (optional join)
| message_id | chunk_id | excerpt |

---

## 4. API endpoints

### Implemented
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| GET | `/health/db` | DB connectivity |
| POST | `/api/v1/sessions` | Create chat session |
| GET | `/api/v1/sessions/{id}` | Get session |
| GET | `/api/v1/sessions/{id}/messages` | List messages |

### Planned
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/sessions/{id}/chat` | Send message; stream response |
| GET | `/api/v1/sessions/{id}/artifacts` | List artifacts |
| GET | `/api/v1/artifacts/{id}` | Get artifact for viewer |
| POST | `/api/v1/ingest` | Trigger transcript ingest (dev/admin) |
| GET | `/api/v1/config` | LLM provider, model name |

---

## 5. Ingestion & retrieval flow

```text
Lenny transcript repo (files)
        │
        ▼
  Ingest script/job
  · parse / chunk
  · embed (local Jina v5)
  · store in transcript_chunks
        │
        ▼
  User question
        │
        ▼
  Embed query → pgvector similarity search → top-k chunks
        │
        ▼
  Agent prompt + retrieved context → Claude Agent SDK
        │
        ▼
  Response + citation metadata → persist message + chips
```

**Traceability:** Each chunk retains `source_id`, `source_title`, and excerpt for citation chip expansion.

Ingestion restores a pre-built seed in the background, then falls back to full local embedding.

---

## 6. Agent routing (Claude Agent SDK)

Planned skill/tool boundaries:

| Skill / tool | Trigger | Output |
|--------------|---------|--------|
| **Grounded chat** | Default Q&A | Answer + citation refs |
| **Ship 30 essay** | Explicit skill or routed intent | ~1,250 word structured essay |
| **Artifact gen** | User asks for framework/checklist/doc | Markdown or HTML/CSS |

Router logic: agent classifies intent → invokes tool with retrieved context → returns structured result for API persistence.

---

## 7. LLM configuration

```env
LLM_PROVIDER=llamacpp        # llamacpp | anthropic
LLM_BASE_URL=http://llm:8080/v1
LLM_MODEL=qwen3.5-9b
ANTHROPIC_API_KEY=           # optional cloud
```

- **Demo default:** llama.cpp serving Qwen 3.5 9B
- **Agent SDK:** Anthropic when cloud path selected
- **Toggle:** env + UI badge; documented fallback if provider unreachable
- **No code changes** to switch providers — config layer only

---

## 8. Artifact security

Generated HTML is **untrusted**.

| Approach | Plan |
|----------|------|
| HTML artifacts | Sandboxed iframe (`sandbox=""`) or DOMPurify allowlist |
| Allowed | Semantic tags, classes, inline styles (scoped) |
| Blocked | `<script>`, event handlers, external fetch, `javascript:` URLs |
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
| `db` | pgvector/pgvector:pg16 | Healthcheck, volume `pgdata` |
| `api` | Root `Dockerfile` | `alembic upgrade head` → uvicorn |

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
- New skills: register tool in `app/agents/`
- Swap embedder: config-only if interface unchanged
- Production deploy: separate compose override; add auth if needed

---

## 13. Open technical items

- Local chat and embedding models are separate by design
- Ingestion: startup auto-ingest vs `make ingest`
- SSE vs WebSocket for chat streaming
- Citation chip API shape: citations embedded in message JSON vs separate table
