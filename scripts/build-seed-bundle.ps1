$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Helper = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "_run_backend.ps1"
# Do not run `uv sync` here — it uninstalls other extras and may swap CUDA torch for CPU.
& $Helper uv run --no-sync python (Join-Path $Root "scripts/build_seed_bundle.py") @args
