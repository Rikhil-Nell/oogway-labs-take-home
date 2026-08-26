# Configuration

Single `.env` at the **repo root**. FastAPI loads it via `app/core/config.py` (repo-root path, not `backend/.env`).

**Do not commit `.env`.** Copy from `.env.example`.

## Who reads what

| Variable group | FastAPI (`Settings`) | docker compose | `llm` container | Host scripts |
|----------------|---------------------|----------------|-----------------|--------------|
| App & auth | ✓ | — | — | — |
| `DATABASE_*` | ✓ | ✓ (`db` service) | — | seed/alembic via API cwd |
| `LLM_*` (chat) | ✓ | overrides in `api` | partial via compose | — |
| `EMBEDDING_*`, `MODELS_DIR` | ✓ | overrides in `api` | — | ingest uses same Settings |
| `AUTO_*`, `SEED_*`, `TRANSCRIPT_*` | ✓ | overrides paths in `api` | — | setup/download-seed |
| `RAG_*` | ✓ | — | — | — |
| `INGEST_*` | ✓ (ignored at runtime if corpus loaded) | — | — | seed-transcripts |
| `LLM_PORT`, `FRONTEND_PORT` | — | ✓ port mapping | — | — |
| `LLM_N_GPU_LAYERS`, `LLM_PARALLEL` | — | ✓ → `llm` service | ✓ entrypoint | — |

## Local dev vs Docker

### Database

| | Local `uvicorn` (from `backend/`) | Docker `api` |
|---|-----------------------------------|--------------|
| Host | `localhost` | `db` (compose network) |
| Port | `5433` (host maps to container) | `5432` (internal) |
| Set in `.env` | `DATABASE_HOST=localhost` `DATABASE_PORT=5433` | compose sets `DATABASE_HOST=db`; internal port 5432 |

### LLM (Qwen chat)

| | Local | Docker |
|---|-------|--------|
| URL | `http://localhost:8080/v1` | `http://llm:8080/v1` (compose override) |
| Model file | `./models/` on host | `./models` mounted into `llm` container |
| GPU | `LLM_N_GPU_LAYERS` in compose → llama.cpp | same |

**In-app provider toggle:** `LLM_PROVIDER` is only the **default for new users**. Logged-in users can switch Local AI ↔ Claude in the UI; the choice is stored in `users.preferred_llm_provider`. Claude appears in the toggle only when `ANTHROPIC_API_KEY` is set on the server (can stay unset for local-only demos).

### Embeddings (Jina — query-time RAG)

| | Local dev | Docker `api` |
|---|-----------|--------------|
| PyTorch | Your venv — optional **CUDA** via `scripts/install-cuda-torch.ps1` | **CPU torch** baked into image |
| Device | `EMBEDDING_DEVICE=auto` in `.env` → cuda if available | compose sets `EMBEDDING_DEVICE=cpu` |
| Model files | `MODELS_DIR=../models` (relative to `backend/`) | `./models` → `/app/models` mount |
| When loaded | First chat query (or prewarm if `PREWARM_EMBEDDINGS=true`) | same |

**Important:** Ingest (`scripts/seed-transcripts.ps1`) runs on the **host**, not in the API container. Use GPU + CUDA torch locally for speed. The API container only embeds **queries** at chat time (CPU is fine).

### RAG data

| | Local | Docker `api` |
|---|-------|--------------|
| Transcripts | `../data/lennys-podcast-transcripts` | `/app/data/...` (`./data` mount) |
| Seed bundle | `../data/seed` | `/app/data/seed` |
| Load on startup | `AUTO_RESTORE_SEED` then `AUTO_INGEST` | same (compose enables both) |

If you already ran ingest manually, set `AUTO_INGEST=false` and `AUTO_RESTORE_SEED=false` in `.env` to skip background work on API boot.

## Recommended profiles

### Evaluator (Docker full stack)

```env
LLM_PROVIDER=llamacpp
AUTO_INGEST=true
AUTO_RESTORE_SEED=true
SEED_BUNDLE_HF_REPO=your-user/lenny-rag-seed   # after you publish the bundle
```

Then: `.\scripts\setup.ps1` → `docker compose up --build`

### Local API + Docker DB (hot reload)

```env
DATABASE_HOST=localhost
DATABASE_PORT=5433
LLM_BASE_URL=http://localhost:8080/v1
AUTO_INGEST=false
AUTO_RESTORE_SEED=false
EMBEDDING_DEVICE=auto
```

```bash
docker compose up -d db llm
cd backend && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

### Maintainer (one-time ingest)

```env
AUTO_INGEST=false
AUTO_RESTORE_SEED=false
EMBEDDING_DEVICE=auto
```

```powershell
.\scripts\install-cuda-torch.ps1   # optional, fast GPU ingest
.\scripts\seed-transcripts.ps1
.\scripts\build-seed-bundle.ps1
```

## Paths cheat sheet

All `../` paths in `.env.example` assume **cwd = `backend/`** (uvicorn, alembic, `uv run`).

| Variable | Local (backend cwd) | Docker `api` (compose override) |
|----------|-------------------|----------------------------------|
| `MODELS_DIR` | `../models` | `/app/models` |
| `TRANSCRIPT_REPO_DIR` | `../data/lennys-podcast-transcripts` | `/app/data/lennys-podcast-transcripts` |
| `SEED_BUNDLE_DIR` | `../data/seed` | `/app/data/seed` |

## Python deps vs env

| Context | PyTorch | Install |
|---------|---------|---------|
| Host venv (dev/ingest) | CPU default from `uv sync`; optional CUDA | `scripts/sync-backend.ps1` then `install-cuda-torch.ps1` |
| Docker API image | CPU only | `Dockerfile` uses `pytorch-cpu` index |
| Docker `llm` | n/a (GGUF via llama.cpp) | `llm/Dockerfile` |

Never run `uv sync --extra rag` alone — use `scripts/sync-backend.ps1` (see `scripts/README.md`).
