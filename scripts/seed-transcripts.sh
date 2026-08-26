#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$ROOT/data/seed-ingest.log"
mkdir -p "$ROOT/data"
( cd "$ROOT/backend" && uv run --no-sync python -m app.rag.seed "$@" ) 2>&1 | tee "$LOG"
