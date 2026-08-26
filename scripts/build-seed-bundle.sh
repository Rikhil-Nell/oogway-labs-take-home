#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
( cd "$ROOT/backend" && uv run --no-sync python "$ROOT/scripts/build_seed_bundle.py" "$@" )
