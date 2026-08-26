# Scripts

All commands run from the **repo root**.

## Dependency rule (important)

| Do | Don't |
|----|-------|
| `.\scripts\sync-backend.ps1` to install/refresh deps | `uv sync --extra rag` (uninstalls other packages) |
| `uv run --no-sync ...` in helper scripts | `uv sync` inside ingest/build/download scripts |

`pyproject.toml` sets `[tool.uv] default-groups = ["local"]`, so plain `uv sync` installs RAG + pytest + rich.

CUDA torch is **not** installed by sync (Docker uses CPU torch). For local GPU ingest:

```powershell
.\scripts\install-cuda-torch.ps1
```

## Entrypoints

| Script | Purpose |
|--------|---------|
| `setup.ps1` / `setup.sh` | First-time parallel download (models + seed) |
| `sync-backend.ps1` / `.sh` | Refresh backend venv only |
| `install-cuda-torch.ps1` / `.sh` | Optional CUDA torch for fast local ingest |
| `download-models.ps1` / `.sh` | Download GGUF + embedding models |
| `download-seed.ps1` / `.sh` | Download pre-built RAG seed tarball |
| `seed-transcripts.ps1` / `.sh` | Embed corpus into Postgres (slow; maintainer) |
| `build-seed-bundle.ps1` / `.sh` | pg_dump RAG tables → tarball (after ingest) |

Helpers: `_run_backend.ps1` runs commands in `backend/` without changing your cwd.
