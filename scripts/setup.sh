#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/scripts/sync-backend.sh"
( cd "$ROOT/backend" && uv run --no-sync python "$ROOT/scripts/setup.py" "$@" )
