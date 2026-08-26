# Optional: CUDA torch for fast local RAG ingest on NVIDIA GPUs.
# Run once after sync-backend.ps1. Docker/API images use CPU torch intentionally.
$ErrorActionPreference = "Stop"
$Helper = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "_run_backend.ps1"
& $Helper uv pip install torch --index-url https://download.pytorch.org/whl/cu124 --force-reinstall @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Helper uv run --no-sync python -c "import torch; print(torch.__version__, 'cuda=', torch.cuda.is_available())"
