# Install / refresh backend deps (RAG, tests, setup UI). Safe to run anytime.
# Does NOT install CUDA torch — use install-cuda-torch.ps1 for local GPU ingest.
$ErrorActionPreference = "Stop"
$Helper = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "_run_backend.ps1"
& $Helper uv sync @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
