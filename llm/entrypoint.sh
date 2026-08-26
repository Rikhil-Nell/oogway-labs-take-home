#!/bin/sh
set -e

MODEL="/models/${CHAT_MODEL_FILENAME:-Qwen3.5-9B-Q4_K_M.gguf}"

if [ ! -f "$MODEL" ]; then
  echo "ERROR: Chat model not found at $MODEL"
  echo "Run from repo root: ./scripts/download-models.sh (or download-models.ps1)"
  exit 1
fi

echo "Starting llama-server with $MODEL"
exec llama-server \
  -m "$MODEL" \
  --host 0.0.0.0 \
  --port 8080 \
  --n-gpu-layers "${LLM_N_GPU_LAYERS:-99}" \
  -c "${LLM_CONTEXT_SIZE:-8192}" \
  --parallel "${LLM_PARALLEL:-2}" \
  --alias "${LLM_MODEL_ALIAS:-qwen3.5-9b}"
