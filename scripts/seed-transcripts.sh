#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
( cd "$ROOT/backend" && uv sync --extra rag && uv run python -m app.rag.seed "$@" )
