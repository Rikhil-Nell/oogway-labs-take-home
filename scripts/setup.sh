#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
( cd "$ROOT/backend" && uv sync --extra rag --extra setup --extra agent && uv run python "$ROOT/scripts/setup.py" "$@" )
