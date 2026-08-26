$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Helper = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "_run_backend.ps1"
& $Helper uv sync --extra rag
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Helper uv run python (Join-Path $Root "scripts/build_seed_bundle.py") @args
