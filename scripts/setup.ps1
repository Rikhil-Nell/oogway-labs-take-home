$ErrorActionPreference = "Stop"
$ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $ScriptsDir
$Sync = Join-Path $ScriptsDir "sync-backend.ps1"
$Helper = Join-Path $ScriptsDir "_run_backend.ps1"

& $Sync
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Helper uv run --no-sync python (Join-Path $Root "scripts/setup.py") @args
