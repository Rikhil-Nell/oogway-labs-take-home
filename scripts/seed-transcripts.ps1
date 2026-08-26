$ErrorActionPreference = "Stop"
$ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $ScriptsDir
$Helper = Join-Path $ScriptsDir "_run_backend.ps1"
$LogFile = Join-Path $Root "data\seed-ingest.log"

New-Item -ItemType Directory -Force -Path (Join-Path $Root "data") | Out-Null

# PS 7 treats native stderr as errors — don't abort on Python warnings.
$prevNativeErrors = $PSNativeCommandUseErrorActionPreference
$PSNativeCommandUseErrorActionPreference = $false
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"

try {
    # Do not run `uv sync` here — it pins CPU torch and overwrites a CUDA install.
    & $Helper uv run --no-sync python -m app.rag.seed @args *>&1 | Tee-Object -FilePath $LogFile
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    $ErrorActionPreference = $prevEap
    $PSNativeCommandUseErrorActionPreference = $prevNativeErrors
}
