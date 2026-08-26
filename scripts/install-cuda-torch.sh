#!/usr/bin/env bash
# Optional: CUDA torch for fast local RAG ingest on NVIDIA GPUs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
( cd "$ROOT/backend" && uv pip install torch --index-url https://download.pytorch.org/whl/cu124 --force-reinstall "$@" )
( cd "$ROOT/backend" && uv run --no-sync python -c "import torch; print(torch.__version__, 'cuda=', torch.cuda.is_available())" )
