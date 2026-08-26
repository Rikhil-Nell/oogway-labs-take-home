# Shared helper — run a command in backend/ without leaving the caller's cwd.
#
# Convention:
#   - sync-backend.ps1  →  only entrypoint that runs `uv sync`
#   - everything else   →  `uv run --no-sync ...` via this helper
param(
    [Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)]
    [string[]]$Command
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Backend = Join-Path $Root "backend"
Push-Location $Backend
try {
    $exe = $Command[0]
    $cmdArgs = @()
    if ($Command.Length -gt 1) {
        $cmdArgs = $Command[1..($Command.Length - 1)]
    }
    & $exe @cmdArgs
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
