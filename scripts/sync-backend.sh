#!/usr/bin/env bash
# Install / refresh backend deps (RAG, tests, setup UI). Safe to run anytime.
# Does NOT install CUDA torch — use install-cuda-torch.sh for local GPU ingest.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
( cd "$ROOT/backend" && uv sync "$@" )
